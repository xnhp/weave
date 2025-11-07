"""Session discovery and manipulation utilities for the Weave TUI."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from functools import lru_cache
from typing import Iterable, Iterator, List, Optional
import tempfile
import uuid

DEFAULT_SESSIONS_ROOT = Path.home() / ".codex" / "sessions"
INSTRUCTION_PREFIXES = ("<user_instructions>", "<environment_context>")


@dataclass(slots=True)
class SessionMeta:
  """Basic metadata about a Codex session."""

  id: str
  path: Path
  name: Optional[str]
  started_at: datetime
  updated_at: datetime
  originator: Optional[str]
  cwd: Optional[Path]
  instructions: Optional[str]
  message_count: int
  file_size: int


@dataclass(slots=True)
class SessionItem:
  """Single entry inside a Codex session."""

  index: int
  timestamp: Optional[datetime]
  type: str
  role: Optional[str]
  summary: str
  raw_payload: dict
  raw_line: str


@dataclass(slots=True)
class Session:
  """Full session including all items."""

  meta: SessionMeta
  items: List[SessionItem]


def _parse_timestamp(value: Optional[str]) -> Optional[datetime]:
  if not value:
    return None
  try:
    if value.endswith("Z"):
      value = value[:-1] + "+00:00"
    return datetime.fromisoformat(value)
  except ValueError:
    return None


def discover_sessions(root: Optional[Path] = None) -> List[SessionMeta]:
  """Return metadata for all session files below ``root`` sorted by recency."""
  if root is None:
    root = DEFAULT_SESSIONS_ROOT
  
  if not root.exists():
    return []

  candidates: List[SessionMeta] = []
  for path in root.rglob("*.jsonl"):
    try:
      meta = read_session_meta(path)
    except (OSError, ValueError, json.JSONDecodeError):
      continue
    candidates.append(meta)

  candidates.sort(key=lambda meta: meta.updated_at, reverse=True)
  return candidates


def read_session_meta(path: Path) -> SessionMeta:
  """Read metadata for a single session file."""
  with path.open("r", encoding="utf-8") as handle:
    first_line = handle.readline()
    if not first_line:
      raise ValueError(f"session file {path} is empty")
    first_entry = json.loads(first_line)
    
    # Handle both Codex (payload) and Copilot (data) formats
    payload = {}
    if isinstance(first_entry, dict):
      payload = first_entry.get("payload", {})
      if not payload:
        payload = first_entry.get("data", {})
    
    # For Copilot format, extract session ID from data
    session_id = None
    if isinstance(payload, dict):
      session_id = payload.get("id") or payload.get("sessionId")
    
    # Fallback to path-based ID extraction
    if not session_id:
      session_id = str(path.stem.split("-")[-1] if "-" in path.stem else path.stem)
    
    session_id = str(session_id)
    
    # Extract timestamps
    started_at = _parse_timestamp(payload.get("timestamp") if isinstance(payload, dict) else None) or \
                 _parse_timestamp(payload.get("startTime") if isinstance(payload, dict) else None) or \
                 _parse_timestamp(first_entry.get("timestamp")) or \
                 datetime.fromtimestamp(path.stat().st_ctime, tz=timezone.utc)
    
    # Extract session name
    raw_name = payload.get("name") if isinstance(payload, dict) else None
    session_name = str(raw_name).strip() if isinstance(raw_name, str) else None
    if session_name == "":
      session_name = None

    # Count remaining lines cheaply.
    message_count = 0
    for _ in handle:
      message_count += 1

  stat = path.stat()
  updated_at = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)
  cwd_raw = payload.get("cwd")
  cwd_value = cwd_raw if isinstance(cwd_raw, str) else None

  return SessionMeta(
    id=session_id,
    path=path,
    name=session_name,
    started_at=started_at,
    updated_at=updated_at,
    originator=payload.get("originator"),
    cwd=Path(cwd_value) if cwd_value else None,
    instructions=payload.get("instructions"),
    message_count=message_count,
    file_size=stat.st_size,
  )


def load_session(path: Path) -> Session:
  """Load an entire session file."""
  meta = read_session_meta(path)
  items: List[SessionItem] = []
  with path.open("r", encoding="utf-8") as handle:
    for index, line in enumerate(handle):
      if not line.strip():
        continue
      entry = json.loads(line)
      if entry.get("type") == "session_meta":
        continue
      
      # Handle both Codex (payload) and Copilot (data) formats
      payload = entry.get("payload", {})
      if not payload:
        payload = entry.get("data", {})
      
      # Determine role from different formats
      role = None
      if isinstance(payload, dict):
        role = payload.get("role")  # Codex format
      
      # For Copilot format, derive role from message type
      if not role:
        entry_type = entry.get("type", "")
        if entry_type.startswith("user"):
          role = "user"
        elif entry_type.startswith("assistant"):
          role = "assistant"
        elif entry_type.startswith("system"):
          role = "system"
      
      timestamp = _parse_timestamp(entry.get("timestamp"))
      summary = _summarize_payload(payload)
      items.append(
        SessionItem(
          index=index,
          timestamp=timestamp,
          type=str(entry.get("type")),
          role=role,
          summary=summary,
          raw_payload=payload,
          raw_line=line.rstrip("\n"),
        )
      )

  return Session(meta=meta, items=items)


def _summarize_payload(payload: dict) -> str:
  """Return a short textual summary for display purposes."""
  if not isinstance(payload, dict):
    return ""

  text_parts: List[str] = []
  content = payload.get("content")
  
  # Handle Copilot format (content is directly a string)
  if isinstance(content, str):
    text_parts.append(content)
  # Handle Codex format (content is a list of objects)
  elif isinstance(content, list):
    for item in content:
      if isinstance(item, dict) and item.get("type") == "input_text":
        text = item.get("text")
        if text:
          text_parts.append(str(text))
      elif isinstance(item, dict) and item.get("type") == "output_text":
        text = item.get("text")
        if text:
          text_parts.append(str(text))

  if text_parts:
    preview = " ".join(text_parts).splitlines()
    if preview:  # Check if preview is not empty
      return preview[0][:120]

  name = payload.get("name")
  if name:
    return str(name)

  return ""


def _iter_payload_text(payload: dict) -> Iterator[str]:
  content = payload.get("content")
  # Handle Copilot format (content is directly a string)
  if isinstance(content, str):
    yield content
  # Handle Codex format (content is a list of objects)  
  elif isinstance(content, list):
    for item in content:
      if isinstance(item, dict):
        text = item.get("text")
        if isinstance(text, str):
          yield text


def is_instruction_payload(payload: dict) -> bool:
  for text in _iter_payload_text(payload):
    if text.lstrip().startswith(INSTRUCTION_PREFIXES):
      return True
  return False


def drop_instruction_prefix(items: Iterable[SessionItem]) -> List[SessionItem]:
  trimmed = list(items)
  while trimmed and is_instruction_payload(trimmed[0].raw_payload):
    trimmed.pop(0)
  return trimmed


@lru_cache(maxsize=1024)
def first_user_message_text(path: Path, mtime: float) -> Optional[str]:
  try:
    with path.open("r", encoding="utf-8") as handle:
      for line in handle:
        if not line.strip():
          continue
        try:
          entry = json.loads(line)
        except json.JSONDecodeError:
          continue
        if entry.get("type") == "session_meta":
          continue
        
        # Handle both Codex (payload) and Copilot (data) formats
        payload = entry.get("payload", {})
        if not payload:
          payload = entry.get("data", {})
        
        if not isinstance(payload, dict):
          continue
        
        # Determine if this is a user message
        is_user_message = False
        role = payload.get("role")
        if role == "user":
          is_user_message = True
        elif not role:
          # For Copilot format, check message type
          entry_type = entry.get("type", "")
          if entry_type.startswith("user"):
            is_user_message = True
        
        if not is_user_message:
          continue
          
        if is_instruction_payload(payload):
          continue
        texts = [part.strip() for part in _iter_payload_text(payload) if isinstance(part, str) and part.strip()]
        if not texts:
          continue
        first_line = texts[0].splitlines()[0].strip()
        if first_line:
          return first_line[:120]
  except OSError:
    return None
  return None


def derive_display_name(meta: SessionMeta) -> str:
  if meta.name:
    clean = meta.name.strip()
    if clean:
      return clean
  try:
    mtime = meta.path.stat().st_mtime
  except OSError:
    mtime = meta.updated_at.timestamp()
  preview = first_user_message_text(meta.path, mtime)
  if preview:
    return preview
  return meta.id or meta.path.name


def delete_session(path: Path) -> None:
  """Remove a session file from disk."""
  path.unlink()


def branch_session(
  meta: SessionMeta,
  *,
  root: Optional[Path] = None,
  max_line_index: Optional[int] = None,
) -> SessionMeta:
  """Duplicate a session file assigning a new identifier.

  Args:
    meta: Source session metadata.
    root: Root directory for sessions. If None, uses the same directory as the source.
    max_line_index: Optional file line index (inclusive) to copy up to.
      ``None`` copies the entire file.
  """
  if root is None:
    root = meta.path.parent.parent.parent  # Go up from daily/monthly/yearly structure
    
  new_id = str(uuid.uuid4())
  now = datetime.now(tz=timezone.utc)
  timestamp_str = now.strftime("%Y-%m-%dT%H-%M-%S")
  rel_path = Path(str(now.year), f"{now.month:02d}", f"{now.day:02d}")
  new_name = f"rollout-{timestamp_str}-{new_id}.jsonl"
  target_path = root / rel_path / new_name
  target_path.parent.mkdir(parents=True, exist_ok=True)

  with meta.path.open("r", encoding="utf-8") as source, target_path.open(
    "w", encoding="utf-8"
  ) as target:
    for line_number, line in enumerate(source):
      if max_line_index is not None and line_number > max_line_index:
        break
      if line_number == 0:
        entry = json.loads(line)
        
        # Handle Codex format (payload field)
        payload = entry.get("payload", {}) if isinstance(entry, dict) else {}
        if isinstance(entry, dict):
          entry["timestamp"] = now.isoformat()
        if isinstance(payload, dict):
          payload["timestamp"] = now.isoformat()
          payload["id"] = new_id
        entry["payload"] = payload
        
        # Handle Copilot format (data field)
        data = entry.get("data", {}) if isinstance(entry, dict) else {}
        if isinstance(data, dict) and "sessionId" in data:
          data["sessionId"] = new_id
          entry["data"] = data
        
        target.write(json.dumps(entry, ensure_ascii=False) + "\n")
      else:
        target.write(line)

  return read_session_meta(target_path)


def append_items(path: Path, items: Iterable[SessionItem]) -> None:
  """Append JSONL entries to a session file."""
  with path.open("a", encoding="utf-8") as handle:
    for item in items:
      handle.write(item.raw_line + "\n")

  path.touch()


def set_session_name(path: Path, name: str) -> Optional[str]:
  """Persist a trimmed session name into the session meta payload.

  Returns the stored name or ``None`` when cleared.
  """
  with path.open("r", encoding="utf-8") as handle:
    lines = handle.readlines()
  if not lines:
    raise ValueError(f"session file {path} is empty")

  try:
    entry = json.loads(lines[0])
  except json.JSONDecodeError as error:
    raise ValueError(f"session file {path} has invalid JSON") from error

  payload = entry.get("payload")
  if not isinstance(payload, dict):
    payload = {}

  trimmed = name.strip()
  stored = trimmed if trimmed else None
  if stored is None:
    payload.pop("name", None)
  else:
    payload["name"] = stored

  entry["payload"] = payload
  lines[0] = json.dumps(entry, ensure_ascii=False) + "\n"

  with tempfile.NamedTemporaryFile(
    "w", encoding="utf-8", delete=False, dir=str(path.parent)
  ) as handle:
    handle.writelines(lines)
    temp_name = handle.name
  os.replace(temp_name, path)
  return stored


def delete_message_by_index(path: Path, message_index: int) -> bool:
  """Delete a single message from a session file by its index.
  
  Args:
    path: Path to the session file
    message_index: Zero-based index of the message to delete
    
  Returns:
    True if the message was deleted, False if index was invalid
  """
  with path.open("r", encoding="utf-8") as handle:
    lines = handle.readlines()
  
  if not lines or message_index < 0 or message_index >= len(lines):
    return False
  
  # Remove the line at the specified index
  lines.pop(message_index)
  
  # Write back atomically
  with tempfile.NamedTemporaryFile(
    "w", encoding="utf-8", delete=False, dir=str(path.parent)
  ) as temp_handle:
    temp_handle.writelines(lines)
    temp_name = temp_handle.name
  
  os.replace(temp_name, path)
  path.touch()
  return True


def delete_messages_by_indices(path: Path, indices: List[int]) -> int:
  """Delete multiple messages from a session file by their indices.
  
  Args:
    path: Path to the session file
    indices: List of zero-based indices to delete (will be sorted internally)
    
  Returns:
    Number of messages actually deleted
  """
  with path.open("r", encoding="utf-8") as handle:
    lines = handle.readlines()
  
  if not lines:
    return 0
  
  # Sort indices in descending order to avoid index shifting issues
  valid_indices = sorted([i for i in indices if 0 <= i < len(lines)], reverse=True)
  
  if not valid_indices:
    return 0
  
  # Remove lines in reverse order
  for index in valid_indices:
    lines.pop(index)
  
  # Write back atomically
  with tempfile.NamedTemporaryFile(
    "w", encoding="utf-8", delete=False, dir=str(path.parent)
  ) as temp_handle:
    temp_handle.writelines(lines)
    temp_name = temp_handle.name
  
  os.replace(temp_name, path)
  path.touch()
  return len(valid_indices)


def delete_messages_from_index(path: Path, from_index: int) -> int:
  """Delete all messages from a specified index to the end of the session.
  
  Args:
    path: Path to the session file
    from_index: Zero-based index to start deletion from (inclusive)
    
  Returns:
    Number of messages deleted
  """
  with path.open("r", encoding="utf-8") as handle:
    lines = handle.readlines()
  
  if not lines or from_index < 0 or from_index >= len(lines):
    return 0
  
  original_count = len(lines)
  # Keep only lines before the from_index
  lines = lines[:from_index]
  deleted_count = original_count - len(lines)
  
  if deleted_count == 0:
    return 0
  
  # Write back atomically
  with tempfile.NamedTemporaryFile(
    "w", encoding="utf-8", delete=False, dir=str(path.parent)
  ) as temp_handle:
    temp_handle.writelines(lines)
    temp_name = temp_handle.name
  
  os.replace(temp_name, path)
  path.touch()
  return deleted_count


def iter_session_lines(path: Path) -> Iterator[str]:
  """Yield raw lines from a session file."""
  with path.open("r", encoding="utf-8") as handle:
    for line in handle:
      yield line.rstrip("\n")
