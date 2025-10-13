"""Session message table widget."""

from textual.widgets import DataTable


class SessionMessagesTable(DataTable):
  """Table listing messages inside a session."""

  def on_mount(self) -> None:
    self.cursor_type = "row"
    self.zebra_stripes = True
    self.show_header = True
    self.add_columns("#", "Time", "Role", "Type", "Summary")


__all__ = ["SessionMessagesTable"]
