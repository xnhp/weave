"""Utilities for building hierarchical session trees."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple
import hashlib

from .sessions import SessionMeta, iter_session_lines


_HASH_BASE = 1469598103934665603
_HASH_MOD = (1 << 64) - 1


def _hash_line(line: str) -> int:
  digest = hashlib.blake2s(line.encode("utf-8"), digest_size=8).digest()
  return int.from_bytes(digest, "big")


def _compute_prefix_hashes(path: Path) -> List[int]:
  """Return rolling hashes for each prefix of the session payload."""
  prefixes: List[int] = []
  rolling = 0
  for index, raw_line in enumerate(iter_session_lines(path)):
    if index == 0:
      # Skip session_meta line since branch copies rewrite the payload.
      continue
    line_hash = _hash_line(raw_line)
    rolling = ((rolling * _HASH_BASE) ^ line_hash) & _HASH_MOD
    prefixes.append(rolling)
  return prefixes


@dataclass(slots=True)
class SessionTreeNode:
  """Represents a node in the inferred session hierarchy."""

  meta: SessionMeta
  parent: Optional["SessionTreeNode"] = None
  children: List["SessionTreeNode"] = field(default_factory=list)
  branch_depth: int = 0
  inherited_items: Optional[int] = None


def build_session_forest(
  sessions: Sequence[SessionMeta],
) -> List[SessionTreeNode]:
  """Infer parent-child relationships between sessions.

  Args:
    sessions: Iterable of session metadata entries.

  Returns:
    A list of root nodes representing the inferred branching forest.
  """
  if not sessions:
    return []

  parent_lookup: Dict[Path, Path] = {}
  inherited_counts: Dict[Path, int] = {}
  prefix_registry: Dict[Tuple[int, int], Path] = {}

  processing_order = sorted(
    sessions,
    key=lambda meta: (meta.started_at, meta.updated_at, str(meta.path)),
  )

  for meta in processing_order:
    prefixes = _compute_prefix_hashes(meta.path)
    parent_path: Optional[Path] = None
    inherited: Optional[int] = None
    for length in range(len(prefixes), 0, -1):
      key = (length, prefixes[length - 1])
      ref = prefix_registry.get(key)
      if ref is not None and ref != meta.path:
        parent_path = ref
        inherited = length
        break
    if parent_path is not None and inherited is not None:
      parent_lookup[meta.path] = parent_path
      inherited_counts[meta.path] = inherited
    for length, prefix_hash in enumerate(prefixes, start=1):
      prefix_registry.setdefault((length, prefix_hash), meta.path)

  nodes: Dict[Path, SessionTreeNode] = {}
  for meta in processing_order:
    node = nodes.get(meta.path)
    if node is None:
      node = SessionTreeNode(meta=meta)
      nodes[meta.path] = node
    inherited = inherited_counts.get(meta.path)
    if inherited is not None:
      node.inherited_items = inherited
    parent_path = parent_lookup.get(meta.path)
    if parent_path is not None:
      parent_node = nodes[parent_path]
      node.parent = parent_node
      parent_node.children.append(node)

  roots = [node for node in nodes.values() if node.parent is None]

  def _assign_depth(node: SessionTreeNode, depth: int) -> None:
    node.branch_depth = depth
    node.children.sort(
      key=lambda child: (child.meta.updated_at, str(child.meta.path)),
      reverse=True,
    )
    for child in node.children:
      _assign_depth(child, depth + 1)

  roots.sort(
    key=lambda node: (node.meta.updated_at, str(node.meta.path)),
    reverse=True,
  )
  for root in roots:
    _assign_depth(root, 0)

  return roots


__all__ = ["SessionTreeNode", "build_session_forest"]
