"""Test branching functionality with Copilot CLI sessions."""

import json
import tempfile
from pathlib import Path

from weave.sessions import branch_session, read_session_meta


def create_test_copilot_session(sessions_root: Path, session_id: str = "original-copilot-session") -> Path:
    """Create a test Copilot CLI session for branching tests."""
    sessions_root.mkdir(parents=True, exist_ok=True)
    session_path = sessions_root / f"{session_id}.jsonl"
    
    lines = [
        # Copilot session start
        {
            "type": "session.start",
            "data": {
                "sessionId": session_id,
                "version": 1,
                "producer": "copilot-agent",
                "copilotVersion": "0.0.353",
                "startTime": "2025-11-07T10:00:00.000Z"
            },
            "id": "start-id",
            "timestamp": "2025-11-07T10:00:00.000Z",
            "parentId": None
        },
        # User message
        {
            "type": "user.message",
            "data": {
                "content": "Hello, how are you?",
                "attachments": []
            },
            "id": "user-msg-1",
            "timestamp": "2025-11-07T10:00:10.000Z",
            "parentId": "start-id"
        },
        # Assistant message
        {
            "type": "assistant.message",
            "data": {
                "messageId": "asst-msg-1",
                "content": "Hello! I'm doing well, thank you for asking.",
                "toolRequests": []
            },
            "id": "asst-msg-1",
            "timestamp": "2025-11-07T10:00:15.000Z",
            "parentId": "user-msg-1"
        },
        # Another user message
        {
            "type": "user.message",
            "data": {
                "content": "Can you help me with Python?",
                "attachments": []
            },
            "id": "user-msg-2",
            "timestamp": "2025-11-07T10:00:20.000Z",
            "parentId": "asst-msg-1"
        }
    ]
    
    with session_path.open("w", encoding="utf-8") as f:
        for line in lines:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
    
    return session_path


def test_copilot_session_full_branch():
    """Test that full branching works correctly for Copilot sessions."""
    with tempfile.TemporaryDirectory() as temp_dir:
        sessions_root = Path(temp_dir) / "sessions"
        original_path = create_test_copilot_session(sessions_root)
        original_meta = read_session_meta(original_path)
        
        # Create a full branch
        new_meta = branch_session(original_meta, root=sessions_root)
        
        # Verify new session was created
        assert new_meta.path.exists()
        assert new_meta.id != original_meta.id
        
        # Check that the new session has the correct session ID in the Copilot format
        with new_meta.path.open("r", encoding="utf-8") as f:
            first_line = f.readline()
            first_entry = json.loads(first_line)
            
            # Should have the new session ID in the data.sessionId field
            assert first_entry["data"]["sessionId"] == new_meta.id
            
            # Should also have it in the payload field (for compatibility)
            assert first_entry["payload"]["id"] == new_meta.id
        
        # Verify all lines were copied
        with original_path.open("r") as orig, new_meta.path.open("r") as new:
            orig_lines = orig.readlines()
            new_lines = new.readlines()
            assert len(new_lines) == len(orig_lines)


def test_copilot_session_partial_branch():
    """Test that partial branching (branch to selection) works correctly for Copilot sessions."""
    with tempfile.TemporaryDirectory() as temp_dir:
        sessions_root = Path(temp_dir) / "sessions"
        original_path = create_test_copilot_session(sessions_root)
        original_meta = read_session_meta(original_path)
        
        # Create a partial branch (up to line 2 - session.start + first user message)
        new_meta = branch_session(original_meta, root=sessions_root, max_line_index=1)
        
        # Verify new session was created
        assert new_meta.path.exists()
        assert new_meta.id != original_meta.id
        
        # Check that the new session has the correct session ID
        with new_meta.path.open("r", encoding="utf-8") as f:
            first_line = f.readline()
            first_entry = json.loads(first_line)
            
            # Should have the new session ID in the data.sessionId field
            assert first_entry["data"]["sessionId"] == new_meta.id
            
            # Should also have it in the payload field (for compatibility)
            assert first_entry["payload"]["id"] == new_meta.id
        
        # Verify only the first 2 lines were copied
        with new_meta.path.open("r") as new:
            new_lines = new.readlines()
            assert len(new_lines) == 2  # session.start + first user message
        
        # Verify content is correct
        lines = []
        with new_meta.path.open("r") as f:
            for line in f:
                lines.append(json.loads(line))
        
        assert lines[0]["type"] == "session.start"
        assert lines[1]["type"] == "user.message"
        assert lines[1]["data"]["content"] == "Hello, how are you?"


def test_mixed_format_branching():
    """Test branching with both Codex and Copilot format elements."""
    with tempfile.TemporaryDirectory() as temp_dir:
        sessions_root = Path(temp_dir) / "sessions"
        sessions_root.mkdir(parents=True, exist_ok=True)
        
        # Create a session with mixed format (has both payload and data)
        mixed_session_path = sessions_root / "mixed-session.jsonl"
        
        mixed_line = {
            "type": "session.start",
            "data": {
                "sessionId": "mixed-original-id",
                "version": 1
            },
            "payload": {
                "id": "mixed-original-id",
                "timestamp": "2025-11-07T10:00:00.000Z"
            },
            "timestamp": "2025-11-07T10:00:00.000Z"
        }
        
        with mixed_session_path.open("w", encoding="utf-8") as f:
            f.write(json.dumps(mixed_line, ensure_ascii=False) + "\n")
        
        original_meta = read_session_meta(mixed_session_path)
        
        # Create a branch
        new_meta = branch_session(original_meta, root=sessions_root)
        
        # Check that both formats are updated correctly
        with new_meta.path.open("r", encoding="utf-8") as f:
            first_line = f.readline()
            first_entry = json.loads(first_line)
            
            # Both should have the new session ID
            assert first_entry["data"]["sessionId"] == new_meta.id
            assert first_entry["payload"]["id"] == new_meta.id
            
            # They should be the same ID
            assert first_entry["data"]["sessionId"] == first_entry["payload"]["id"]


if __name__ == "__main__":
    test_copilot_session_full_branch()
    test_copilot_session_partial_branch()
    test_mixed_format_branching()
    print("All Copilot branching tests passed!")