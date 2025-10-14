"""Session detail screen."""

from __future__ import annotations

from typing import Optional

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Footer, Header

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
    self._current_session: Optional[Session] = None
    self._current_description: str = ""

  def compose(self) -> ComposeResult:
    yield Header(show_clock=True)
    yield SessionDetail(id="detail-panel")
    yield Footer()

  def on_show(self) -> None:
    if self._pending_session is not None:
      self._show_session(self._pending_session, self._pending_description)
      self._pending_session = None
      self._pending_description = ""

  def set_session(self, session: Session, description: str) -> None:
    """Populate the view with the given session payload."""
    if self.is_mounted:
      self._show_session(session, description)
      self._pending_session = None
      self._pending_description = ""
    else:
      self._pending_session = session
      self._pending_description = description

  def current_session(self) -> Optional[Session]:
    if self._current_session is not None:
      return self._current_session
    return self._pending_session

  def get_selected_item(self):
    if not self.is_mounted or self._current_session is None:
      return None
    view = self.query_one(SessionDetail)
    return view.get_selected_item()

  def update_description(self, description: str) -> None:
    if self.is_mounted and self._current_session is not None:
      view = self.query_one(SessionDetail)
      view.update_description(description)
      self._current_description = description
      return
    self._pending_description = description

  def clear(self) -> None:
    if self.is_mounted:
      view = self.query_one(SessionDetail)
      view.clear_session()
    self._pending_session = None
    self._pending_description = ""
    self._current_session = None
    self._current_description = ""

  async def action_back(self) -> None:
    await self.app.action_back_to_overview()

  def _show_session(self, session: Session, description: str) -> None:
    view = self.query_one(SessionDetail)
    view.show_session(session, description)
    self._current_session = session
    self._current_description = description
