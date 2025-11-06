"""Session-specific command implementations for the Weave app."""

from __future__ import annotations

import asyncio
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, TYPE_CHECKING

from .sessions import Session, load_session, drop_instruction_prefix

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
MAX_MESSAGES = 100


@dataclass
class SessionCommand:
  """Base class for commands operating on a session."""

  name: str
  description: str

  def is_available(self, app: "WeaveApp") -> bool:  # pragma: no cover - simple default
    return True

  async def run(self, app: "WeaveApp", session: Session) -> None:  # pragma: no cover - abstract
    raise NotImplementedError


if TYPE_CHECKING:
  from .app import WeaveApp


class FindTitleCommand(SessionCommand):
  """Command that invokes the OpenAI API to suggest a session title."""

  prompt_file: Path = PROMPTS_DIR / "find-title.md"
  env_file: Path = Path(__file__).resolve().parent / ".env"
  model_name: str = "gpt-4o-mini"
  max_prompt_tokens: int = 120_000
  max_output_tokens: int = 128
  chars_per_token: int = 4

  def __init__(self) -> None:
    super().__init__(
      name="Find title",
      description="Generate a concise title for the current session via the OpenAI API.",
    )

  async def run(self, app: "WeaveApp", session: Session) -> None:
    try:
      base_prompt = self.prompt_file.read_text(encoding="utf-8").strip()
    except OSError as exc:
      app.notify(f"Failed to read prompt: {exc}", severity="error")
      return

    conversation = _format_session(session)
    full_prompt = f"{base_prompt}\n\nConversation:\n{conversation}"
    prompt, truncated = self._truncate_prompt(full_prompt)

    api_key = self._load_api_key()
    if not api_key:
      app.notify(
        "OpenAI API key not configured. Set OPENAI_API_KEY in weave/.env or env vars.",
        severity="error",
      )
      return

    try:
      response = await asyncio.to_thread(self._call_openai, api_key, prompt)
    except OpenAIInvocationError as exc:
      app.notify(str(exc), severity="error")
      return

    title = response.strip()
    if not title:
      app.notify("OpenAI did not return a title.", severity="warning")
      return

    stored = app._save_session_name(session.meta.path, title)  # type: ignore[attr-defined]
    if stored is None:
      return
    app.notify(f'Session renamed to "{stored}".', severity="information")
    if truncated:
      app.notify(
        "Conversation truncated to fit the model context window.",
        severity="information",
      )

  def _truncate_prompt(self, prompt: str) -> tuple[str, bool]:
    max_chars = self.max_prompt_tokens * self.chars_per_token
    if len(prompt) <= max_chars:
      return prompt, False
    return prompt[-max_chars:], True

  def _load_api_key(self) -> Optional[str]:
    env_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if env_key:
      return env_key
    if self.env_file.exists():
      try:
        for line in self.env_file.read_text(encoding="utf-8").splitlines():
          if not line or line.lstrip().startswith("#"):
            continue
          if "=" not in line:
            continue
          name, value = line.split("=", 1)
          if name.strip() == "OPENAI_API_KEY":
            key = value.strip()
            if key:
              return key
      except OSError:
        return None
    return None

  def _call_openai(self, api_key: str, prompt: str) -> str:
    try:
      from openai import OpenAI  # type: ignore
    except ImportError as exc:  # pragma: no cover - dependency missing
      raise OpenAIInvocationError(
        "OpenAI client library not installed. Run `pip install openai`."
      ) from exc

    client = OpenAI(api_key=api_key)
    system_prompt = (
      "You generate concise, descriptive titles (ten words or fewer) for coding sessions."
    )
    try:
      response = client.responses.create(
        model=self.model_name,
        input=[
          {"role": "system", "content": system_prompt},
          {"role": "user", "content": prompt},
        ],
        max_output_tokens=self.max_output_tokens,
      )
    except Exception as exc:  # pragma: no cover - network errors
      raise OpenAIInvocationError(f"OpenAI request failed: {exc}") from exc

    text = ""
    if hasattr(response, "output_text"):
      text = response.output_text
    else:
      for item in getattr(response, "output", []):
        for piece in getattr(item, "content", []):
          value = getattr(piece, "text", None)
          if value:
            text += value
    if not text:
      raise OpenAIInvocationError("OpenAI did not return any text output.")
    return text


class OpenAIInvocationError(RuntimeError):
  """Error raised when invoking the OpenAI API fails."""


class ResumeSessionCommand(SessionCommand):
  """Resume the current session via the configured CLI tool."""

  def __init__(self) -> None:
    super().__init__(
      name="Resume session",
      description="Resume the selected session in the configured CLI tool.",
    )

  async def run(self, app: "WeaveApp", session: Session) -> None:
    await app._resume_session(session)


