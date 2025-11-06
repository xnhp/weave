"""Confirmation modal for deleting messages from sessions."""

from __future__ import annotations

from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from ..sessions import Session, SessionItem


class DeleteMessageModal(ModalScreen[bool]):
    """Modal asking the user to confirm message deletion."""

    DEFAULT_CSS = """
    DeleteMessageModal {
        align: center middle;
    }

    #delete-message-content {
        background: #1e1e2e;
        border: thick #f38ba8;
        width: 60;
        height: auto;
        min-height: 12;
        padding: 2;
    }

    #delete-message-text {
        background: #1e1e2e;
        color: #cdd6f4;
        text-align: center;
        margin-bottom: 2;
        height: auto;
    }

    #delete-message-buttons {
        width: 100%;
        height: 3;
        align: center bottom;
    }

    #delete-message-buttons Button {
        margin: 0 1;
        min-width: 10;
    }
    """

    BINDINGS = [
        Binding("y", "confirm", "Yes"),
        Binding("enter", "confirm", "Yes", show=False),
        Binding("n", "cancel", "No"),
        Binding("escape", "cancel", "Cancel"),
    ]

    def __init__(self, session: Session, message_item: SessionItem, delete_mode: str = "single") -> None:
        super().__init__(id="delete-message-modal")
        self._session = session
        self._message_item = message_item
        self._delete_mode = delete_mode
        
        if delete_mode == "single":
            self._message = (
                f"Delete message #{message_item.index + 1}?\n\n"
                f"Role: {message_item.role or 'system'}\n"
                f"Summary: {message_item.summary[:60]}...\n\n"
                "This action cannot be undone."
            )
        elif delete_mode == "from_here":
            remaining_count = len(session.items) - message_item.index
            self._message = (
                f"Delete message #{message_item.index + 1} and all {remaining_count - 1} messages after it?\n\n"
                f"This will remove {remaining_count} messages from the session.\n"
                "This action cannot be undone."
            )
        else:
            self._message = "Delete selected messages? This action cannot be undone."

    def compose(self):
        with Vertical(id="delete-message-content"):
            yield Static(self._message, id="delete-message-text")
            with Horizontal(id="delete-message-buttons"):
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


__all__ = ["DeleteMessageModal"]