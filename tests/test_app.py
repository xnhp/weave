"""Integration tests for the Weave TUI using Textual's Pilot API."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

import yaml

from textual.widgets import DataTable, Static, Tree
from textual.css.query import NoMatches

from weave.app import ReloadCommandProvider, SessionCommandProvider, WeaveApp
import pytest

from weave import sessions as weave_sessions
import weave.config as weave_config
import weave.screens.session_overview_screen as overview_module
from weave.sessions import Session, read_session_meta
from weave.screens import (
  SessionDetailScreen,
  SessionOverviewScreen,
  SessionTreeScreen,
)
from weave.components.confirm_delete_modal import ConfirmDeleteModal
from weave.components.session_detail import SessionMessagesTable
from weave.components.session_table import SessionTable
import weave.session_commands as session_commands
import weave.screens.session_tree_screen as session_tree_screen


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
      assert "/" in first_row[1] or first_row[1] == ""

    sessions = screen.sessions
    if sessions:
      pinned_path = str(sessions[0].path)
      app._state.pinned = {pinned_path}
      await app.action_reload_sessions(select_first=True)
      table = await _wait_for_table(app, pilot)
      assert table.row_count
      assert table.get_row_index(pinned_path) == 0


async def _wait_for_table(app: WeaveApp, pilot) -> DataTable:
  for _ in range(40):
    try:
      screen = app.screen
      if isinstance(screen, SessionOverviewScreen):
        return screen.query_one(SessionTable)
    except NoMatches:
      await pilot.pause(0.05)
  raise AssertionError("Session table did not mount")


def _create_sample_session(root: Path) -> Path:
  root.mkdir(parents=True, exist_ok=True)
  session_path = root / "sample-session.jsonl"
  lines = [
    {
      "type": "session_meta",
      "timestamp": "2024-01-01T00:00:00Z",
      "payload": {
        "id": "sample-session",
        "name": "Sample Session",
        "cwd": "/foo/bar/baz",
        "timestamp": "2024-01-01T00:00:00Z",
      },
    },
    {
      "type": "response_item",
      "timestamp": "2024-01-01T00:05:00Z",
      "payload": {
        "role": "user",
        "type": "message",
        "content": [
          {
            "type": "input_text",
            "text": "YOu can remove keyboard shortcuts from the basic knowledge.",
          },
        ],
      },
    },
    {
      "type": "response_item",
      "timestamp": "2024-01-01T00:06:00Z",
      "payload": {
        "role": "assistant",
        "type": "message",
        "content": [
          {"type": "output_text", "text": "Assistant response."},
        ],
      },
    },
    {
      "type": "system_event",
      "timestamp": "2024-01-01T00:07:00Z",
      "payload": {
        "content": "Internal event without role.",
      },
    },
  ]
  with session_path.open("w", encoding="utf-8") as handle:
    for entry in lines:
      handle.write(json.dumps(entry))
      handle.write("\n")
  return session_path


def _user_message(timestamp: str, text: str) -> dict:
  return {
    "type": "response_item",
    "timestamp": timestamp,
    "payload": {
      "type": "message",
      "role": "user",
      "content": [
        {
          "type": "input_text",
          "text": text,
        }
      ],
    },
  }


def _assistant_message(timestamp: str, text: str) -> dict:
  return {
    "type": "response_item",
    "timestamp": timestamp,
    "payload": {
      "type": "message",
      "role": "assistant",
      "content": [
        {
          "type": "output_text",
          "text": text,
        }
      ],
    },
  }


def _create_branching_sessions(root: Path) -> list[Path]:
  root.mkdir(parents=True, exist_ok=True)
  base_time = "2025-02-01T12:00:00+00:00"
  follow_up_time = "2025-02-01T12:05:00+00:00"
  extra_time = "2025-02-01T12:10:00+00:00"

  base_messages = [
    _user_message(base_time, "Initial question"),
    _assistant_message(follow_up_time, "Initial answer"),
    _user_message(extra_time, "Follow up root"),
  ]

  branch_messages = [
    _user_message(base_time, "Initial question"),
    _assistant_message(follow_up_time, "Initial answer"),
    _assistant_message("2025-02-01T12:15:00+00:00", "Branch divergence"),
  ]

  def _write(path: Path, session_id: str, timestamp: str, name: str, messages: list[dict], cwd: str | None = None) -> Path:
    meta_entry = {
      "type": "session_meta",
      "timestamp": timestamp,
      "payload": {
        "id": session_id,
        "timestamp": timestamp,
        "name": name,
        **({"cwd": cwd} if cwd else {}),
      },
    }
    content = "\n".join([json.dumps(meta_entry)] + [json.dumps(message) for message in messages]) + "\n"
    path.write_text(content, encoding="utf-8")
    os.utime(path, None)
    return path

  root_path = _write(
    root / "root.jsonl",
    "root-session",
    base_time,
    "Root",
    base_messages,
    "/foo/bar/root",
  )
  branch_path = _write(
    root / "branch.jsonl",
    "branch-session",
    "2025-02-01T12:20:00+00:00",
    "Branch",
    branch_messages,
    "/foo/bar/branch",
  )
  return [root_path, branch_path]


def _create_session_with_instructions(root: Path) -> Path:
  root.mkdir(parents=True, exist_ok=True)
  session_path = root / "with-instructions.jsonl"
  timestamp = "2025-03-01T08:00:00+00:00"
  meta_entry = {
    "type": "session_meta",
    "timestamp": timestamp,
    "payload": {
      "id": "instructions-session",
      "timestamp": timestamp,
      "cwd": "/home/ben/projects/example",
    },
  }
  messages = [
    _instruction_message(timestamp, "<user_instructions>\nDo not include this.\n</user_instructions>"),
    _instruction_message(timestamp, "<environment_context>\nExample context.\n</environment_context>"),
    _user_message("2025-03-01T08:05:00+00:00", "Actual user request"),
    _assistant_message("2025-03-01T08:06:00+00:00", "Assistant response"),
  ]
  content = "\n".join([json.dumps(meta_entry)] + [json.dumps(message) for message in messages]) + "\n"
  session_path.write_text(content, encoding="utf-8")
  return session_path


def test_app_initialises_and_handles_filter_input() -> None:
  asyncio.run(_launch_and_interact())


def test_session_name_roundtrip() -> None:
  candidates = list(weave_sessions.DEFAULT_SESSIONS_ROOT.rglob("*.jsonl"))
  if not candidates:
    pytest.skip("No sessions available to validate session names.")
  target = candidates[0]
  original_content = target.read_text(encoding="utf-8")
  new_name = "First test name"

  try:
    stored = weave_sessions.set_session_name(target, new_name)
    assert stored == new_name
    refreshed_meta = weave_sessions.read_session_meta(target)
    assert refreshed_meta.name == new_name

    async def scenario() -> None:
      app = WeaveApp()
      async with app.run_test() as pilot:
        await pilot.pause(0.2)
        await app.action_reload_sessions(select_path=target)
        await pilot.pause(0.1)
        table = await _wait_for_table(app, pilot)
        try:
          row_index = table.get_row_index(str(target))
        except KeyError:
          pytest.skip("Updated session not present in overview table.")
        cell = table.get_cell_at((row_index, 0))
        assert (
          cell == SessionOverviewScreen.name_preview(new_name)
        ), "Session overview should display updated name."
        screen = app._overview_screen
        assert screen is not None
        matching = [meta for meta in screen.sessions if meta.path == target]
        assert matching
        assert matching[0].name == new_name

    asyncio.run(scenario())
  finally:
    target.write_text(original_content, encoding="utf-8")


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

      detail_screen = app.screen
      assert isinstance(detail_screen, SessionDetailScreen)
      table = detail_screen.query_one(SessionMessagesTable)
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



def test_find_title_session_command(monkeypatch, tmp_path):
  new_title = "Awesome Session Title"
  sessions_root = tmp_path / "sessions"
  _create_session_with_instructions(sessions_root)

  monkeypatch.setattr(
    weave_sessions,
    "DEFAULT_SESSIONS_ROOT",
    sessions_root,
    raising=False,
  )
  monkeypatch.setattr(
    overview_module,
    "discover_sessions",
    lambda root=None: weave_sessions.discover_sessions(root=sessions_root),
    raising=False,
  )

  captured_prompt: dict[str, str] = {}

  async def scenario() -> None:
    app = WeaveApp()

    async with app.run_test() as pilot:
      await pilot.pause(0.2)
      await app.action_reload_sessions(select_first=True)
      await pilot.pause(0.1)
      screen = app._overview_screen
      assert screen is not None and screen.sessions

      table = await _wait_for_table(app, pilot)
      first_row = table.get_row_at(0)
      assert "Actual user request" in first_row[0]

      monkeypatch.setattr(
        session_commands.FindTitleCommand,
        "_load_api_key",
        lambda self: "test-api-key",
      )

      def fake_call(self, key, prompt):
        captured_prompt["prompt"] = prompt
        return new_title

      monkeypatch.setattr(
        session_commands.FindTitleCommand,
        "_call_openai",
        fake_call,
      )

      saved: dict[str, str] = {}

      def fake_save(path, text):
        saved["text"] = text
        return text

      monkeypatch.setattr(app, "_save_session_name", fake_save)

      await app.run_session_command("Find title")
      assert saved.get("text") == new_title
      prompt_text = captured_prompt.get("prompt", "")
      assert "<user_instructions>" not in prompt_text
      assert "<environment_context>" not in prompt_text

  asyncio.run(scenario())


def test_session_command_provider_context():
  async def scenario() -> None:
    app = WeaveApp()

    async with app.run_test() as pilot:
      await pilot.pause(0.2)
      await app.action_reload_sessions(select_first=True)

      overview_provider = SessionCommandProvider(app.screen)
      overview_names = [
        command.name for command in overview_provider._available_commands()
      ]
      assert "Resume session" in overview_names
      assert "Branch to selection" not in overview_names

      await app.action_open_detail()
      await pilot.pause(0.1)
      detail_provider = SessionCommandProvider(app.screen)
      detail_names = [
        command.name for command in detail_provider._available_commands()
      ]
      assert "Branch to selection" in detail_names

      await app.action_show_session_tree()
      await pilot.pause(0.1)
      assert isinstance(app.screen, SessionTreeScreen)
      tree_provider = SessionCommandProvider(app.screen)
      tree_names = [
        command.name for command in tree_provider._available_commands()
      ]
      assert "Resume session" in tree_names
      assert "Branch to selection" not in tree_names

      await app.action_back_to_overview()
      await pilot.pause(0.1)

  asyncio.run(scenario())

def test_message_filter_toggle_persists(monkeypatch, tmp_path):
  sessions_root = tmp_path / "sessions"
  _create_sample_session(sessions_root)
  monkeypatch.setattr(
    weave_sessions,
    "DEFAULT_SESSIONS_ROOT",
    sessions_root,
    raising=False,
  )
  config_path = tmp_path / "config.yaml"
  monkeypatch.setattr(weave_config, "CONFIG_FILE", config_path, raising=False)
  monkeypatch.setattr(
    overview_module,
    "discover_sessions",
    lambda root=None: weave_sessions.discover_sessions(root=sessions_root),
    raising=False,
  )

  async def scenario() -> None:
    app = WeaveApp()
    async with app.run_test() as pilot:
      await pilot.pause(0.1)
      await app.action_reload_sessions(select_first=True)
      await pilot.press("enter")
      await pilot.pause(0.1)
      detail_screen = app.screen
      assert isinstance(detail_screen, SessionDetailScreen)
      table = detail_screen.query_one(SessionMessagesTable)
      assert (
        table.row_count == 2
      ), "Default filter should show only role-bearing messages"

      await app.action_toggle_message_filter()
      await pilot.pause(0.1)
      detail_screen = app.screen
      assert isinstance(detail_screen, SessionDetailScreen)
      table = detail_screen.query_one(SessionMessagesTable)
      assert table.row_count == 3, "All messages should be visible after toggle"

    assert config_path.exists(), "Filter toggle should persist configuration"
    config_data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    assert config_data["message_filter"] == "all"
    assert config_data.get("message_formatting", "off") == "off"

    app2 = WeaveApp()
    async with app2.run_test() as pilot2:
      await pilot2.pause(0.1)
      await app2.action_reload_sessions(select_first=True)
      await pilot2.press("enter")
      await pilot2.pause(0.1)
      detail_screen = app2.screen
      assert isinstance(detail_screen, SessionDetailScreen)
      table = detail_screen.query_one(SessionMessagesTable)
      assert table.row_count == 3, "Persisted filter should apply on startup"

  asyncio.run(scenario())

def test_message_formatting_toggle(monkeypatch, tmp_path):
  sessions_root = tmp_path / "sessions"
  session_file = _create_sample_session(sessions_root)
  monkeypatch.setattr(
    weave_sessions,
    "DEFAULT_SESSIONS_ROOT",
    sessions_root,
    raising=False,
  )
  config_path = tmp_path / "config.yaml"
  monkeypatch.setattr(weave_config, "CONFIG_FILE", config_path, raising=False)
  monkeypatch.setattr(
    overview_module,
    "discover_sessions",
    lambda root=None: weave_sessions.discover_sessions(root=sessions_root),
    raising=False,
  )

  async def scenario() -> None:
    app = WeaveApp()
    async with app.run_test() as pilot:
      await pilot.pause(0.1)
      await app.action_reload_sessions(select_path=session_file)
      await pilot.press("enter")
      await pilot.pause(0.1)
      detail_screen = app.screen
      assert isinstance(detail_screen, SessionDetailScreen)
      table = detail_screen.query_one(SessionMessagesTable)
      assert table.row_count == 2
      detail = detail_screen.query_one("#message-content", Static)
      detail_renderable = detail.render()
      initial = getattr(detail_renderable, "plain", str(detail_renderable))
      assert initial.strip().startswith("{"), "Default should show raw JSON"

      await app.action_toggle_message_formatting()
      await pilot.pause(0.1)
      detail_screen = app.screen
      assert isinstance(detail_screen, SessionDetailScreen)
      detail = detail_screen.query_one("#message-content", Static)
      detail_renderable = detail.render()
      formatted = getattr(detail_renderable, "plain", str(detail_renderable))
      assert (
        formatted.strip()
        == "YOu can remove keyboard shortcuts from the basic knowledge."
      )

    config_data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    assert config_data["message_formatting"] == "on"

    app2 = WeaveApp()
    async with app2.run_test() as pilot2:
      await pilot2.pause(0.1)
      await app2.action_reload_sessions(select_path=session_file)
      await pilot2.press("enter")
      await pilot2.pause(0.1)
      detail_screen = app2.screen
      assert isinstance(detail_screen, SessionDetailScreen)
      detail = detail_screen.query_one("#message-content", Static)
      detail_renderable = detail.render()
      formatted = getattr(detail_renderable, "plain", str(detail_renderable))
      assert (
        formatted.strip()
        == "YOu can remove keyboard shortcuts from the basic knowledge."
      ), "Formatting preference should persist across runs"

  asyncio.run(scenario())


def test_session_tree_screen_navigation(monkeypatch, tmp_path):
  sessions_root = tmp_path / "sessions"
  paths = _create_branching_sessions(sessions_root)
  metas = [read_session_meta(path) for path in reversed(paths)]

  monkeypatch.setattr(
    weave_sessions,
    "DEFAULT_SESSIONS_ROOT",
    sessions_root,
    raising=False,
  )
  monkeypatch.setattr(
    session_tree_screen,
    "discover_sessions",
    lambda root=None: metas,
    raising=False,
  )

  async def scenario() -> None:
    app = WeaveApp()
    async with app.run_test() as pilot:
      await pilot.pause(0.1)
      await app.action_show_session_tree()
      await pilot.pause(0.1)
      assert isinstance(app.screen, SessionTreeScreen)
      tree_screen = app.screen
      tree = tree_screen.query_one(Tree)
      root_node = tree.root.children[0]
      assert str(root_node.label) == "Root • /f/b/root"
      assert tree.cursor_node is not None
      assert tree.cursor_node.data.meta.id == "root-session"
      selected_meta = tree_screen.get_selected_session()
      assert selected_meta is not None and selected_meta.id == "root-session"

      await pilot.press("l")
      await pilot.pause(0.05)
      assert tree.cursor_node is not None
      assert str(tree.cursor_node.label) == "Branch"
      assert tree.cursor_node.data.meta.id == "branch-session"
      selected_meta = tree_screen.get_selected_session()
      assert selected_meta is not None and selected_meta.id == "branch-session"
      assert not tree.cursor_node.allow_expand

      await pilot.press("h")
      await pilot.pause(0.05)
      assert tree.cursor_node is not None
      assert tree.cursor_node.data.meta.id == "root-session"

      await pilot.press("escape")
      await pilot.pause(0.05)
      assert isinstance(app.screen, SessionOverviewScreen)

  asyncio.run(scenario())


def test_action_delete_session_uses_command_context(monkeypatch):
  async def scenario() -> None:
    app = WeaveApp()
    called: dict[str, Session] = {}

    async def fake_delete(self, session):
      called["session"] = session

    monkeypatch.setattr(WeaveApp, "_delete_session", fake_delete, raising=False)

    async with app.run_test() as pilot:
      await pilot.pause(0.2)
      await app.action_reload_sessions(select_first=True)
      screen = app._overview_screen
      if not screen or not screen.sessions:
        pytest.skip("No sessions available for deletion test.")
      await app.action_delete_session()
      await pilot.pause(0.05)
      assert isinstance(app.screen, ConfirmDeleteModal)
      assert "session" not in called
      await pilot.press("y")
      await pilot.pause(0.05)
      assert "session" in called
      assert isinstance(app.screen, SessionOverviewScreen)

  asyncio.run(scenario())


def test_delete_session_cancel(monkeypatch):
  async def scenario() -> None:
    app = WeaveApp()
    cancelled: dict[str, bool] = {}

    async def fake_delete(self, session):
      cancelled["called"] = True

    monkeypatch.setattr(WeaveApp, "_delete_session", fake_delete, raising=False)

    async with app.run_test() as pilot:
      await pilot.pause(0.2)
      await app.action_reload_sessions(select_first=True)
      screen = app._overview_screen
      if not screen or not screen.sessions:
        pytest.skip("No sessions available for deletion test.")
      await app.action_delete_session()
      await pilot.pause(0.05)
      assert isinstance(app.screen, ConfirmDeleteModal)
      await pilot.press("n")
      await pilot.pause(0.05)
      assert "called" not in cancelled
      assert isinstance(app.screen, SessionOverviewScreen)

  asyncio.run(scenario())
def _instruction_message(timestamp: str, text: str) -> dict:
  return {
    "type": "response_item",
    "timestamp": timestamp,
    "payload": {
      "type": "message",
      "role": "user",
      "content": [
        {
          "type": "input_text",
          "text": text,
        }
      ],
    },
  }
