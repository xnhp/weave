"""Session detail screen."""

from __future__ import annotations

from typing import Optional

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Footer

from ..components import SessionDetail, DeleteMessageModal
from ..sessions import Session, delete_message_by_index, delete_messages_from_index


class SessionDetailScreen(Screen[None]):
  """Screen that renders details for a single session."""

  BINDINGS = [
    Binding("escape", "back", "Back"),
    Binding("q", "back", "Back"),
    Binding("delete", "delete_message", "Delete Message"),
    Binding("shift+delete", "delete_from_here", "Delete From Here"),
  ]

  def __init__(self) -> None:
    super().__init__()
    self._pending_session: Optional[Session] = None
    self._pending_name: str = ""
    self._current_session: Optional[Session] = None
    self._current_name: str = ""
    self._filter_mode: str = "default"
    self._pending_filter_mode: Optional[str] = "default"
    self._formatting_enabled: bool = False
    self._pending_formatting: Optional[bool] = False

  def compose(self) -> ComposeResult:
    yield SessionDetail(id="detail-panel")
    yield Footer()

  def on_show(self) -> None:
    self._apply_preferences()
    if self._pending_session is not None:
      self._show_session(self._pending_session, self._pending_name)
      self._pending_session = None
      self._pending_name = ""

  def set_session(self, session: Session, name: str) -> None:
    """Populate the view with the given session payload."""
    if self.is_mounted:
      self._show_session(session, name)
      self._pending_session = None
      self._pending_name = ""
    else:
      self._pending_session = session
      self._pending_name = name

  def current_session(self) -> Optional[Session]:
    if self._current_session is not None:
      return self._current_session
    return self._pending_session

  def get_selected_item(self):
    if not self.is_mounted or self._current_session is None:
      return None
    view = self.query_one(SessionDetail)
    return view.get_selected_item()

  def update_name(self, name: str) -> None:
    if self.is_mounted and self._current_session is not None:
      view = self.query_one(SessionDetail)
      view.update_name(name)
      self._current_name = name
      return
    self._pending_name = name

  def clear(self) -> None:
    if self.is_mounted:
      view = self.query_one(SessionDetail)
      view.clear_session()
    self._pending_session = None
    self._pending_name = ""
    self._current_session = None
    self._current_name = ""

  def set_filter_mode(self, mode: str) -> None:
    self._filter_mode = mode
    if self.is_mounted:
      view = self.query_one(SessionDetail)
      view.set_filter_mode(mode)
    else:
      self._pending_filter_mode = mode

  def set_formatting(self, enabled: bool) -> None:
    self._formatting_enabled = enabled
    if self.is_mounted:
      view = self.query_one(SessionDetail)
      view.set_formatting(enabled)
    else:
      self._pending_formatting = enabled

  async def action_back(self) -> None:
    await self.app.action_back_to_overview()

  def _show_session(self, session: Session, name: str) -> None:
    view = self.query_one(SessionDetail)
    view.show_session(session, name)
    self._current_session = session
    self._current_name = name

  def _apply_preferences(self) -> None:
    if not self.is_mounted:
      return
    view = self.query_one(SessionDetail)
    if self._pending_filter_mode is not None:
      view.set_filter_mode(self._pending_filter_mode)
      self._pending_filter_mode = None
    if self._pending_formatting is not None:
      view.set_formatting(self._pending_formatting)
      self._pending_formatting = None

  async def action_delete_message(self) -> None:
    """Delete the currently selected message."""
    if not self._current_session:
      return
    
    selected_item = self.get_selected_item()
    if not selected_item:
      self.app.notify("No message selected", severity="warning")
      return
    
    # Show confirmation modal
    modal = DeleteMessageModal(self._current_session, selected_item, delete_mode="single")
    confirmed = await self.app.push_screen_wait(modal)
    
    if confirmed:
      success = delete_message_by_index(self._current_session.meta.path, selected_item.index)
      if success:
        self.app.notify(f"Deleted message #{selected_item.index + 1}", severity="information")
        # Reload the session to reflect changes
        await self._reload_current_session()
      else:
        self.app.notify("Failed to delete message", severity="error")

  async def action_delete_from_here(self) -> None:
    """Delete the currently selected message and all messages after it."""
    if not self._current_session:
      return
    
    selected_item = self.get_selected_item()
    if not selected_item:
      self.app.notify("No message selected", severity="warning")
      return
    
    # Show confirmation modal
    modal = DeleteMessageModal(self._current_session, selected_item, delete_mode="from_here")
    confirmed = await self.app.push_screen_wait(modal)
    
    if confirmed:
      deleted_count = delete_messages_from_index(self._current_session.meta.path, selected_item.index)
      if deleted_count > 0:
        self.app.notify(f"Deleted {deleted_count} messages", severity="information")
        # Reload the session to reflect changes
        await self._reload_current_session()
      else:
        self.app.notify("No messages were deleted", severity="warning")

  async def _reload_current_session(self) -> None:
    """Reload the current session from disk to reflect changes."""
    if not self._current_session:
      return
    
    # Trigger a reload in the main app
    await self.app.action_reload_sessions()
    
    # Re-open the same session if it still exists
    try:
      from ..sessions import load_session
      updated_session = load_session(self._current_session.meta.path)
      self.set_session(updated_session, self._current_name)
    except (OSError, ValueError):
      # Session file might have been corrupted or deleted
      self.app.notify("Session file no longer accessible", severity="error")
      await self.action_back()
