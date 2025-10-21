"""Session detail panel widget."""

from __future__ import annotations

import json
from typing import Dict, List, Optional

from textual.css.query import NoMatches
from textual.app import ComposeResult
from textual.widgets import DataTable, Static
from textual.containers import Container, ScrollableContainer

from ..config import DEFAULT_FILTER_MODE
from ..formatting import format_timestamp
from ..sessions import Session, SessionItem
from .session_messages_table import SessionMessagesTable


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

  def __init__(self, **kwargs: object) -> None:
    super().__init__(**kwargs)
    self._session: Optional[Session] = None
    self._row_to_item: Dict[str, SessionItem] = {}
    self._visible_row_keys: List[str] = []
    self._name: str = ""
    self._filter_mode: str = DEFAULT_FILTER_MODE
    self._format_messages: bool = False

  def compose(self) -> ComposeResult:
    yield Static("Select a session to view details.", id="detail-header")
    yield SessionMessagesTable(id="message-table")
    with ScrollableContainer(id="message-detail"):
      yield Static("", id="message-content")

  def show_session(self, session: Session, name: str = "") -> None:
    self._session = session
    self._name = name
    try:
      header = self.query_one("#detail-header", Static)
    except NoMatches:
      return
    header.update(self._format_header(session, name))
    self._render_items()

  def _update_message_detail(self, item: SessionItem) -> None:
    try:
      container = self.query_one("#message-detail", ScrollableContainer)
      content = self.query_one("#message-content", Static)
    except NoMatches:
      return
    formatted_payload = self._format_item_payload(item)
    if formatted_payload is not None:
      formatted = formatted_payload
    else:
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
    self._name = ""
    try:
      header = self.query_one("#detail-header", Static)
    except NoMatches:
      return
    header.update("Select a session to view details.")
    self._render_items()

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
    if self._filter_mode == "default":
      visible_items = [item for item in visible_items if item.role]

    restored_row_index: Optional[int] = None
    for row_index, item in enumerate(visible_items):
      key = str(item.index)
      table.add_row(
        str(item.index),
        format_timestamp(item.timestamp),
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

  def update_name(self, name: str) -> None:
    """Refresh the header to reflect a renamed active session."""
    if not self._session:
      return
    self._name = name
    try:
      header = self.query_one("#detail-header", Static)
    except NoMatches:
      return
    header.update(self._format_header(self._session, name))

  def set_filter_mode(self, mode: str) -> None:
    if mode == self._filter_mode:
      return
    self._filter_mode = mode
    self._render_items(preserve_selection=True)

  def set_formatting(self, enabled: bool) -> None:
    if enabled == self._format_messages:
      return
    self._format_messages = enabled
    self._render_items(preserve_selection=True)

  @staticmethod
  def _format_header(session: Session, name: str) -> str:
    clean_name = name.strip()
    if not clean_name:
      clean_name = "(none)"
    cwd_text = ""
    if session.meta.cwd:
      cwd_text = str(session.meta.cwd)
    else:
      cwd_text = "(unknown)"
    return (
      f"Session {session.meta.id}\n"
      f"Started: {format_timestamp(session.meta.started_at)}\n"
      f"Updated: {format_timestamp(session.meta.updated_at)}\n"
      f"Messages: {len(session.items)}\n"
      f"CWD: {cwd_text}\n"
      f"Name: {clean_name}"
    )

  def _format_item_payload(self, item: SessionItem) -> Optional[str]:
    if not self._format_messages:
      return None
    payload = item.raw_payload
    if not isinstance(payload, dict):
      return None
    payload_type = payload.get("type")
    source_type = item.type
    if source_type != "message" and payload_type != "message":
      return None
    content = payload.get("content")
    texts: List[str] = []
    if isinstance(content, list):
      for chunk in content:
        if not isinstance(chunk, dict):
          continue
        text = chunk.get("text")
        if isinstance(text, str):
          texts.append(text.strip())
    elif isinstance(content, str):
      texts.append(content.strip())
    if not texts:
      return None
    return "\n\n".join(part for part in texts if part)


__all__ = ["SessionDetail"]
