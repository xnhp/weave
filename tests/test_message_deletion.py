"""Tests for message deletion functionality."""

import json
import tempfile
from pathlib import Path

import pytest

from weave.sessions import (
    delete_message_by_index,
    delete_messages_by_indices,
    delete_messages_from_index,
    load_session,
    read_session_meta,
)


def create_test_session(sessions_root: Path, session_id: str = "test-delete-123") -> Path:
    """Create a test session with multiple messages for deletion testing."""
    sessions_root.mkdir(parents=True, exist_ok=True)
    session_path = sessions_root / f"{session_id}.jsonl"
    
    lines = [
        # Session metadata
        {
            "type": "session_meta",
            "payload": {"id": session_id, "timestamp": "2025-11-06T10:00:00.000Z"},
            "timestamp": "2025-11-06T10:00:00.000Z"
        },
        # User message 1
        {
            "type": "user_message", 
            "payload": {"role": "user", "content": [{"type": "input_text", "text": "Hello, first message"}]},
            "timestamp": "2025-11-06T10:00:10.000Z"
        },
        # Assistant message 1
        {
            "type": "assistant_message",
            "payload": {"role": "assistant", "content": [{"type": "output_text", "text": "Hello! How can I help you?"}]},
            "timestamp": "2025-11-06T10:00:15.000Z"
        },
        # User message 2
        {
            "type": "user_message",
            "payload": {"role": "user", "content": [{"type": "input_text", "text": "Can you help with Python?"}]},
            "timestamp": "2025-11-06T10:00:20.000Z"
        },
        # Assistant message 2
        {
            "type": "assistant_message", 
            "payload": {"role": "assistant", "content": [{"type": "output_text", "text": "Of course! I'd be happy to help with Python."}]},
            "timestamp": "2025-11-06T10:00:25.000Z"
        },
        # User message 3
        {
            "type": "user_message",
            "payload": {"role": "user", "content": [{"type": "input_text", "text": "Write a function to reverse a string"}]},
            "timestamp": "2025-11-06T10:00:30.000Z"
        }
    ]
    
    with session_path.open("w", encoding="utf-8") as f:
        for line in lines:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
    
    return session_path


def test_delete_message_by_index():
    """Test deleting a single message by index."""
    with tempfile.TemporaryDirectory() as temp_dir:
        sessions_root = Path(temp_dir) / "sessions"
        session_path = create_test_session(sessions_root)
        
        # Load original session
        original_session = load_session(session_path)
        original_count = len(original_session.items)
        assert original_count == 5  # 5 actual messages (session_meta filtered out)
        
        # Delete message at index 1 (first user message in file, since session_meta is at index 0)
        success = delete_message_by_index(session_path, 1)
        assert success == True
        
        # Verify deletion
        updated_session = load_session(session_path)
        assert len(updated_session.items) == original_count - 1
        
        # Check that the right message was deleted (first user message)
        user_messages = [item for item in updated_session.items if item.role == "user"]
        assistant_messages = [item for item in updated_session.items if item.role == "assistant"]
        
        assert len(user_messages) == 2  # Lost one user message
        assert len(assistant_messages) == 2  # Still have all assistant messages


def test_delete_message_invalid_index():
    """Test deleting with invalid indices."""
    with tempfile.TemporaryDirectory() as temp_dir:
        sessions_root = Path(temp_dir) / "sessions"
        session_path = create_test_session(sessions_root)
        
        # Test negative index
        success = delete_message_by_index(session_path, -1)
        assert success == False
        
        # Test out of bounds index
        success = delete_message_by_index(session_path, 100)
        assert success == False
        
        # Verify session is unchanged
        session = load_session(session_path)
        assert len(session.items) == 5  # 5 messages (session_meta filtered out)


