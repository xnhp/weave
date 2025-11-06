"""Test for Copilot CLI session parsing and detail view."""

import json
import tempfile
from pathlib import Path

import pytest
from textual.widgets import DataTable

from weave.app import WeaveApp
from weave.sessions import discover_sessions, load_session
from weave.screens import SessionDetailScreen


def create_test_copilot_session(sessions_root: Path, session_id: str = "test-session-123") -> Path:
    """Create a test Copilot CLI session file."""
    sessions_root.mkdir(parents=True, exist_ok=True)
    session_path = sessions_root / f"{session_id}.jsonl"
    
    # Create a realistic Copilot session with session.start, user.message, and assistant.message
    lines = [
        {
            "type": "session.start",
            "data": {
                "sessionId": session_id,
                "version": 1,
                "producer": "copilot-agent",
                "copilotVersion": "0.0.353",
                "startTime": "2025-11-06T08:00:00.000Z"
            },
            "id": "start-id",
            "timestamp": "2025-11-06T08:00:00.000Z",
            "parentId": None
        },
        {
            "type": "user.message",
            "data": {
                "content": "Hello, how are you?",
                "attachments": []
            },
            "id": "user-msg-1",
            "timestamp": "2025-11-06T08:00:10.000Z",
            "parentId": "start-id"
        },
        {
            "type": "assistant.message",
            "data": {
                "messageId": "asst-msg-1",
                "content": "Hello! I'm doing well, thank you for asking. How can I help you today?",
                "toolRequests": []
            },
            "id": "asst-msg-1",
            "timestamp": "2025-11-06T08:00:15.000Z",
            "parentId": "user-msg-1"
        },
        {
            "type": "user.message",
            "data": {
                "content": "Can you help me write a Python function?",
                "attachments": []
            },
            "id": "user-msg-2", 
            "timestamp": "2025-11-06T08:00:20.000Z",
            "parentId": "asst-msg-1"
        },
        {
            "type": "assistant.message",
            "data": {
                "messageId": "asst-msg-2",
                "content": "Of course! I'd be happy to help you write a Python function. What would you like the function to do?",
                "toolRequests": []
            },
            "id": "asst-msg-2",
            "timestamp": "2025-11-06T08:00:25.000Z",
            "parentId": "user-msg-2"
        }
    ]
    
    with session_path.open("w", encoding="utf-8") as f:
        for line in lines:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
    
    return session_path


def test_copilot_session_parsing():
    """Test that Copilot CLI sessions are parsed correctly."""
    with tempfile.TemporaryDirectory() as temp_dir:
        sessions_root = Path(temp_dir) / "sessions"
        session_path = create_test_copilot_session(sessions_root)
        
        # Test session discovery
        sessions = discover_sessions(sessions_root)
        assert len(sessions) == 1
        
        session_meta = sessions[0]
        assert session_meta.id == "test-session-123"
        assert session_meta.message_count == 4  # 5 total lines - 1 non-message line
        
        # Test session loading
        session = load_session(session_path)
        assert session.meta.id == "test-session-123"
        assert len(session.items) == 5
        
        # Check that user and assistant messages have correct roles
        user_messages = [item for item in session.items if item.role == "user"]
        assistant_messages = [item for item in session.items if item.role == "assistant"]
        
        assert len(user_messages) == 2
        assert len(assistant_messages) == 2
        
        # Check message content parsing
        assert "Hello, how are you?" in user_messages[0].summary
        assert "Hello! I'm doing well" in assistant_messages[0].summary
        assert "Python function" in user_messages[1].summary
        assert "happy to help" in assistant_messages[1].summary


def test_copilot_session_detail_view_parsing():
    """Test that Copilot CLI sessions parse correctly for detail view."""
    with tempfile.TemporaryDirectory() as temp_dir:
        sessions_root = Path(temp_dir) / "sessions" 
        session_path = create_test_copilot_session(sessions_root)
        
        # Load the session
        session = load_session(session_path)
        
        # Verify it has user and assistant messages
        user_messages = [item for item in session.items if item.role == "user"]
        assistant_messages = [item for item in session.items if item.role == "assistant"]
        
        assert len(user_messages) == 2, f"Expected 2 user messages, got {len(user_messages)}"
        assert len(assistant_messages) == 2, f"Expected 2 assistant messages, got {len(assistant_messages)}"
        
        # Verify content is parsed correctly
        assert "Hello, how are you?" in user_messages[0].summary
        assert "Hello! I'm doing well" in assistant_messages[0].summary
        assert "Python function" in user_messages[1].summary
        assert "happy to help" in assistant_messages[1].summary
        
        # Verify that session would not show as empty
        role_bearing_messages = [item for item in session.items if item.role is not None]
        assert len(role_bearing_messages) >= 4, "Session should have role-bearing messages"


if __name__ == "__main__":
    test_copilot_session_parsing()
    test_copilot_session_detail_view_parsing()
    print("All Copilot CLI session tests passed!")