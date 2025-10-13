"""Formatting helpers for the Weave UI."""

from __future__ import annotations

from datetime import datetime


def format_timestamp(value: datetime | None) -> str:
  """Return a human readable timestamp or empty string when not available."""
  if not value:
    return ""
  return value.astimezone().strftime("%Y-%m-%d %H:%M")


__all__ = ["format_timestamp"]
