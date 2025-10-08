"""Textual TUI implementation for the Weave application."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import datetime
import json
from pathlib import Path
import subprocess
from typing import Dict, List, Optional

from textual.app import App, ComposeResult, SuspendNotSupported
from textual.binding import Binding
from textual.containers import Container, Horizontal, ScrollableContainer, Vertical
from textual.widgets import Button, DataTable, Footer, Header, Static, TextArea
from textual.screen import Screen
from textual import on
from textual.css.query import NoMatches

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


def _format_timestamp(value: datetime | None) -> str:
  if not value:
    return ""
  return value.astimezone().strftime("%Y-%m-%d %H:%M")


class SessionTable(DataTable):
  """Table listing sessions."""

  def on_mount(self) -> None:
    self.cursor_type = "row"
    self.zebra_stripes = True
    self.show_header = True
    # self.add_columns("Session", "Started", "Updated", "Messages", "Location")
    self.add_columns("Started", "Updated", "Messages", "Description")


class SessionMessagesTable(DataTable):
  """Table listing messages inside a session."""

  def on_mount(self) -> None:
    self.cursor_type = "row"
    self.zebra_stripes = True
    self.show_header = True
    self.add_columns("#", "Time", "Role", "Type", "Summary")


class SessionDetail(Container):
  """Display for a single session."""

  DEFAULT_CSS = """
  SessionDetail {
    layout: vertical;
    height: 100%;
    background: #181825;
  }

  SessionDetail > #detail-header {
    padding: 1 1;
    background: #181825;
    border: tall #313244;
  }

  SessionDetail > SessionMessagesTable {
    height: 1fr;
  }

  SessionDetail > #message-detail {
    height: 1fr;
    min-height: 8;
    border: tall #cba6f7;
    background: #1e1e2e;
    padding: 0 1;
    overflow: auto;
  }

  #message-detail Static {
    background: #1e1e2e;
    color: #cdd6f4;
  }

  SessionDetail > #description-container {
    padding: 1 1;
    background: #181825;
    border: tall #313244;
  }

  #description-container TextArea {
    background: #1e1e2e;
    color: #cdd6f4;
    border: tall #45475a;
    height: auto;
    min-height: 3;
  }
  """

  def __init__(self, state: WeaveState, **kwargs: object) -> None:
    super().__init__(**kwargs)
    self._session: Optional[Session] = None
    self._row_to_item: Dict[str, SessionItem] = {}
    self._visible_row_keys: List[str] = []
    self._state = state

  def compose(self) -> ComposeResult:
    yield Static("Select a session to view details.", id="detail-header")
    yield SessionMessagesTable(id="message-table")
    with ScrollableContainer(id="message-detail"):
      yield Static("", id="message-content")
    # Description overlay invoked via command palette

  def show_session(self, session: Session) -> None:
    self._session = session
    try:
      header = self.query_one("#detail-header", Static)
    except NoMatches:
      return
    header.update(
      f"Session {session.meta.id}\n"
      f"Started: {_format_timestamp(session.meta.started_at)}\n"
      f"Updated: {_format_timestamp(session.meta.updated_at)}\n"
      f"Messages: {len(session.items)}"
    )
    self._render_items()
    # no inline editor; overlay handles editing

  def _update_message_detail(self, item: SessionItem) -> None:
    try:
      container = self.query_one("#message-detail", ScrollableContainer)
      content = self.query_one("#message-content", Static)
    except NoMatches:
      return
    formatted = json.dumps(item.raw_payload, indent=2, ensure_ascii=False)
    content.update(formatted)
    container.scroll_home(animate=False)

  def get_selected_item(self) -> Optional[SessionItem]:
    table = self.query_one(SessionMessagesTable)
    if table.cursor_row is None:
      return None
    if table.cursor_row >= len(self._visible_row_keys):
      return None
    row_key = self._visible_row_keys[table.cursor_row]
    return self._row_to_item.get(row_key)

  def clear_session(self) -> None:
    self._session = None
    self._row_to_item.clear()
    try:
      header = self.query_one("#detail-header", Static)
    except NoMatches:
      return
    header.update("Select a session to view details.")
    self._render_items()
    # no inline editor

  def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
    item = self._row_to_item.get(event.row_key)
    if item:
      self._update_message_detail(item)

  def on_data_table_row_highlighted(
    self, event: DataTable.RowHighlighted
  ) -> None:
    item = self._row_to_item.get(event.row_key)
    if item:
      self._update_message_detail(item)

  # Description is edited via an overlay screen

  def _render_items(self, preserve_selection: bool = False) -> None:
    try:
      table = self.query_one(SessionMessagesTable)
      content = self.query_one("#message-content", Static)
      container = self.query_one("#message-detail", ScrollableContainer)
    except NoMatches:
      return

    previous_key = None
    if (
      preserve_selection
      and table.cursor_row is not None
      and table.cursor_row < len(self._visible_row_keys)
    ):
      previous_key = self._visible_row_keys[table.cursor_row]

    table.clear()
    self._row_to_item.clear()
    self._visible_row_keys = []

    if not self._session:
      content.update("")
      container.scroll_home(animate=False)
      return

    visible_items: List[SessionItem] = list(self._session.items)

    restored_row_index: Optional[int] = None
    for row_index, item in enumerate(visible_items):
      key = str(item.index)
      table.add_row(
        str(item.index),
        _format_timestamp(item.timestamp),
        item.role or "",
        item.type,
        item.summary,
        key=key,
      )
      self._row_to_item[key] = item
      self._visible_row_keys.append(key)
      if key == previous_key:
        restored_row_index = row_index

    if visible_items:
      table.focus()
      if restored_row_index is not None:
        table.cursor_coordinate = (restored_row_index, 0)
      else:
        table.cursor_coordinate = (0, 0)
      table.action_select_cursor()
      if table.cursor_row is not None and table.cursor_row < len(
        self._visible_row_keys
      ):
        selected_key = self._visible_row_keys[table.cursor_row]
        self._update_message_detail(self._row_to_item[selected_key])
      else:
        container.scroll_home(animate=False)
    else:
      content.update("Session is empty.")
      container.scroll_home(animate=False)

  def current_session(self) -> Optional[Session]:
    return self._session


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

  #main-container {
    layout: horizontal;
    height: 1fr;
    background: #181825;
  }

  #list-panel, #detail-panel {
    background: #181825;
    border: tall #313244;
    padding: 1 1;
  }

  #list-panel {
    width: 1fr;
    layout: vertical;
  }

  #detail-panel {
    width: 2fr;
    padding-left: 0;
    padding-right: 1;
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

  #session-table {
    height: 1fr;
  }

  """

  BINDINGS = [
    Binding("q", "quit", "Quit"),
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
    self._display_sessions: List[SessionMeta] = []

  def compose(self) -> ComposeResult:
    yield Header(show_clock=True)
    with Container(id="main-container"):
      with Container(id="list-panel"):
        yield SessionTable(id="session-table")
      yield SessionDetail(self._state, id="detail-panel")
    yield Footer()

  async def on_mount(self) -> None:
    table = self.query_one(SessionTable)
    table.focus()
    await self.action_reload_sessions()

  async def action_reload_sessions(self) -> None:
    self.sessions = discover_sessions()
    self._state.sync(meta.path for meta in self.sessions)
    self._refresh_sessions_view(select_first=True)

  def _render_table(self) -> None:
    try:
      table = self.query_one(SessionTable)
    except NoMatches:
      return
    table.clear()
    active = self.get_active_session()
    active_path = active.meta.path if active else None
    ordered = self._prioritize_sessions(self.filtered_sessions)
    self._display_sessions = ordered
    pinned_paths = self._state.pinned
    for index, meta in enumerate(ordered):
      try:
        location = str(meta.path.parent.relative_to(Path.home()))
      except ValueError:
        location = str(meta.path.parent)
      values = [
        _format_timestamp(meta.started_at),
        _format_timestamp(meta.updated_at),
        str(meta.message_count),
        self._description_preview(self._state.get_description(meta.path)),
      ]
      if str(meta.path) in pinned_paths:
        values = [self._pinned_markup(value) for value in values]
      table.add_row(*values, key=str(meta.path))
      if active_path and meta.path == active_path:
        table.cursor_coordinate = (index, 0)
        table.action_select_cursor()
    if not ordered:
      self.query_one(SessionDetail).clear_session()
    elif not active_path or all(
      meta.path != active_path for meta in ordered
    ):
      self._select_session_by_index(0)

  def _select_session_by_index(self, index: int) -> None:
    if index < 0 or index >= len(self._display_sessions):
      return
    table = self.query_one(SessionTable)
    table.cursor_coordinate = (index, 0)
    table.action_select_cursor()

  def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
    if event.data_table.id == "session-table":
      selected = next(
        (
          meta
          for meta in self._display_sessions
          if str(meta.path) == event.row_key
        ),
        None,
      )
      if selected:
        self._show_session(selected)

  def _show_session(self, meta: SessionMeta) -> None:
    session = self._session_cache.get(meta.path)
    if session is None:
      session = load_session(meta.path)
      self._session_cache[meta.path] = session
    detail = self.query_one(SessionDetail)
    detail.show_session(session)

  def get_active_session(self) -> Optional[Session]:
    detail = self.query_one(SessionDetail)
    return detail.current_session()

  def _select_session_by_path(self, path: Path) -> None:
    for index, meta in enumerate(self._display_sessions):
      if meta.path == path:
        self._select_session_by_index(index)
        break

  async def action_resume_session(self) -> None:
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
    session = self.get_active_session()
    if not session:
      self.notify("Select a session first.", severity="warning")
      return
    delete_session(session.meta.path)
    self.notify(f"Deleted session {session.meta.id}.", severity="error")
    self._session_cache.pop(session.meta.path, None)
    await self.action_reload_sessions()

  async def action_branch_session(self) -> None:
    session = self.get_active_session()
    if not session:
      self.notify("Select a session first.", severity="warning")
      return
    new_meta = branch_session(session.meta)
    self.sessions.insert(0, new_meta)
    self.notify(f"Branched session {session.meta.id} -> {new_meta.id}.")
    self._refresh_sessions_view(select_path=new_meta.path)

  async def action_branch_to_selection(self) -> None:
    session = self.get_active_session()
    if not session:
      self.notify("Select a session first.", severity="warning")
      return
    detail = self.query_one(SessionDetail)
    selected_item = detail.get_selected_item()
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
    self._refresh_sessions_view(select_path=new_meta.path)

  async def action_edit_description(self) -> None:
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
    # Targeted UI update of the description cell for better responsiveness
    if not self._update_description_cell(path):
      # Fallback to full re-render if row not currently visible
      self.refresh_description_views(path)

  async def action_copy_item(self) -> None:
    session = self.get_active_session()
    if not session:
      self.notify("Open a session to copy items.", severity="warning")
      return
    detail = self.query_one(SessionDetail)
    item = detail.get_selected_item()
    if not item:
      self.notify("Select an item first.", severity="warning")
      return
    self._copy_buffer = [replace(item)]
    self.notify("Item copied to buffer.")

  async def action_paste_item(self) -> None:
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
    self.query_one(SessionDetail).show_session(updated)
    self.notify("Item appended to session.")

  def _update_session_meta(self, updated_meta: SessionMeta) -> None:
    for index, meta in enumerate(self.sessions):
      if meta.path == updated_meta.path:
        self.sessions[index] = updated_meta
        break
    self._refresh_sessions_view()

  async def action_pin_session(self) -> None:
    session = self.get_active_session()
    if not session:
      self.notify("Select a session before pinning.", severity="warning")
      return
    if self._state.is_pinned(session.meta.path):
      self.notify("Session already pinned.")
      return
    self._state.pin(session.meta.path)
    self.notify(f"Pinned session {session.meta.id}.")
    self._refresh_sessions_view()

  async def action_unpin_session(self) -> None:
    session = self.get_active_session()
    if not session:
      self.notify("Select a session before unpinning.", severity="warning")
      return
    if not self._state.is_pinned(session.meta.path):
      self.notify("Session is not pinned.")
      return
    self._state.unpin(session.meta.path)
    self.notify(f"Unpinned session {session.meta.id}.")
    self._refresh_sessions_view()

  def refresh_description_views(self, _: Path | None = None) -> None:
    self._render_table()

  def _refresh_sessions_view(
    self, *, select_first: bool = False, select_path: Path | None = None
  ) -> None:
    self.filtered_sessions = list(self.sessions)
    self._render_table()
    if select_path is not None:
      self._select_session_by_path(select_path)
    elif select_first and self.filtered_sessions:
      self._select_session_by_index(0)

  def _prioritize_sessions(self, sessions: list[SessionMeta]) -> list[SessionMeta]:
    pinned_paths = self._state.pinned
    return sorted(
      sessions,
      key=lambda meta: (
        0 if str(meta.path) in pinned_paths else 1,
        -meta.updated_at.timestamp(),
        meta.id,
      ),
    )

  @staticmethod
  def _description_preview(text: str, limit: int = 60) -> str:
    stripped = text.strip()
    if not stripped:
      return ""
    first_line = stripped.splitlines()[0]
    if len(first_line) <= limit:
      return first_line
    return first_line[: max(limit - 1, 1)] + "…"

  @staticmethod
  def _pinned_markup(value: str) -> str:
    content = value if value else " "
    return f"[bold #f5e0dc]{content}[/]"

  def _update_description_cell(self, path: Path) -> bool:
    try:
      table = self.query_one(SessionTable)
    except NoMatches:
      return False
    # Determine current visible order
    ordered = self._display_sessions or self._prioritize_sessions(
      self.filtered_sessions
    )
    for index, meta in enumerate(ordered):
      if meta.path == path:
        text = self._description_preview(self._state.get_description(path))
        if str(path) in self._state.pinned:
          text = self._pinned_markup(text)
        try:
          table.update_cell_at((index, 3), text)
          table.refresh_row(index)
        except Exception:
          # Fallback to re-render on any unexpected issue
          self.refresh_description_views(path)
        return True
    return False


__all__ = ["WeaveApp"]


class DescriptionOverlay(Screen[None]):
  BINDINGS = [
    Binding("escape", "dismiss", "Close"),
    Binding("enter", "save", "Save"),
  ]

  def __init__(self, current: str, on_save) -> None:
    super().__init__()
    self._current = current
    self._on_save = on_save

  def compose(self) -> ComposeResult:
    yield Vertical(
      Static("Edit Session Description"),
      TextArea(self._current, id="desc-editor", soft_wrap=True),
      Horizontal(
        Button("Save", id="save-btn"), Button("Cancel", id="cancel-btn")
      ),
    )

  def action_dismiss(self) -> None:
    self.dismiss()

  def action_save(self) -> None:
    editor = self.query_one("#desc-editor", TextArea)
    self._on_save(editor.text)
    self.dismiss()

  @on(Button.Pressed)
  def _on_button(self, event: Button.Pressed) -> None:
    if event.button.id == "save-btn":
      self.action_save()
    else:
      self.action_dismiss()
