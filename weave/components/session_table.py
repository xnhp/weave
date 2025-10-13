"""Session list table widget."""

from textual.widgets import DataTable


class SessionTable(DataTable):
  """Table listing sessions."""

  def on_mount(self) -> None:
    self.cursor_type = "row"
    self.zebra_stripes = True
    self.show_header = True
    # "Session" and "Location" columns intentionally hidden for now
    self.add_columns("Started", "Updated", "Messages", "Description")


__all__ = ["SessionTable"]
