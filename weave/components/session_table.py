"""Session list table widget."""

from .weave_table import WeaveDataTable


class SessionTable(WeaveDataTable):
  """Table listing sessions."""

  def on_mount(self) -> None:
    super().on_mount()
    # "Session" and "Location" columns intentionally hidden for now
    self.add_columns("Name", "CWD", "Messages", "Updated", "Started")


__all__ = ["SessionTable"]
