"""Overlay screen for editing session descriptions."""

from __future__ import annotations

from typing import Callable

from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Static, TextArea


class DescriptionOverlay(Screen[None]):
  """Modal overlay that captures and saves session descriptions."""

  BINDINGS = [
    Binding("escape", "dismiss", "Close"),
    Binding("enter", "save", "Save"),
  ]

  def __init__(self, current: str, on_save: Callable[[str], None]) -> None:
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


__all__ = ["DescriptionOverlay"]
