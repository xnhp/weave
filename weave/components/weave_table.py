"""Common data table base class for Weave tables."""

from textual.binding import Binding
from textual.widgets import DataTable


class WeaveDataTable(DataTable):
  """Data table with shared Weave defaults and key bindings."""

  BINDINGS = [
    *DataTable.BINDINGS,
    Binding("j", "cursor_down", show=False),
    Binding("k", "cursor_up", show=False),
  ]

  def on_mount(self) -> None:
    self.cursor_type = "row"
    self.zebra_stripes = True
    self.show_header = True


__all__ = ["WeaveDataTable"]