class DeleteSessionCommand(SessionCommand):
  """Delete the currently selected session."""

  def __init__(self) -> None:
    super().__init__(
      name="Delete session",
      description="Delete the selected session from disk.",
    )

  async def run(self, app: "WeaveApp", session: Session) -> None:
    await app._delete_session(session)


class BranchSessionCommand(SessionCommand):
  """Branch the current session."""

  def __init__(self) -> None:
    super().__init__(
      name="Branch session",
      description="Create a full copy of the selected session.",
    )

  async def run(self, app: "WeaveApp", session: Session) -> None:
    await app._branch_session(session)


class BranchToSelectionCommand(SessionCommand):
  """Branch the session up to the selected message."""

  def __init__(self) -> None:
    super().__init__(
      name="Branch to selection",
      description="Create a copy of the session up to the selected message.",
    )

  def is_available(self, app: "WeaveApp") -> bool:  # pragma: no cover - simple condition
    return app._detail_screen is not None and app.screen is app._detail_screen

  async def run(self, app: "WeaveApp", session: Session) -> None:
    await app._branch_to_selection(session)


class EditDescriptionCommand(SessionCommand):
  """Edit the session description."""

  def __init__(self) -> None:
    super().__init__(
      name="Edit description",
      description="Edit the description of the selected session.",
    )

  async def run(self, app: "WeaveApp", session: Session) -> None:
    await app._edit_description(session)


class PinSessionCommand(SessionCommand):
  """Pin the current session."""

  def __init__(self) -> None:
    super().__init__(
      name="Pin session",
      description="Pin the selected session to the top of the list.",
    )

  def is_available(self, app: "WeaveApp") -> bool:  # pragma: no cover - simple condition
    meta = app._current_session_meta()
    return bool(meta and not app.state.is_pinned(meta.path))

  async def run(self, app: "WeaveApp", session: Session) -> None:
    await app._pin_session(session)


class UnpinSessionCommand(SessionCommand):
  """Unpin the current session."""

  def __init__(self) -> None:
    super().__init__(
      name="Unpin session",
      description="Remove the selected session from the pinned list.",
    )

  def is_available(self, app: "WeaveApp") -> bool:  # pragma: no cover - simple condition
    meta = app._current_session_meta()
    return bool(meta and app.state.is_pinned(meta.path))

  async def run(self, app: "WeaveApp", session: Session) -> None:
    await app._unpin_session(session)


class DeleteMessageCommand(SessionCommand):
  """Delete the currently selected message."""

  def __init__(self) -> None:
    super().__init__(
      name="Delete message",
      description="Delete the currently selected message from the session.",
    )

  async def run(self, app: "WeaveApp", session: Session) -> None:
    # Delegate to the detail screen's action
    if hasattr(app.screen, 'action_delete_message'):
      await app.screen.action_delete_message()
    else:
      app.notify("Message deletion not available in this view", severity="warning")


class DeleteFromHereCommand(SessionCommand):
  """Delete messages from the selected message to the end."""

  def __init__(self) -> None:
    super().__init__(
      name="Delete from here",
      description="Delete the selected message and all messages after it.",
    )

  async def run(self, app: "WeaveApp", session: Session) -> None:
    # Delegate to the detail screen's action
    if hasattr(app.screen, 'action_delete_from_here'):
      await app.screen.action_delete_from_here()
    else:
      app.notify("Message deletion not available in this view", severity="warning")


COMMAND_LIST: List[SessionCommand] = [
  FindTitleCommand(),
  ResumeSessionCommand(),
  DeleteSessionCommand(),
  BranchSessionCommand(),
  BranchToSelectionCommand(),
  EditDescriptionCommand(),
  PinSessionCommand(),
  UnpinSessionCommand(),
  DeleteMessageCommand(),
  DeleteFromHereCommand(),
]

SESSION_COMMANDS: Dict[str, SessionCommand] = {
  command.name.lower(): command for command in COMMAND_LIST
}


def get_command(name: str) -> Optional[SessionCommand]:
  return SESSION_COMMANDS.get(name.lower())


def available_commands() -> List[SessionCommand]:
  return list(COMMAND_LIST)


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
  items = [i for i in session.items if i.role is not None]
  items = drop_instruction_prefix(items)
  for item in items[:MAX_MESSAGES]:
    payload = json.dumps(item.raw_payload, ensure_ascii=False)
    role = item.role or "unknown"
    lines.append(
      f"#{item.index} type={item.type} role={role} summary={item.summary!r}" \
    )
    lines.append(payload)
  return "\n".join(lines)
