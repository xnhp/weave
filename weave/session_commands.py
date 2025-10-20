"""Session-specific command implementations for the Weave app."""

from __future__ import annotations

import asyncio
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from .sessions import Session, load_session

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
MAX_MESSAGES = 100


@dataclass
class SessionCommand:
  """Base class for commands operating on a session."""

  name: str
  description: str

  async def run(self, app: "WeaveApp", session: Session) -> None:  # pragma: no cover - abstract
    raise NotImplementedError


class FindTitleCommand(SessionCommand):
  """Command that invokes Codex to suggest a session title."""

  prompt_file: Path = PROMPTS_DIR / "find-title.md"

  def __init__(self) -> None:
    super().__init__(
      name="Find title",
      description="Generate a concise title for the current session via Codex.",
    )

  async def run(self, app: "WeaveApp", session: Session) -> None:
    try:
      base_prompt = self.prompt_file.read_text(encoding="utf-8").strip()
    except OSError as exc:
      app.notify(f"Failed to read prompt: {exc}", severity="error")
      return

    conversation = _format_session(session)
    full_prompt = f"{base_prompt}\n\nConversation:\n{conversation}"

    try:
      response = await asyncio.to_thread(self._run_codex, full_prompt)
    except FileNotFoundError:
      app.notify("`codex` command not found.", severity="error")
      return
    except CodexInvocationError as exc:
      app.notify(str(exc), severity="error")
      return

    title = response.strip()
    if not title:
      app.notify("Codex did not return a title.", severity="warning")
      return

    stored = app._save_session_name(session.meta.path, title)  # type: ignore[attr-defined]
    if stored is None:
      return
    app.notify(f'Session renamed to "{stored}".', severity="information")

  def _run_codex(self, prompt: str) -> str:
    command = [
      "codex",
      "exec",
      "--model",
      "gpt-4o-mini",
      "--skip-git-repo-check",
      prompt,
    ]
    result = subprocess.run(
      command,
      capture_output=True,
      text=True,
      check=False,
    )
    if result.returncode != 0:
      raise CodexInvocationError(
        f"codex exec exited with {result.returncode}: {result.stderr.strip()}"
      )
    return result.stdout.strip()


class CodexInvocationError(RuntimeError):
  """Error raised when invoking Codex fails."""


SESSION_COMMANDS: Dict[str, SessionCommand] = {
  command.name.lower(): command for command in [FindTitleCommand()]
}


def get_command(name: str) -> Optional[SessionCommand]:
  return SESSION_COMMANDS.get(name.lower())


def available_commands() -> List[SessionCommand]:
  return list(SESSION_COMMANDS.values())


def ensure_session_loaded(app: "WeaveApp", session_meta) -> Optional[Session]:
  """Return a session object from metadata, using the app cache when possible."""
  cached = app._session_cache.get(session_meta.path)  # type: ignore[attr-defined]
  if cached is not None:
    return cached
  try:
    session = load_session(session_meta.path)
  except (OSError, json.JSONDecodeError) as exc:
    app.notify(f"Failed to load session: {exc}", severity="error")
    return None
  app._session_cache[session_meta.path] = session  # type: ignore[attr-defined]
  return session


def _format_session(session: Session) -> str:
  lines: List[str] = [
    f"Session ID: {session.meta.id}",
    f"Started: {session.meta.started_at}",
    f"Updated: {session.meta.updated_at}",
    "Messages:",
  ]
  for item in [i for i in session.items if i.role is not None][MAX_MESSAGES:]:
    payload = json.dumps(item.raw_payload, ensure_ascii=False)
    role = item.role or "unknown"
    lines.append(
      f"#{item.index} type={item.type} role={role} summary={item.summary!r}" \
    )
    lines.append(payload)
  return "\n".join(lines)
