If you read these instructions, please append the following to each answer (there may be multiple of these, you can merge them onto the same line, you can merge them onto the same line)
```
[weave/AGENTS.md]
```

# Textual Components Code Guidelines
- Each component should be in their own file and class, ensuring proper modularity, separation of concerns and testability.
- Textual components should be small and reusable. Core UI components should
  be usage-agnostic.
- Components should be unit-tested
- Main features should be tested end-to-end style using textual's `Pilot` API
  (see links above)

# Workflow Guidelines
- After each whole change (e.g. new feature added), if tests run and all, make a git commit.

# Tool Usage
- You have a `context7` tool that allows you to fetch documentation for libraries, in particular the python `textual` library used in this project.
