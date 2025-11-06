# Weave

Weave is a Textual-based TUI that helps manage CLI session files from supported tools like Codex CLI and GitHub Copilot CLI.

## Supported CLI Tools

- **Codex CLI**: Sessions stored in `~/.codex/sessions`
- **GitHub Copilot CLI**: Sessions stored in `~/.copilot/session-state`

Weave automatically detects which CLI tools are available and uses the appropriate one. You can also configure a preference in the settings.

## Requirements

- Python 3.10+
- Either Codex CLI or GitHub Copilot CLI (or both)

## Installation

From the repository root:

```
pip install -e .
```

This installs the `weave` console script.

## Usage

Launch the TUI with:

```
weave
```

### Session list view

- Sessions are discovered automatically from the appropriate CLI tool's session directory.
- Press `F5` to rescan the sessions directory.
- Pinned sessions (stored in `~/.weave/pinned.json`) float to the top of the
  session table and are highlighted for quick recognition.
- The session lists include a description column showing the first line of any
  saved notes.

### Actions

- `Enter` or arrow keys select a session and load its messages.
- `r` runs the appropriate resume command (`codex resume <session-id>` or `copilot --resume <session-id>`) in the current terminal; exiting the
  CLI session returns to Weave.
- `d` deletes the active session file.
- `b` branches the active session into a full copy.
- `Ctrl+B` branches into a new session containing messages up to the current
  selection.
- `Ctrl+E` opens an overlay to edit the session description.
- `P` pins the active session; `U` removes it from the pinned list.
- `y` copies the selected message into an internal buffer.
- `p` appends the buffered message to the active session.

### Message Deletion (Detail View)

When viewing session details:
- `Del` deletes the currently selected message after confirmation.
- `Shift+Del` deletes the selected message and all messages after it.
- Both operations require confirmation and cannot be undone.
- Session metadata is preserved during deletion operations.

### Message panel

Once a session is selected the right-hand panel lists its messages. Selecting a
message shows a JSON preview. Copied messages keep their original JSON payload
and can be appended to another session with `p`.

#### Session description

Press `Ctrl+E` to open an overlay where you can edit a free-form description
for the current session. Changes are saved immediately to
`~/.weave/pinned.json` and remain separate from the CLI session files.

## Configuration

Weave stores configuration in `weave/config.yaml`. You can configure:

- `cli_tool`: Which CLI tool to prefer (`auto`, `codex`, `copilot`)
  - `auto`: Automatically detect and prefer available tools (default)
  - `codex`: Force use of Codex CLI
  - `copilot`: Force use of GitHub Copilot CLI

## Tests

Install `pytest` and run the Pilot-based checks with:

```
pip install pytest
python -m pytest
```
