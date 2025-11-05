# Plan to Add Copilot CLI Support

## ✅ COMPLETED IMPLEMENTATION

### Current Architecture Analysis
The application was originally hardcoded to work with Codex CLI:
- Sessions are discovered from `~/.codex/sessions` (was hardcoded in `sessions.py`)
- Resume functionality calls `codex resume <session-id>` (was hardcoded in `app.py`)
- All text and documentation references Codex specifically

### ✅ Completed Changes

#### 1. ✅ Add CLI Tool Abstraction Layer
Created `weave/cli_tools.py` with:
- Abstract base class `CLITool` defining interface for different CLI tools
- Concrete implementations: `CodexCLI` and `CopilotCLI` 
- Factory function to detect/select which CLI tool to use

#### 2. ✅ Update Session Discovery
Modified `weave/sessions.py`:
- Replaced hardcoded `SESSIONS_ROOT` with `DEFAULT_SESSIONS_ROOT`
- Added parameter to `discover_sessions()` to accept sessions root path
- Updated all session functions to work with configurable paths

#### 3. ✅ Update App Logic  
Modified `weave/app.py`:
- Added CLI tool detection/selection on startup
- Replaced hardcoded `codex resume` calls with CLI tool abstraction
- Updated notifications to use CLI tool name dynamically

#### 4. ✅ Configuration Support
Extended `weave/config.py`:
- Added `cli_tool` configuration option (auto-detect, codex, copilot)
- Added validation and default handling

#### 5. ✅ Update Documentation and UI
- Made all user-facing text CLI tool agnostic
- Updated README.md to mention both tools
- Updated command descriptions and help text

#### 6. ✅ Fix Tests
- Updated all tests to work with new session discovery interface
- Fixed monkeypatch issues with lambda functions
- All 15 tests now pass

## CLI Tool Specifications

### Codex CLI
- Sessions path: `~/.codex/sessions`
- Resume command: `codex resume <session-id>`
- Session file format: JSONL

### Copilot CLI
- Sessions path: `~/.copilot/session-state`
- Resume command: `copilot --resume <session-id>`
- Session file format: JSONL (compatible with existing parser)

## Implementation Results
- ✅ Sessions are handled internally the same way regardless of CLI tool
- ✅ The abstraction allows for easy addition of future CLI tools
- ✅ Configuration supports auto-detection with manual override
- ✅ All existing functionality works identically with both tools
- ✅ Application successfully detects and works with Copilot CLI sessions
- ✅ All tests pass and maintain existing functionality

## Files Modified
- ✅ **New**: `weave/cli_tools.py` 
- ✅ **Modified**: `weave/sessions.py`, `weave/app.py`, `weave/config.py`
- ✅ **Modified**: `weave/screens/session_overview_screen.py`, `weave/screens/session_tree_screen.py`
- ✅ **Modified**: `weave/session_commands.py`
- ✅ **Modified**: `README.md`, `tests/test_app.py`

## Next Steps (Optional Future Enhancements)
- Add CLI tool selection command to the command palette
- Add configuration UI for CLI tool preferences
- Support for additional CLI tools with session management