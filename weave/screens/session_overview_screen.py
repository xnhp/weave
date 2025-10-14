"""Session overview screen."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, List, Optional

from textual.app import ComposeResult
from textual.events import Key
from textual.css.query import NoMatches
from textual.screen import Screen
from textual.widgets import DataTable, Footer, Header

from ..components import SessionTable
from ..formatting import format_timestamp
from ..sessions import SessionMeta, discover_sessions


class SessionOverviewScreen(Screen[None]):
  """Initial screen listing discovered sessions."""

  def __init__(self) -> None:
    super().__init__()
    self._sessions: List[SessionMeta] = []
    self.filtered_sessions: List[SessionMeta] = []
    self._display_sessions: List[SessionMeta] = []

  def compose(self) -> ComposeResult:
    yield Header(show_clock=True)
    yield SessionTable(id="session-table")
    yield Footer()

  def on_show(self) -> None:
    self.focus_table()

  def reload_sessions(
    self, *, select_first: bool = False, select_path: Path | None = None
  ) -> None:
    self._sessions = discover_sessions()
    self.app.state.sync(meta.path for meta in self._sessions)
    self.refresh_sessions_view(
      select_first=select_first, select_path=select_path
    )
    stack = self.app.screen_stack
    if stack and stack[-1] is self:
      self.focus_table()

  def refresh_sessions_view(
    self, *, select_first: bool = False, select_path: Path | None = None
  ) -> None:
    if not self.is_mounted:
      return
    try:
      table = self.query_one(SessionTable)
    except NoMatches:
      return
    table.clear()
    self.filtered_sessions = list(self._sessions)
    ordered = self.prioritize_sessions(
      self.filtered_sessions, self.app.state.pinned
    )
    self._display_sessions = ordered
    pinned_paths = self.app.state.pinned
    for index, meta in enumerate(ordered):
      values = [
        self.description_preview(self.app.state.get_description(meta.path)),
        self.format_cwd(meta),
        str(meta.message_count),
        format_timestamp(meta.updated_at),
        format_timestamp(meta.started_at),
      ]
      if str(meta.path) in pinned_paths:
        values = [self.pinned_markup(value) for value in values]
      table.add_row(*values, key=str(meta.path))
      if select_path and meta.path == select_path:
        table.cursor_coordinate = (index, 0)
        table.action_select_cursor()
    if select_path is None and select_first and ordered:
      self._select_session_by_index(table, 0)

  def focus_table(self) -> None:
    if not self.is_mounted:
      return
    try:
      table = self.query_one(SessionTable)
    except NoMatches:
      return
    table.focus()
    if table.cursor_row is None and self._display_sessions:
      self._select_session_by_index(table, 0)

  def get_selected_session(self) -> Optional[SessionMeta]:
    if not self.is_mounted:
      return None
    table = self.query_one(SessionTable)
    if table.cursor_row is None:
      return None
    if table.cursor_row < 0 or table.cursor_row >= len(self._display_sessions):
      return None
    return self._display_sessions[table.cursor_row]

  def select_path(self, path: Path) -> None:
    if not self.is_mounted:
      return
    table = self.query_one(SessionTable)
    for index, meta in enumerate(self._display_sessions):
      if meta.path == path:
        self._select_session_by_index(table, index)
        break

  def update_description_cell(self, path: Path) -> bool:
    if not self.is_mounted:
      return False
    try:
      table = self.query_one(SessionTable)
    except NoMatches:
      return False
    ordered = self._display_sessions or self.prioritize_sessions(
      self.filtered_sessions, self.app.state.pinned
    )
    for index, meta in enumerate(ordered):
      if meta.path == path:
        text = self.description_preview(self.app.state.get_description(path))
        if str(path) in self.app.state.pinned:
          text = self.pinned_markup(text)
        try:
          table.update_cell_at((index, 0), text)
          table.refresh_row(index)
        except Exception:
          self.refresh_sessions_view()
        return True
    return False

  def _select_session_by_index(self, table: SessionTable, index: int) -> None:
    if index < 0 or index >= len(self._display_sessions):
      return
    table.cursor_coordinate = (index, 0)
    table.action_select_cursor()

  async def on_key(self, event: Key) -> None:
    if event.key == "enter":
      await self.app.action_open_detail()
      event.stop()

  @property
  def sessions(self) -> List[SessionMeta]:
    return list(self._sessions)

  @staticmethod
  def description_preview(text: str, limit: int = 60) -> str:
    stripped = text.strip()
    if not stripped:
      return ""
    first_line = stripped.splitlines()[0]
    if len(first_line) <= limit:
      return first_line
    return first_line[: max(limit - 1, 1)] + "…"

  @staticmethod
  def pinned_markup(value: str) -> str:
    content = value if value else " "
    return f"[bold #f5e0dc]{content}[/]"

  @staticmethod
  def format_cwd(meta: SessionMeta) -> str:
    if not meta.cwd:
      return ""
    parts = list(meta.cwd.parts)
    if meta.cwd.is_absolute():
      # leave leading slash as is
      prefix = parts[:1]
      remainder = parts[1:]
    else:
      prefix = []
      remainder = parts

    abbreviated = [component[:1] if idx < len(remainder) - 1 else component for idx, component in enumerate(remainder)]
    reconstructed = prefix + abbreviated
    return Path(*reconstructed).as_posix()

  @staticmethod
  def prioritize_sessions(
    sessions: List[SessionMeta], pinned_paths: Iterable[str]
  ) -> List[SessionMeta]:
    pinned_set = set(pinned_paths)
    return sorted(
      sessions,
      key=lambda meta: (
        0 if str(meta.path) in pinned_set else 1,
        -meta.updated_at.timestamp(),
        meta.id,
      ),
    )