def test_delete_messages_by_indices():
    """Test deleting multiple messages by indices."""
    with tempfile.TemporaryDirectory() as temp_dir:
        sessions_root = Path(temp_dir) / "sessions"
        session_path = create_test_session(sessions_root)
        
        # Delete messages at indices 1, 3, 5 (first user message, second user message, third user message)
        # Note: index 0 is session_meta, so 1,3,5 are the user messages
        deleted_count = delete_messages_by_indices(session_path, [1, 3, 5])
        assert deleted_count == 3
        
        # Verify deletion
        updated_session = load_session(session_path)
        assert len(updated_session.items) == 2  # Only assistant messages should remain
        
        # Should only have assistant messages left
        user_messages = [item for item in updated_session.items if item.role == "user"]
        assistant_messages = [item for item in updated_session.items if item.role == "assistant"]
        
        assert len(user_messages) == 0  # All user messages deleted
        assert len(assistant_messages) == 2  # Assistant messages remain


def test_delete_messages_from_index():
    """Test deleting messages from a given index to the end."""
    with tempfile.TemporaryDirectory() as temp_dir:
        sessions_root = Path(temp_dir) / "sessions"
        session_path = create_test_session(sessions_root)
        
        # Delete from index 3 onwards (should remove last 3 messages in file)
        deleted_count = delete_messages_from_index(session_path, 3)
        assert deleted_count == 3
        
        # Verify deletion
        updated_session = load_session(session_path)
        assert len(updated_session.items) == 2  # First 2 actual messages remain
        
        # Check content - should have first user message and first assistant message
        assert updated_session.items[0].role == "user"
        assert updated_session.items[1].role == "assistant"


def test_delete_from_invalid_index():
    """Test delete from index with invalid indices."""
    with tempfile.TemporaryDirectory() as temp_dir:
        sessions_root = Path(temp_dir) / "sessions"
        session_path = create_test_session(sessions_root)
        
        # Test negative index
        deleted_count = delete_messages_from_index(session_path, -1)
        assert deleted_count == 0
        
        # Test out of bounds index  
        deleted_count = delete_messages_from_index(session_path, 100)
        assert deleted_count == 0
        
        # Verify session is unchanged
        session = load_session(session_path)
        assert len(session.items) == 5  # 5 messages (session_meta filtered out)


def test_delete_operations_preserve_session_meta():
    """Test that deletion operations preserve session metadata."""
    with tempfile.TemporaryDirectory() as temp_dir:
        sessions_root = Path(temp_dir) / "sessions"
        session_path = create_test_session(sessions_root)
        
        # Get original metadata
        original_meta = read_session_meta(session_path)
        original_session = load_session(session_path)
        
        # Delete some messages (indices 1,2 = first user and assistant message)
        delete_messages_by_indices(session_path, [1, 2])
        
        # Check that metadata is preserved
        updated_meta = read_session_meta(session_path)
        updated_session = load_session(session_path)
        
        assert updated_meta.id == original_meta.id
        assert updated_session.meta.id == original_session.meta.id
        
        # Check file structure - first line should still be session metadata
        with session_path.open('r') as f:
            first_line = f.readline()
            import json
            first_entry = json.loads(first_line)
            assert first_entry["type"] == "session_meta"


def test_delete_empty_session():
    """Test deletion operations on empty sessions."""
    with tempfile.TemporaryDirectory() as temp_dir:
        sessions_root = Path(temp_dir) / "sessions"
        sessions_root.mkdir(parents=True, exist_ok=True)
        
        # Create empty session file
        empty_session_path = sessions_root / "empty.jsonl"
        empty_session_path.touch()
        
        # Test deletion operations on empty file
        success = delete_message_by_index(empty_session_path, 0)
        assert success == False
        
        deleted_count = delete_messages_by_indices(empty_session_path, [0, 1, 2])
        assert deleted_count == 0
        
        deleted_count = delete_messages_from_index(empty_session_path, 0)
        assert deleted_count == 0


if __name__ == "__main__":
    test_delete_message_by_index()
    test_delete_message_invalid_index()
    test_delete_messages_by_indices()
    test_delete_messages_from_index()
    test_delete_from_invalid_index()
    test_delete_operations_preserve_session_meta()
    test_delete_empty_session()
    print("All message deletion tests passed!")