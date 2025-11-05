"""CLI tool abstraction layer for different session-based CLI tools."""

from __future__ import annotations

import shutil
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


@dataclass
class CLIToolInfo:
    """Information about a CLI tool."""
    
    name: str
    display_name: str
    sessions_path: Path
    executable: str
    resume_args: List[str]


class CLITool(ABC):
    """Abstract base class for CLI tools that support sessions."""
    
    @property
    @abstractmethod
    def info(self) -> CLIToolInfo:
        """Return information about this CLI tool."""
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """Check if this CLI tool is available on the system."""
        pass
    
    @abstractmethod
    def get_sessions_path(self) -> Path:
        """Return the path where sessions are stored."""
        pass
    
    @abstractmethod
    def get_resume_command(self, session_id: str) -> List[str]:
        """Return the command to resume a session."""
        pass


class CodexCLI(CLITool):
    """Codex CLI tool implementation."""
    
    @property
    def info(self) -> CLIToolInfo:
        return CLIToolInfo(
            name="codex",
            display_name="Codex",
            sessions_path=Path.home() / ".codex" / "sessions",
            executable="codex",
            resume_args=["resume"],
        )
    
    def is_available(self) -> bool:
        """Check if codex command is available."""
        return shutil.which("codex") is not None
    
    def get_sessions_path(self) -> Path:
        """Return the path where Codex sessions are stored."""
        return self.info.sessions_path
    
    def get_resume_command(self, session_id: str) -> List[str]:
        """Return the command to resume a Codex session."""
        return ["codex", "resume", session_id]


class CopilotCLI(CLITool):
    """GitHub Copilot CLI tool implementation."""
    
    @property
    def info(self) -> CLIToolInfo:
        return CLIToolInfo(
            name="copilot",
            display_name="GitHub Copilot",
            sessions_path=Path.home() / ".copilot" / "session-state",
            executable="copilot",
            resume_args=["--resume"],
        )
    
    def is_available(self) -> bool:
        """Check if copilot command is available."""
        return shutil.which("copilot") is not None
    
    def get_sessions_path(self) -> Path:
        """Return the path where Copilot sessions are stored."""
        return self.info.sessions_path
    
    def get_resume_command(self, session_id: str) -> List[str]:
        """Return the command to resume a Copilot session."""
        return ["copilot", "--resume", session_id]


def detect_available_cli_tools() -> List[CLITool]:
    """Detect which CLI tools are available on the system."""
    tools = [CodexCLI(), CopilotCLI()]
    return [tool for tool in tools if tool.is_available()]


def get_primary_cli_tool(preference: Optional[str] = None) -> Optional[CLITool]:
    """Get the primary CLI tool to use.
    
    Args:
        preference: Optional preference for a specific tool ("codex" or "copilot")
        
    Returns:
        The preferred CLI tool if available, otherwise the first available tool.
    """
    available_tools = detect_available_cli_tools()
    
    if not available_tools:
        return None
    
    if preference:
        for tool in available_tools:
            if tool.info.name == preference:
                return tool
    
    # Return the first available tool (prefer codex if both available)
    for tool in available_tools:
        if tool.info.name == "codex":
            return tool
    
    return available_tools[0]


__all__ = [
    "CLITool",
    "CLIToolInfo", 
    "CodexCLI",
    "CopilotCLI",
    "detect_available_cli_tools",
    "get_primary_cli_tool",
]