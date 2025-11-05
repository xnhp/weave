"""Textual TUI implementation for the Weave application."""

from __future__ import annotations

import asyncio
from dataclasses import replace
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
from typing import Dict, List, Optional

from functools import partial

from textual.app import App, SuspendNotSupported
from textual.binding import Binding
from textual.command import DiscoveryHit, Hit, Hits, Provider
from .cli_tools import CLITool, get_primary_cli_tool
from .sessions import (
  Session,
  SessionItem,
  SessionMeta,
  append_items,
  branch_session,
  delete_session,
  discover_sessions,
  load_session,
  set_session_name,
)
from .state import WeaveState
from . import session_commands
from .screens import (
  SessionDetailScreen,
  SessionOverviewScreen,
  SessionTreeScreen,
)
from .config import AppConfig, load_config, save_config
from .components import ConfirmDeleteModal


class ReloadCommandProvider(Provider):
  """Command palette provider that exposes a reload command."""

  COMMAND_TITLE = "Reload sessions"
  COMMAND_HELP = "Reload the list of sessions from disk."

  async def discover(self) -> Hits:
    yield DiscoveryHit(
      self.COMMAND_TITLE,
      self.app.action_reload_sessions,
      help=self.COMMAND_HELP,
    )

  async def search(self, query: str) -> Hits:
    matcher = self.matcher(query)
    if (score := matcher.match(self.COMMAND_TITLE)) > 0:
      yield Hit(
        score,
      matcher.highlight(self.COMMAND_TITLE),
      self.app.action_reload_sessions,
      help=self.COMMAND_HELP,
    )


class NavigationCommandProvider(Provider):
  """Expose navigation commands such as the session tree."""

  COMMAND_TITLE = "Show session tree"
  COMMAND_HELP = "Display all sessions as a branching hierarchy."

  async def discover(self) -> Hits:
    yield DiscoveryHit(
      self.COMMAND_TITLE,
      self.app.action_show_session_tree,
      help=self.COMMAND_HELP,
    )

  async def search(self, query: str) -> Hits:
    matcher = self.matcher(query)
    score = matcher.match(self.COMMAND_TITLE)
    if score > 0:
      yield Hit(
        score,
        matcher.highlight(self.COMMAND_TITLE),
        self.app.action_show_session_tree,
        help=self.COMMAND_HELP,
      )


class ViewOptionsCommandProvider(Provider):
  """Expose view-related toggles to the command palette."""

  async def discover(self) -> Hits:
    for option in self._options():
      yield DiscoveryHit(option["title"], option["callable"], help=option["help"])

  async def search(self, query: str) -> Hits:
    matcher = self.matcher(query)
    for option in self._options():
      score = matcher.match(option["title"])
      if score > 0:
        yield Hit(
          score,
          matcher.highlight(option["title"]),
          option["callable"],
          help=option["help"],
        )

  def _options(self) -> list[dict[str, object]]:
    filter_mode = self.app.message_filter_mode()
    formatting_state = self.app.message_formatting_state()
    return [
      {
        "title": f"Toggle message filter ({filter_mode})",
        "help": (
          "Switch between showing all messages or only those with a role. "
          f"Current mode: {filter_mode}."
        ),
        "callable": self.app.action_toggle_message_filter,
      },
      {
        "title": f"Toggle message formatting ({formatting_state})",
        "help": (
          "Toggle between raw JSON and formatted message output for session items. "
          f"Current state: {formatting_state}."
        ),
        "callable": self.app.action_toggle_message_formatting,
      },
    ]


class SessionCommandProvider(Provider):
  """Command palette provider exposing session-specific commands."""

  async def discover(self) -> Hits:
    for command in self._available_commands():
      yield DiscoveryHit(
        command.name,
        partial(self._dispatch_command, command),
        help=command.description,
      )

  async def search(self, query: str) -> Hits:
    matcher = self.matcher(query)
    for command in self._available_commands():
      score = matcher.match(command.name)
      if score > 0:
        yield Hit(
          score,
          matcher.highlight(command.name),
          partial(self._dispatch_command, command),
          help=command.description,
        )

  def _available_commands(self):
    if not self.app._current_session_meta():
      return []
    return [
      command for command in session_commands.available_commands()
      if command.is_available(self.app)
    ]

  def _dispatch_command(self, command):
    asyncio.create_task(self.app.run_session_command(command.name))


