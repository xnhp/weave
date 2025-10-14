"""Integration tests for the Weave TUI using Textual's Pilot API."""

from __future__ import annotations

import asyncio

from pathlib import Path
from textual.widgets import DataTable
from textual.css.query import NoMatches

from weave.app import ReloadCommandProvider, WeaveApp
import pytest

from weave import state as weave_state
from weave.screens import SessionDetailScreen, SessionOverviewScreen
from weave.components.session_detail import SessionMessagesTable
from weave.components.session_table import SessionTable


async def _launch_and_interact() -> None:
  app = WeaveApp()
  async with app.run_test() as pilot:
    await pilot.pause(0.2)
    await app.action_reload_sessions(select_first=True)
    table = await _wait_for_table(app, pilot)
    screen = app._overview_screen
    assert screen is not None
    assert table.row_count == len(screen.sessions)
    if table.row_count:
      first_row = table.get_row_at(0)
      assert len(first_row) == 5

    sessions = screen.sessions
    if sessions:
      pinned_path = str(sessions[0].path)
      app._state.pinned = {pinned_path}
      await app.action_reload_sessions(select_first=True)
      table = app.query_one("#session-table", DataTable)
      assert table.row_count
      assert table.get_row_index(pinned_path) == 0


async def _wait_for_table(app: WeaveApp, pilot) -> DataTable:
  screen = app._overview_screen
  assert screen is not None
  for _ in range(40):
    if screen.is_mounted:
      try:
        return screen.query_one(SessionTable)
      except NoMatches:
        pass
    await pilot.pause(0.05)
  raise AssertionError("Session table did not mount")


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
        screen = app._overview_screen
        assert screen is not None
        assert screen.sessions

        first_meta = screen.sessions[0]
        app._state.set_description(first_meta.path, first_note)
        await app.action_reload_sessions()
        await pilot.pause(0.1)

        return first_meta.path

    first_path = asyncio.run(scenario())

    reload_app = WeaveApp()
    assert reload_app._state.get_description(first_path) == first_note

    async def verify_reload() -> None:
      async with reload_app.run_test() as pilot:
        await pilot.pause(0.2)
        await reload_app.action_reload_sessions(select_first=True)
        table = await _wait_for_table(reload_app, pilot)
        idx = table.get_row_index(str(first_path))
        assert (
          table.get_cell_at((idx, 0))
          == SessionOverviewScreen.description_preview(first_note)
        )

    asyncio.run(verify_reload())
  finally:
    weave_state.PINNED_FILE = original_file
    weave_state.WEAVE_HOME = original_home


def test_session_navigation_keys() -> None:
  async def scenario() -> None:
    app = WeaveApp()
    async with app.run_test() as pilot:
      await pilot.pause(0.2)
      await app.action_reload_sessions(select_first=True)
      screen = app._overview_screen
      assert screen is not None
      if not screen.sessions:
        pytest.skip("No sessions available to test navigation.")
      assert isinstance(app.screen, SessionOverviewScreen)

      await pilot.press("enter")
      await pilot.pause(0.1)
      assert isinstance(app.screen, SessionDetailScreen)

      await pilot.press("escape")
      await pilot.pause(0.1)
      assert isinstance(app.screen, SessionOverviewScreen)

      await pilot.press("enter")
      await pilot.pause(0.1)
      assert isinstance(app.screen, SessionDetailScreen)

      await pilot.press("q")
      await pilot.pause(0.1)
      assert isinstance(app.screen, SessionOverviewScreen)

  asyncio.run(scenario())


def test_session_detail_populates_on_first_entry() -> None:
  async def scenario() -> None:
    app = WeaveApp()
    async with app.run_test() as pilot:
      await pilot.pause(0.2)
      await app.action_reload_sessions(select_first=True)
      await pilot.pause(0.1)
      screen = app._overview_screen
      assert screen is not None
      if not screen.sessions:
        pytest.skip("No sessions available to open detail view.")

      await pilot.press("enter")
      await pilot.pause(0.1)

      table = app.query_one(SessionMessagesTable)
      assert table.row_count > 0, "Session detail should populate on first entry"

  asyncio.run(scenario())


def test_command_palette_invocation() -> None:
  async def scenario() -> None:
    app = WeaveApp()
    async with app.run_test() as pilot:
      await pilot.pause(0.2)
      await app.action_reload_sessions(select_first=True)
      await pilot.pause(0.1)
      await pilot.press("ctrl+p")
      await pilot.pause(0.1)
      assert any(
        screen.__class__.__name__ == "CommandPalette"
        for screen in app.screen_stack
      ), "Command palette should appear when pressing Ctrl+P"

  asyncio.run(scenario())


def test_command_palette_includes_reload() -> None:
  async def scenario() -> None:
    app = WeaveApp()
    async with app.run_test() as pilot:
      await pilot.pause(0.1)
      provider = ReloadCommandProvider(app.screen)
      hits = [
        hit async for hit in provider.discover()
      ]
      assert any(
        hit.text == ReloadCommandProvider.COMMAND_TITLE for hit in hits
      ), "Reload command should be discoverable in the command palette"

  asyncio.run(scenario())
