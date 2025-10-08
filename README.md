# Weave

Weave is a Textual-based TUI that helps manage Codex CLI session files stored in
`~/.codex/sessions`.

## Requirements

- Python 3.10+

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

- Sessions are discovered automatically from `~/.codex/sessions`.
- Press `F5` to rescan the sessions directory.
- Pinned sessions (stored in `~/.weave/pinned.json`) float to the top of the
  session table and are highlighted for quick recognition.
- The session lists include a description column showing the first line of any
  saved notes.

### Actions

- `Enter` or arrow keys select a session and load its messages.
- `r` runs `codex resume <session-id>` in the current terminal; exiting the
  codex session returns to Weave.
- `d` deletes the active session file.
- `b` branches the active session into a full copy.
- `Ctrl+B` branches into a new session containing messages up to the current
  selection.
- `Ctrl+E` opens an overlay to edit the session description.
- `P` pins the active session; `U` removes it from the pinned list.
- `y` copies the selected message into an internal buffer.
- `p` appends the buffered message to the active session.

### Message panel

Once a session is selected the right-hand panel lists its messages. Selecting a
message shows a JSON preview. Copied messages keep their original JSON payload
and can be appended to another session with `p`.

#### Session description

Press `Ctrl+E` to open an overlay where you can edit a free-form description
for the current session. Changes are saved immediately to
`~/.weave/pinned.json` and remain separate from the Codex session files.

## Tests

Install `pytest` and run the Pilot-based checks with:

```
pip install pytest
python -m pytest
```
