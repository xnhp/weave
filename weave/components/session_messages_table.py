"""Session message table widget."""

from .weave_table import WeaveDataTable


class SessionMessagesTable(WeaveDataTable):
  """Table listing messages inside a session."""

  def on_mount(self) -> None:
    super().on_mount()
    self.add_columns("#", "Time", "Role", "Type", "Summary")


__all__ = ["SessionMessagesTable"]
