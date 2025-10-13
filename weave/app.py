"""Textual TUI implementation for the Weave application."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from pathlib import Path
import subprocess
from typing import Dict, List, Optional

from textual.app import App, SuspendNotSupported
from textual.binding import Binding

from .components import DescriptionOverlay
from .sessions import (
  Session,
  SessionItem,
  SessionMeta,
  append_items,
  branch_session,
  delete_session,
  discover_sessions,
  load_session,
)
from .state import WeaveState
from .screens import SessionDetailScreen, SessionOverviewScreen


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
  """

  BINDINGS = [
    Binding("q", "back_or_quit", "Back"),
    Binding("ctrl+q", "quit_app", "Quit"),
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
    Binding("F5", "reload_sessions", "Reload"),
  ]

  def __init__(self) -> None:
    super().__init__()
    self.sessions: List[SessionMeta] = []
    self.filtered_sessions: List[SessionMeta] = []
    self._session_cache: Dict[Path, Session] = {}
    self._copy_buffer: List[SessionItem] = []
    self._state = WeaveState.load()
    self._overview_screen: Optional[SessionOverviewScreen] = None
    self._detail_screen: Optional[SessionDetailScreen] = None

  async def on_mount(self) -> None:
    self._overview_screen = SessionOverviewScreen()
    self._detail_screen = SessionDetailScreen()
    self.install_screen(self._overview_screen, "overview")
    self.install_screen(self._detail_screen, "detail")
    await self.push_screen("overview")
    await self.action_reload_sessions(select_first=True)
    if isinstance(self.screen, SessionOverviewScreen):
      self._overview_screen.focus_table()

  @property
  def state(self) -> WeaveState:
    return self._state

  async def action_reload_sessions(
    self,
    select_first: bool = False,
    select_path: Path | None = None,
  ) -> None:
    self.sessions = discover_sessions()
    self._state.sync(meta.path for meta in self.sessions)
    self.filtered_sessions = list(self.sessions)
    if self._overview_screen:
      self._overview_screen.refresh_sessions_view(
        select_first=select_first, select_path=select_path
      )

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
    description = self._state.get_description(meta.path)
    self._detail_screen.set_session(session, description)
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

  async def action_resume_session(self) -> None:
    if not self._ensure_detail_screen():
      return
    session = self.get_active_session()
    if not session:
      self.notify("Select a session first.", severity="warning")
      return
    self.notify(f"Starting codex resume {session.meta.id}...")
    try:
      exit_code = await self._launch_codex_resume(session.meta.id)
    except FileNotFoundError:
      self.notify("`codex` command not found.", severity="error")
      return
    severity = "information" if exit_code == 0 else "warning"
    self.notify(
      f"codex resume exited with code {exit_code}.",
      severity=severity,
    )
    await self.action_reload_sessions()

  async def _launch_codex_resume(self, session_id: str) -> int:
    def run() -> int:
      result = subprocess.run(["codex", "resume", session_id], check=False)
      return result.returncode

    try:
      with self.suspend():
        return run()
    except SuspendNotSupported:
      return await asyncio.to_thread(run)

  async def action_delete_session(self) -> None:
    if not self._ensure_detail_screen():
      return
    session = self.get_active_session()
    if not session:
      self.notify("Select a session first.", severity="warning")
      return
    delete_session(session.meta.path)
    self.notify(f"Deleted session {session.meta.id}.", severity="error")
    self._session_cache.pop(session.meta.path, None)
    await self.action_reload_sessions(select_first=True)
    if self._detail_screen:
      self._detail_screen.clear()

  async def action_branch_session(self) -> None:
    if not self._ensure_detail_screen():
      return
    session = self.get_active_session()
    if not session:
      self.notify("Select a session first.", severity="warning")
      return
    new_meta = branch_session(session.meta)
    self.sessions.insert(0, new_meta)
    self.notify(f"Branched session {session.meta.id} -> {new_meta.id}.")
    await self.action_reload_sessions(select_path=new_meta.path)

  async def action_branch_to_selection(self) -> None:
    if not self._ensure_detail_screen():
      return
    session = self.get_active_session()
    if not session:
      self.notify("Select a session first.", severity="warning")
      return
    selected_item = self._get_selected_item()
    if not selected_item:
      self.notify("Select a message to branch from.", severity="warning")
      return
    new_meta = branch_session(
      session.meta, max_line_index=selected_item.index
    )
    self.sessions.insert(0, new_meta)
    self.notify(
      f"Branched (partial) {session.meta.id} -> {new_meta.id}.",
      severity="information",
    )
    await self.action_reload_sessions(select_path=new_meta.path)

  async def action_edit_description(self) -> None:
    if not self._ensure_detail_screen():
      return
    session = self.get_active_session()
    if not session:
      self.notify("Select a session first.", severity="warning")
      return
    self.push_screen(
      DescriptionOverlay(
        current=self._state.get_description(session.meta.path),
        on_save=lambda text: self._save_description(session.meta.path, text),
      )
    )

  def _save_description(self, path: Path, text: str) -> None:
    self._state.set_description(path, text)
    if self._overview_screen:
      if not self._overview_screen.update_description_cell(path):
        self._overview_screen.refresh_sessions_view()
    active = self.get_active_session()
    if (
      self._detail_screen
      and isinstance(self.screen, SessionDetailScreen)
      and active
      and active.meta.path == path
    ):
      self._detail_screen.update_description(text)

  async def action_copy_item(self) -> None:
    if not self._ensure_detail_screen():
      return
    session = self.get_active_session()
    if not session:
      self.notify("Open a session to copy items.", severity="warning")
      return
    item = self._get_selected_item()
    if not item:
      self.notify("Select an item first.", severity="warning")
      return
    self._copy_buffer = [replace(item)]
    self.notify("Item copied to buffer.")

  async def action_paste_item(self) -> None:
    if not self._ensure_detail_screen():
      return
    session = self.get_active_session()
    if not session:
      self.notify("Open a session before pasting.", severity="warning")
      return
    if not self._copy_buffer:
      self.notify("Copy an item first.", severity="warning")
      return
    append_items(session.meta.path, self._copy_buffer)
    self._session_cache.pop(session.meta.path, None)
    updated = load_session(session.meta.path)
    self._session_cache[session.meta.path] = updated
    self._update_session_meta(updated.meta)
    if self._detail_screen:
      description = self._state.get_description(updated.meta.path)
      self._detail_screen.set_session(updated, description)
    self.notify("Item appended to session.")

  def _update_session_meta(self, updated_meta: SessionMeta) -> None:
    for index, meta in enumerate(self.sessions):
      if meta.path == updated_meta.path:
        self.sessions[index] = updated_meta
        break
    if self._overview_screen:
      self._overview_screen.refresh_sessions_view()

  async def action_pin_session(self) -> None:
    if not self._ensure_detail_screen():
      return
    session = self.get_active_session()
    if not session:
      self.notify("Select a session before pinning.", severity="warning")
      return
    if self._state.is_pinned(session.meta.path):
      self.notify("Session already pinned.")
      return
    self._state.pin(session.meta.path)
    self.notify(f"Pinned session {session.meta.id}.")
    if self._overview_screen:
      self._overview_screen.refresh_sessions_view()

  async def action_unpin_session(self) -> None:
    if not self._ensure_detail_screen():
      return
    session = self.get_active_session()
    if not session:
      self.notify("Select a session before unpinning.", severity="warning")
      return
    if not self._state.is_pinned(session.meta.path):
      self.notify("Session is not pinned.")
      return
    self._state.unpin(session.meta.path)
    self.notify(f"Unpinned session {session.meta.id}.")
    if self._overview_screen:
      self._overview_screen.refresh_sessions_view()

  def refresh_description_views(self, _: Path | None = None) -> None:
    if self._overview_screen:
      self._overview_screen.refresh_sessions_view()

  async def action_back_to_overview(self) -> None:
    if isinstance(self.screen, SessionDetailScreen):
      self.pop_screen()
      if self._overview_screen:
        self._overview_screen.focus_table()

  async def action_back_or_quit(self) -> None:
    if isinstance(self.screen, SessionDetailScreen):
      await self.action_back_to_overview()
    else:
      await self.action_quit_app()

  async def action_quit_app(self) -> None:
    self.exit()

  def _ensure_detail_screen(self) -> bool:
    if not isinstance(self.screen, SessionDetailScreen):
      self.notify("Open the session detail view first.", severity="warning")
      return False
    return True

__all__ = ["WeaveApp"]
