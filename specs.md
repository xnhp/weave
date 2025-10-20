

# Weave

An application for managing `codex` conversations, a.k.a. _sessions_.

## Usage

- Run `weave` to start the TUI.
- Left panel lists discovered sessions.
- Right panel shows messages for the selected session.
- Key bindings:
  - `F5`: reload sessions from disk.
  - `r`: resume the selected session via `codex resume <id>`.
  - `d`: delete the selected session file.
  - `b`: branch the selected session into a full copy.
  - `Ctrl+B`: branch the selected session into a new copy up to the highlighted
    message.
  - `Ctrl+E`: open the session name editor overlay for the selected session.
  - `P`: pin the selected session (stored in `~/.weave/pinned.json`).
  - `U`: unpin the selected session.
  - `y`: copy the highlighted message into a shared buffer.
  - `p`: append the buffered message to the active session.
  - `Enter`: open the Session Detail screen for the highlighted session.
  - `Esc`/`q`: return from the Session Detail screen to the Session Overview
    screen.
  - `Ctrl+Q`: quit the application.

## Background

`codex` is a TUI to interact with OpenAI LLMs. It can be launched with the
`codex` command, and specific sessions can be entered directly with
`codex resume <session-id>`. `codex` saves and reads sessions in JSON files
to/from disk.

## Main features

- Manage, find, continue conversations
- Branch off existing conversations
- Copy items between conversations


### Manage, find, continue sessions

- Auto-discover where codex stores sessions:
  - `~/.codex/sessions`
- Simple UI to list sessions ordered by recency with pinned entries highlighted
- Action to delete a session (removes the file from disk)
- Ability to launch `codex resume <session-id>` for the highlighted session and
  return to Weave after quitting codex
- Pinned sessions surface at the top of the session list (data stored outside
  the Codex session files)
- Display session names (first line) alongside each row when available


### Branching sessions

- Duplicate any existing session into a new file with a new identifier
- Support full-session branching and branching up to the currently selected
  entry
- Keep the original instructions and relevant message history intact

### Copy items between conversations

- Allow selecting an individual message
- Copy the message into an internal buffer (`y`)
- Paste the buffered message into any other open session (`p`)

### Session message filters

- Not applicable; all conversation entries are displayed without additional
  filtering controls

### Custom metadata

- Persist additional per-session metadata under `~/.weave`
- Track pinned (boolean) sessions that render at the top of the list
- Persist custom session names inside the Codex session file metadata for
  cross-tool visibility


## Interface

### Session Overview Screen
- Displayed after starting the application
- Lists all available sessions
- Select a session and press `RETURN`: Move to the Session Detail screen.
  - The highlighted session is shown in detail.
  - The previously selected session remains focused when returning from the
    detail screen.

### Session Detail Screen
This screen has three components:
1. Session details, containing session metadata, including the session name.
2. Message list
3. Message detail view
 - Press `Esc` or `q` to return to the Session Overview screen.


## Technical Basis

- TUI application
- Python
- Using `textual` as a TUI library
  - https://textual.textualize.io/tutorial/
  - https://textual.textualize.io/widgets/
  - https://textual.textualize.io/events/
  - https://textual.textualize.io/api/
  - https://textual.textualize.io/guide/testing/
  - https://textual.textualize.io/guide/reactivity/
  - https://textual.textualize.io/api/reactive/


## Configuration

- None for now
