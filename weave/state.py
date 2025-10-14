"""Persistent application state for Weave."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, Set


WEAVE_HOME = Path.home() / ".weave"
WEAVE_HOME.mkdir(parents=True, exist_ok=True)

PINNED_FILE = WEAVE_HOME / "pinned.json"


@dataclass
class WeaveState:
  """Holds mutable state, such as pinned sessions."""

  pinned: Set[str] = field(default_factory=set)
  legacy_descriptions: Dict[str, str] = field(
    default_factory=dict, repr=False
  )

  @classmethod
  def load(cls) -> "WeaveState":
    if not PINNED_FILE.exists():
      return cls()
    try:
      data = json.loads(PINNED_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
      return cls()
    pinned = {str(item) for item in data.get("pinned", [])}
    descriptions = {
      str(path): str(value)
      for path, value in data.get("descriptions", {}).items()
      if isinstance(path, str)
    }
    return cls(pinned=pinned, legacy_descriptions=descriptions)

  def save(self) -> None:
    payload = {
      "pinned": sorted(self.pinned),
    }
    PINNED_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")

  def is_pinned(self, session_path: Path) -> bool:
    return str(session_path) in self.pinned

  def pin(self, session_path: Path) -> None:
    self.pinned.add(str(session_path))
    self.save()

  def unpin(self, session_path: Path) -> None:
    if str(session_path) in self.pinned:
      self.pinned.remove(str(session_path))
      self.save()

  def sync(self, available_paths: Iterable[Path]) -> None:
    known = {str(path) for path in available_paths}
    changed = False
    if self.pinned.difference(known):
      self.pinned.intersection_update(known)
      changed = True
    if changed:
      self.save()
    if self.legacy_descriptions:
      stale = set(self.legacy_descriptions.keys()) - known
      if stale:
        for path in stale:
          self.legacy_descriptions.pop(path, None)

  def consume_legacy_descriptions(self) -> Dict[str, str]:
    """Return and clear descriptions persisted before name integration."""
    consumed = dict(self.legacy_descriptions)
    self.legacy_descriptions.clear()
    if consumed:
      self.save()
    return consumed


__all__ = ["WeaveState", "WEAVE_HOME", "PINNED_FILE"]
