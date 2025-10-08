"""Entry point for running the Weave TUI application."""

from __future__ import annotations

from .app import WeaveApp


def run() -> None:
  """Run the Textual application."""
  WeaveApp().run()


if __name__ == "__main__":
  run()
