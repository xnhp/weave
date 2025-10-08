"""Persistent application state for Weave."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, Optional, Set


WEAVE_HOME = Path.home() / ".weave"
WEAVE_HOME.mkdir(parents=True, exist_ok=True)

PINNED_FILE = WEAVE_HOME / "pinned.json"


@dataclass
class WeaveState:
  """Holds mutable state, such as pinned sessions."""

  pinned: Set[str] = field(default_factory=set)
  descriptions: Dict[str, str] = field(default_factory=dict)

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
    return cls(pinned=pinned, descriptions=descriptions)

  def save(self) -> None:
    payload = {
      "pinned": sorted(self.pinned),
      "descriptions": {key: value for key, value in self.descriptions.items()},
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
    stale_desc = set(self.descriptions.keys()) - known
    if stale_desc:
      for path in stale_desc:
        self.descriptions.pop(path, None)
      changed = True
    if changed:
      self.save()

  def get_description(self, session_path: Path) -> str:
    return self.descriptions.get(str(session_path), "")

  def set_description(self, session_path: Path, value: str) -> None:
    key = str(session_path)
    if not value.strip():
      if key in self.descriptions:
        self.descriptions.pop(key)
        self.save()
      return
    self.descriptions[key] = value
    self.save()


__all__ = ["WeaveState", "WEAVE_HOME", "PINNED_FILE"]
