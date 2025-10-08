"""Integration tests for the Weave TUI using Textual's Pilot API."""

from __future__ import annotations

import asyncio

from pathlib import Path
from textual.widgets import DataTable, TextArea

from weave.app import WeaveApp
from weave.sessions import SessionMeta
from weave import state as weave_state


async def _launch_and_interact() -> None:
  app = WeaveApp()
  async with app.run_test() as pilot:
    await pilot.pause(0.2)
    table = app.query_one("#session-table", DataTable)
    assert table.row_count == len(app.filtered_sessions)
    if table.row_count:
      first_row = table.get_row_at(0)
      assert len(first_row) == 4

    if app.filtered_sessions:
      pinned_path = str(app.filtered_sessions[0].path)
      app._state.pinned = {pinned_path}
      app._render_table()
      await pilot.pause(0.1)
      assert app._display_sessions
      assert app._display_sessions[0].path == app.filtered_sessions[0].path


def test_app_initialises_and_handles_filter_input() -> None:
  asyncio.run(_launch_and_interact())


def test_description_persists_between_sessions_and_runs(tmp_path: Path) -> None:
  original_file = weave_state.PINNED_FILE
  original_home = weave_state.WEAVE_HOME
  weave_state.WEAVE_HOME = tmp_path
  weave_state.PINNED_FILE = tmp_path / "pinned.json"
  weave_state.PINNED_FILE.parent.mkdir(parents=True, exist_ok=True)

  first_note = "First test note"

  try:
    async def scenario() -> Path:
      app = WeaveApp()
      async with app.run_test() as pilot:
        await pilot.pause(0.2)
        assert app.filtered_sessions

        first_meta = app.filtered_sessions[0]
        app._state.set_description(first_meta.path, first_note)
        app._render_table()
        await pilot.pause(0.1)

        return first_meta.path

    first_path = asyncio.run(scenario())

    reload_app = WeaveApp()
    assert reload_app._state.get_description(first_path) == first_note

    async def verify_reload() -> None:
      async with reload_app.run_test() as pilot:
        await pilot.pause(0.2)
        table = reload_app.query_one('#session-table', DataTable)
        idx = table.get_row_index(str(first_path))
        assert table.get_cell_at((idx, 3)) == reload_app._description_preview(first_note)

    asyncio.run(verify_reload())
  finally:
    weave_state.PINNED_FILE = original_file
    weave_state.WEAVE_HOME = original_home
