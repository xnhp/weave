"""Unit tests for session hierarchy inference."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path

from weave.session_tree import SessionTreeNode, build_session_forest
from weave.sessions import read_session_meta


def _write_session(
  directory: Path,
  filename: str,
  session_id: str,
  timestamp: datetime,
  messages: list[dict],
) -> Path:
  path = directory / filename
  path.parent.mkdir(parents=True, exist_ok=True)
  payload = {
    "id": session_id,
    "timestamp": timestamp.isoformat(),
  }
  meta_entry = {
    "type": "session_meta",
    "timestamp": timestamp.isoformat(),
    "payload": payload,
  }
  lines = [json.dumps(meta_entry)]
  lines.extend(json.dumps(message) for message in messages)
  path.write_text("\n".join(lines) + "\n", encoding="utf-8")
  os.utime(path, (timestamp.timestamp(), timestamp.timestamp()))
  return path


def _collect_nodes(roots: list[SessionTreeNode]) -> dict[str, SessionTreeNode]:
  mapping: dict[str, SessionTreeNode] = {}

  def _walk(node: SessionTreeNode) -> None:
    mapping[node.meta.id] = node
    for child in node.children:
      _walk(child)

  for root in roots:
    _walk(root)
  return mapping


def test_build_session_forest_infers_branching(tmp_path):
  base_time = datetime(2025, 1, 1, tzinfo=timezone.utc)
  root_path = _write_session(
    tmp_path,
    "root.jsonl",
    "root-session",
    base_time,
    [
      {"type": "message", "payload": {"content": "root-line-1"}},
      {"type": "message", "payload": {"content": "root-line-2"}},
      {"type": "message", "payload": {"content": "root-line-3"}},
    ],
  )
  branch_time = base_time + timedelta(minutes=5)
  branch_path = _write_session(
    tmp_path,
    "branch.jsonl",
    "branch-session",
    branch_time,
    [
      {"type": "message", "payload": {"content": "root-line-1"}},
      {"type": "message", "payload": {"content": "root-line-2"}},
      {"type": "message", "payload": {"content": "branch-line-3"}},
    ],
  )
  sibling_time = base_time + timedelta(minutes=10)
  sibling_path = _write_session(
    tmp_path,
    "sibling.jsonl",
    "sibling-session",
    sibling_time,
    [
      {"type": "message", "payload": {"content": "root-line-1"}},
      {"type": "message", "payload": {"content": "root-line-2"}},
      {"type": "message", "payload": {"content": "root-line-3"}},
      {"type": "message", "payload": {"content": "sibling-line-4"}},
    ],
  )
  independent_time = base_time + timedelta(minutes=15)
  independent_path = _write_session(
    tmp_path,
    "independent.jsonl",
    "independent-session",
    independent_time,
    [
      {"type": "message", "payload": {"content": "independent-line-1"}},
    ],
  )

  metas = [
    read_session_meta(branch_path),
    read_session_meta(root_path),
    read_session_meta(independent_path),
    read_session_meta(sibling_path),
  ]

  forest = build_session_forest(metas)
  nodes = _collect_nodes(forest)

  assert {"root-session", "independent-session"} == {
    node.meta.id for node in forest
  }
  assert nodes["branch-session"].parent == nodes["root-session"]
  assert nodes["sibling-session"].parent == nodes["root-session"]
  assert nodes["independent-session"].parent is None
  assert nodes["branch-session"].inherited_items == 2
  assert nodes["sibling-session"].inherited_items == 3
  assert nodes["root-session"].branch_depth == 0
  assert all(child.branch_depth == 1 for child in nodes["root-session"].children)


def test_build_session_forest_empty_input():
  assert build_session_forest([]) == []