class WeaveApp(App[None]):
  """Main Textual application class."""

  CSS = """
  * {
    color: #cdd6f4;
  }

  Screen {
    layout: vertical;
    background: #1e1e2e;
  }

  Header, Footer {
    background: #11111b;
    color: #cdd6f4;
    border: none;
  }

  Footer .footer--key {
    background: #313244;
    color: #f5e0dc;
    border: round #89b4fa;
  }

  Footer .footer--text {
    color: #cdd6f4;
  }

  Header .title, Header .clock {
    color: #cdd6f4;
  }

  DataTable {
    background: #1e1e2e;
    color: #cdd6f4;
    border: tall #313244;
    scrollbar-color: #585b70;
  }

  DataTable > .datatable--header {
    background: #181825;
    color: #cdd6f4;
  }

  DataTable > .datatable--cursor {
    background: #45475a;
    color: #f5e0dc;
  }

  DataTable > .datatable--odd-row {
    background: #1e1e2e;
  }

  DataTable > .datatable--even-row {
    background: #181825;
  }

  Static {
    background: transparent;
  }

  Tree {
    background: #1e1e2e;
    color: #cdd6f4;
    border: tall #313244;
    scrollbar-color: #585b70;
  }

  Tree > .tree--guides {
    color: #45475a;
  }

  Tree > .tree--guides-selected,
  Tree > .tree--guides-hover {
    color: #89b4fa;
  }

  Tree > .tree--cursor {
    background: #45475a;
    color: #f5e0dc;
  }

  Tree > .tree--highlight-line {
    background: #313244;
  }
  """

  BINDINGS = [
    Binding("q", "back_or_quit", "Back"),
    Binding("ctrl+q", "quit_app", "Quit"),
    Binding("ctrl+p", "command_palette", "Command Palette"),
    Binding("enter", "open_detail", "Open Detail"),
    Binding("r", "resume_session", "Resume"),
    Binding("d", "delete_session", "Delete"),
    Binding("b", "branch_session", "Branch"),
    Binding("ctrl+b", "branch_to_selection", "Branch to selection"),
    Binding("ctrl+e", "edit_description", "Edit description"),
    Binding("y", "copy_item", "Copy Item"),
    Binding("p", "paste_item", "Paste Item"),
    Binding("P", "pin_session", "Pin"),
    Binding("U", "unpin_session", "Unpin"),
  ]

  COMMANDS = App.COMMANDS | {
    ReloadCommandProvider,
    NavigationCommandProvider,
    SessionCommandProvider,
    ViewOptionsCommandProvider,
  }

  def __init__(self) -> None:
    super().__init__()
    self._session_cache: Dict[Path, Session] = {}
    self._copy_buffer: List[SessionItem] = []
    self._state = WeaveState.load()
    self._config: AppConfig = load_config()
    self._cli_tool: Optional[CLITool] = None
    self._sessions: List[SessionMeta] = []
    self._apply_legacy_session_names()
    self._overview_screen: Optional[SessionOverviewScreen] = None
    self._detail_screen: Optional[SessionDetailScreen] = None
    self._tree_screen: Optional[SessionTreeScreen] = None

  async def on_mount(self) -> None:
    # Initialize CLI tool
    cli_preference = None if self._config.cli_tool == "auto" else self._config.cli_tool
    self._cli_tool = get_primary_cli_tool(cli_preference)
    
    if not self._cli_tool:
      self.notify("No supported CLI tool found (codex or copilot)", severity="error")
    else:
      self.notify(f"Using {self._cli_tool.info.display_name} CLI", severity="information")
    
    self._overview_screen = SessionOverviewScreen()
    self._detail_screen = SessionDetailScreen()
    self._tree_screen = SessionTreeScreen()
    self.install_screen(self._overview_screen, "overview")
    self.install_screen(self._detail_screen, "detail")
    self.install_screen(self._tree_screen, "trees")
    if self._detail_screen:
      self._detail_screen.set_filter_mode(self._config.message_filter)
      self._detail_screen.set_formatting(self._config.formatting_enabled())
    await self.push_screen("overview")
    await self.action_reload_sessions(select_first=True)

  @property
  def state(self) -> WeaveState:
    return self._state

  async def action_reload_sessions(
    self,
    select_first: bool = False,
    select_path: Path | None = None,
  ) -> None:
    if self._overview_screen:
      self._overview_screen.reload_sessions(
        select_first=select_first, select_path=select_path
      )
    if self._tree_screen:
      self._tree_screen.refresh_tree()

  async def action_show_session_tree(self) -> None:
    if not self._tree_screen:
      return
    if not isinstance(self.screen, SessionTreeScreen):
      await self.push_screen("trees")
    self._tree_screen.refresh_tree()

  async def action_open_detail(self) -> None:
    if not isinstance(self.screen, SessionOverviewScreen):
      return
    selected = (
      self._overview_screen.get_selected_session()
      if self._overview_screen
      else None
    )
    if not selected:
      self.notify("Select a session first.", severity="warning")
      return
    await self._show_session(selected)

  async def _show_session(self, meta: SessionMeta) -> None:
    session = self._session_cache.get(meta.path)
    if session is None:
      session = load_session(meta.path)
      self._session_cache[meta.path] = session
    if not self._detail_screen:
      return
    self._detail_screen.set_session(session, session.meta.name or "")
    if not isinstance(self.screen, SessionDetailScreen):
      self.push_screen("detail")

  def get_active_session(self) -> Optional[Session]:
    if not self._detail_screen:
      return None
    return self._detail_screen.current_session()

  def _get_selected_item(self):
    if not self._detail_screen:
      return None
    return self._detail_screen.get_selected_item()

  async def _resume_session(self, session: Session) -> None:
    if not self._cli_tool:
      self.notify("No CLI tool available", severity="error")
      return
      
    tool_name = self._cli_tool.info.display_name
    self.notify(f"Starting {tool_name} resume {session.meta.id}...")
    try:
      exit_code = await self._launch_resume_command(session.meta.id)
    except FileNotFoundError:
      tool_cmd = self._cli_tool.info.executable
      self.notify(f"`{tool_cmd}` command not found.", severity="error")
      return
    severity = "information" if exit_code == 0 else "warning"
    self.notify(
      f"{tool_name} resume exited with code {exit_code}.",
      severity=severity,
    )
    await self.action_reload_sessions()

  async def _delete_session(self, session: Session) -> None:
    delete_session(session.meta.path)
    self.notify(f"Deleted session {session.meta.id}.", severity="error")
    self._session_cache.pop(session.meta.path, None)
    await self.action_reload_sessions(select_first=True)
    if self._detail_screen:
      self._detail_screen.clear()

  async def _branch_session(self, session: Session) -> None:
    if not self._cli_tool:
      self.notify("No CLI tool available", severity="error")
      return
      
    sessions_path = self._cli_tool.get_sessions_path()
    new_meta = branch_session(session.meta, root=sessions_path)
    self.notify(f"Branched session {session.meta.id} -> {new_meta.id}.")
    await self.action_reload_sessions(select_path=new_meta.path)

  async def _branch_to_selection(self, session: Session) -> None:
    selected_item = self._get_selected_item()
    if not selected_item:
      self.notify("Select a message to branch from.", severity="warning")
      return
      
    if not self._cli_tool:
      self.notify("No CLI tool available", severity="error")
      return
      
    sessions_path = self._cli_tool.get_sessions_path()
    new_meta = branch_session(
      session.meta, root=sessions_path, max_line_index=selected_item.index
    )
    self.notify(
      f"Branched (partial) {session.meta.id} -> {new_meta.id}.",
      severity="information",
    )
    await self.action_reload_sessions(select_path=new_meta.path)

  async def _edit_description(self, session: Session) -> None:
    current = session.meta.name or ""
    edited = await self._invoke_editor(current)
    if edited is None:
      return
    if edited == current:
      self.notify("Description unchanged.")
      return
    stored = self._save_session_name(session.meta.path, edited)
    if stored is not None:
      self.notify("Description updated.", severity="information")

  async def _pin_session(self, session: Session) -> None:
    if self._state.is_pinned(session.meta.path):
      self.notify("Session already pinned.")
      return
    self._state.pin(session.meta.path)
    self.notify(f"Pinned session {session.meta.id}.")
    if self._overview_screen:
      self._overview_screen.refresh_sessions_view()

  async def _unpin_session(self, session: Session) -> None:
    if not self._state.is_pinned(session.meta.path):
      self.notify("Session is not pinned.")
      return
    self._state.unpin(session.meta.path)
    self.notify(f"Unpinned session {session.meta.id}.")
    if self._overview_screen:
      self._overview_screen.refresh_sessions_view()

  async def action_resume_session(self) -> None:
    session = await self._resolve_session_for_command()
    if not session:
      return
    await self._resume_session(session)

  async def _launch_resume_command(self, session_id: str) -> int:
    if not self._cli_tool:
      raise RuntimeError("No CLI tool available")
    
    resume_cmd = self._cli_tool.get_resume_command(session_id)
    
    def run() -> int:
      result = subprocess.run(resume_cmd, check=False)
      return result.returncode

    try:
      with self.suspend():
        return run()
    except SuspendNotSupported:
      return await asyncio.to_thread(run)

  async def action_delete_session(self) -> None:
    session = await self._resolve_session_for_command()
    if not session:
      return
    modal = ConfirmDeleteModal(session)

    def _callback(result: bool | None) -> None:
      if result:
        asyncio.create_task(self._delete_session(session))

    await self.push_screen(modal, callback=_callback)

  async def action_branch_session(self) -> None:
    session = await self._resolve_session_for_command()
    if not session:
      return
    await self._branch_session(session)

  async def action_branch_to_selection(self) -> None:
    session = self._require_session()
    if not session:
      return
    await self._branch_to_selection(session)

  async def action_edit_description(self) -> None:
    session = await self._resolve_session_for_command()
    if not session:
      return
    await self._edit_description(session)

  def _save_session_name(self, path: Path, text: str) -> Optional[str]:
    if not path.exists():
      self.notify("Session file no longer exists.", severity="error")
      return None
    try:
      stored = set_session_name(path, text)
    except ValueError as error:
      self.notify(str(error), severity="error")
      return None
    self._session_cache.pop(path, None)
    if self._overview_screen:
      self._overview_screen.reload_sessions(select_path=path)
    active = self.get_active_session()
    if (
      self._detail_screen
      and isinstance(self.screen, SessionDetailScreen)
      and active
      and active.meta.path == path
    ):
      refreshed = load_session(path)
      self._session_cache[path] = refreshed
      self._detail_screen.set_session(refreshed, stored or "")
    return stored or ""

  async def action_copy_item(self) -> None:
    session = self._require_session(missing_message="Open a session to copy items.")
    if not session:
      return
    item = self._get_selected_item()
    if not item:
      self.notify("Select an item first.", severity="warning")
      return
    self._copy_buffer = [replace(item)]
    self.notify("Item copied to buffer.")

  async def action_paste_item(self) -> None:
    session = self._require_session(missing_message="Open a session before pasting.")
    if not session:
      return
    if not self._copy_buffer:
      self.notify("Copy an item first.", severity="warning")
      return
    append_items(session.meta.path, self._copy_buffer)
    self._session_cache.pop(session.meta.path, None)
    updated = load_session(session.meta.path)
    self._session_cache[session.meta.path] = updated
    await self.action_reload_sessions(select_path=updated.meta.path)
    if self._detail_screen:
      self._detail_screen.set_session(updated, updated.meta.name or "")
    self.notify("Item appended to session.")

  async def action_pin_session(self) -> None:
    session = await self._resolve_session_for_command()
    if not session:
      return
    await self._pin_session(session)

  async def action_unpin_session(self) -> None:
    session = await self._resolve_session_for_command()
    if not session:
      return
    await self._unpin_session(session)

  def refresh_description_views(self, _: Path | None = None) -> None:
    if self._overview_screen:
      self._overview_screen.refresh_sessions_view()

  def message_filter_mode(self) -> str:
    return self._config.message_filter

  def message_formatting_state(self) -> str:
    return self._config.message_formatting

  def message_formatting_enabled(self) -> bool:
    return self._config.formatting_enabled()

  async def action_back_to_overview(self) -> None:
    if isinstance(self.screen, SessionDetailScreen):
      self.pop_screen()

  async def action_back_or_quit(self) -> None:
    if isinstance(self.screen, SessionDetailScreen):
      await self.action_back_to_overview()
    elif isinstance(self.screen, SessionTreeScreen):
      await self.pop_screen()
    else:
      await self.action_quit_app()

  async def action_toggle_message_filter(self) -> None:
    new_mode = self._config.toggle_filter_mode()
    save_config(self._config)
    if self._detail_screen:
      self._detail_screen.set_filter_mode(new_mode)
      current = self._detail_screen.current_session()
      if current:
        self._detail_screen.set_session(current, current.meta.name or "")
    mode_label = "all messages" if new_mode == "all" else "role-only messages"
    self.notify(f"Message filter set to {mode_label}.", severity="information")

  async def action_toggle_message_formatting(self) -> None:
    new_state = self._config.toggle_formatting()
    save_config(self._config)
    if self._detail_screen:
      self._detail_screen.set_formatting(self._config.formatting_enabled())
      current = self._detail_screen.current_session()
      if current:
        self._detail_screen.set_session(current, current.meta.name or "")
    state_label = "on" if new_state == "on" else "off"
    self.notify(
      f"Message formatting turned {state_label}.", severity="information"
    )

  async def run_session_command(self, command_name: str) -> None:
    command = session_commands.get_command(command_name)
    if not command:
      self.notify(f"Unknown command: {command_name}", severity="warning")
      return
    session = await self._resolve_session_for_command()
    if not session:
      return
    await command.run(self, session)

  def _current_session_meta(self) -> Optional[SessionMeta]:
    if isinstance(self.screen, SessionDetailScreen):
      session = self.get_active_session()
      if session:
        return session.meta
    if isinstance(self.screen, SessionTreeScreen) and self._tree_screen:
      return self._tree_screen.get_selected_session()
    if self._overview_screen:
      return self._overview_screen.get_selected_session()
    return None

  async def _resolve_session_for_command(self) -> Optional[Session]:
    if isinstance(self.screen, SessionDetailScreen):
      session = self.get_active_session()
      if session:
        return session
    if isinstance(self.screen, SessionTreeScreen) and self._tree_screen:
      meta = self._tree_screen.get_selected_session()
      if meta:
        return session_commands.ensure_session_loaded(self, meta)
    if self._overview_screen:
      meta = self._overview_screen.get_selected_session()
      if meta:
        return session_commands.ensure_session_loaded(self, meta)
    self.notify("Select a session first.", severity="warning")
    return None

  async def action_quit_app(self) -> None:
    self.exit()

  def _apply_legacy_session_names(self) -> None:
    legacy = self._state.consume_legacy_descriptions()
    if not legacy:
      return
    for raw_path, description in legacy.items():
      target = Path(raw_path)
      if not target.exists():
        continue
      try:
        set_session_name(target, description)
      except ValueError:
        continue

  def _require_session(
    self,
    *,
    missing_message: str = "Select a session first.",
    require_detail: bool = True,
  ) -> Optional[Session]:
    if require_detail and not isinstance(self.screen, SessionDetailScreen):
      self.notify("Open the session detail view first.", severity="warning")
      return None
    session = self.get_active_session()
    if not session:
      self.notify(missing_message, severity="warning")
      return None
    return session

  async def _invoke_editor(self, initial_text: str) -> Optional[str]:
    editor = os.environ.get("EDITOR", "").strip() or "vi"
    try:
      command = shlex.split(editor)
    except ValueError:
      self.notify(f"Invalid EDITOR setting: {editor}", severity="error")
      return None

    with tempfile.NamedTemporaryFile(
      "w+", delete=False, encoding="utf-8"
    ) as tmp_file:
      tmp_file.write(initial_text or "")
      tmp_file.flush()
      tmp_path = Path(tmp_file.name)

    try:
      try:
        with self.suspend():
          result = subprocess.call(command + [str(tmp_path)])
      except SuspendNotSupported:
        result = await asyncio.to_thread(
          subprocess.call, command + [str(tmp_path)]
        )
    except FileNotFoundError:
      self.notify(f"Editor command not found: {editor}", severity="error")
      tmp_path.unlink(missing_ok=True)
      return None

    if result != 0:
      self.notify(
        f"Editor exited with code {result}; description not changed.",
        severity="warning",
      )
      tmp_path.unlink(missing_ok=True)
      return None

    try:
      new_text = tmp_path.read_text(encoding="utf-8")
    except OSError as exc:
      self.notify(
        f"Failed to read edited description: {exc}", severity="error"
      )
      tmp_path.unlink(missing_ok=True)
      return None
    finally:
      tmp_path.unlink(missing_ok=True)

    return new_text.rstrip("\n")



__all__ = ["WeaveApp"]
