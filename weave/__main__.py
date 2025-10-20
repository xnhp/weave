
"""Entry point for running the Weave TUI application."""

from __future__ import annotations

import sys
from pathlib import Path

if __package__ is None or __package__ == "":
  # Support running as a script, e.g. `python weave/__main__.py`
  sys.path.append(str(Path(__file__).resolve().parent.parent))
  from weave.app import WeaveApp  # type: ignore
else:  # pragma: no cover - exercised via module execution
  from .app import WeaveApp


def run() -> None:
  """Run the Textual application."""
  WeaveApp().run()


if __name__ == "__main__":
  run()
