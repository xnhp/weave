"""Session detail screen."""

from __future__ import annotations

from typing import Optional

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Footer

from ..components import SessionDetail
from ..sessions import Session


class SessionDetailScreen(Screen[None]):
  """Screen that renders details for a single session."""

  BINDINGS = [
    Binding("escape", "back", "Back"),
    Binding("q", "back", "Back"),
  ]

  def __init__(self) -> None:
    super().__init__()
    self._pending_session: Optional[Session] = None
    self._pending_description: str = ""

  def compose(self) -> ComposeResult:
    yield SessionDetail(id="detail-panel")
    yield Footer()

  def on_mount(self) -> None:
    self._apply_pending()

  def on_show(self) -> None:
    self._apply_pending()

  def set_session(self, session: Session, description: str) -> None:
    """Populate the view with the given session payload."""
    self._pending_session = session
    self._pending_description = description
    self._apply_pending()

  def current_session(self) -> Optional[Session]:
    if not self.is_mounted:
      return self._pending_session
    view = self.query_one(SessionDetail)
    return view.current_session()

  def get_selected_item(self):
    if not self.is_mounted:
      return None
    view = self.query_one(SessionDetail)
    return view.get_selected_item()

  def update_description(self, description: str) -> None:
    if not self.is_mounted:
      self._pending_description = description
      return
    view = self.query_one(SessionDetail)
    view.update_description(description)

  def clear(self) -> None:
    if self.is_mounted:
      view = self.query_one(SessionDetail)
      view.clear_session()
    self._pending_session = None
    self._pending_description = ""

  async def action_back(self) -> None:
    await self.app.action_back_to_overview()

  def _apply_pending(self) -> None:
    if not self.is_mounted or self._pending_session is None:
      return
    view = self.query_one(SessionDetail)
    view.show_session(self._pending_session, self._pending_description)
    self._pending_session = None
    self._pending_description = ""
