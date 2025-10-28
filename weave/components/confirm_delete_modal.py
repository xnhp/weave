"""Confirmation modal for deleting sessions."""

from __future__ import annotations

from textual.binding import Binding
from textual.containers import Horizontal
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from ..sessions import Session


class ConfirmDeleteModal(ModalScreen[bool]):
  """Modal asking the user to confirm session deletion."""

  BINDINGS = [
    Binding("y", "confirm", "Yes"),
    Binding("enter", "confirm", "Yes", show=False),
    Binding("n", "cancel", "No"),
    Binding("escape", "cancel", "Cancel"),
  ]

  def __init__(self, session: Session) -> None:
    super().__init__(id="confirm-delete-modal")
    self._session = session
    self._message = (
      f"Delete session {session.meta.id}? "
      "This will permanently remove the session file."
    )

  def compose(self):
    yield Static(self._message, id="confirm-delete-message")
    with Horizontal(id="confirm-delete-buttons"):
      yield Button("Cancel", id="cancel", variant="primary")
      yield Button("Delete", id="confirm", variant="error")

  def action_confirm(self) -> None:
    self.dismiss(True)

  def action_cancel(self) -> None:
    self.dismiss(False)

  def on_button_pressed(self, event: Button.Pressed) -> None:
    if event.button.id == "confirm":
      self.action_confirm()
    else:
      self.action_cancel()


__all__ = ["ConfirmDeleteModal"]
