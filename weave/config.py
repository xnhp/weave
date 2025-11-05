"""Configuration management for the Weave application."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

import yaml


WEAVE_PACKAGE_ROOT = Path(__file__).resolve().parent
CONFIG_FILE = WEAVE_PACKAGE_ROOT / "config.yaml"
VALID_FILTER_MODES = {"all", "default"}
DEFAULT_FILTER_MODE = "default"
VALID_CLI_TOOLS = {"auto", "codex", "copilot"}
DEFAULT_CLI_TOOL = "auto"


@dataclass
class AppConfig:
  """Simple configuration container."""

  message_filter: str = DEFAULT_FILTER_MODE
  message_formatting: str = "off"
  cli_tool: str = DEFAULT_CLI_TOOL

  def as_dict(self) -> Dict[str, Any]:
    return {
      "message_filter": self.message_filter,
      "message_formatting": self.message_formatting,
      "cli_tool": self.cli_tool,
    }

  def set_filter_mode(self, mode: str) -> None:
    if mode not in VALID_FILTER_MODES:
      raise ValueError(f"Unsupported filter mode: {mode}")
    self.message_filter = mode

  def toggle_filter_mode(self) -> str:
    new_mode = "all" if self.message_filter == "default" else "default"
    self.set_filter_mode(new_mode)
    return new_mode

  def set_formatting(self, state: str) -> None:
    if state not in {"on", "off"}:
      raise ValueError(f"Unsupported formatting state: {state}")
    self.message_formatting = state

  def toggle_formatting(self) -> str:
    new_state = "off" if self.message_formatting == "on" else "on"
    self.set_formatting(new_state)
    return new_state

  def set_cli_tool(self, tool: str) -> None:
    if tool not in VALID_CLI_TOOLS:
      raise ValueError(f"Unsupported CLI tool: {tool}")
    self.cli_tool = tool

  def formatting_enabled(self) -> bool:
    return self.message_formatting == "on"


def load_config() -> AppConfig:
  """Load configuration from disk or fall back to defaults."""
  if not CONFIG_FILE.exists():
    return AppConfig()
  try:
    raw = CONFIG_FILE.read_text(encoding="utf-8")
  except OSError:
    return AppConfig()
  try:
    data = yaml.safe_load(raw) or {}
  except yaml.YAMLError:
    return AppConfig()

  message_filter = data.get("message_filter")
  if message_filter not in VALID_FILTER_MODES:
    message_filter = DEFAULT_FILTER_MODE

  message_formatting = data.get("message_formatting")
  if message_formatting not in {"on", "off"}:
    message_formatting = "off"

  cli_tool = data.get("cli_tool")
  if cli_tool not in VALID_CLI_TOOLS:
    cli_tool = DEFAULT_CLI_TOOL

  return AppConfig(
    message_filter=message_filter,
    message_formatting=message_formatting,
    cli_tool=cli_tool,
  )


def save_config(config: AppConfig) -> None:
  """Persist configuration to disk."""
  try:
    CONFIG_FILE.write_text(
      yaml.safe_dump(config.as_dict(), sort_keys=True),
      encoding="utf-8",
    )
  except OSError:
    # Configuration persistence failures should not crash the app.
    return


__all__ = [
  "AppConfig",
  "CONFIG_FILE",
  "DEFAULT_FILTER_MODE",
  "DEFAULT_CLI_TOOL",
  "VALID_FILTER_MODES",
  "VALID_CLI_TOOLS",
  "load_config",
  "save_config",
]
