

- [ ] Switch to integrated "name" property: https://github.com/openai/codex/releases/tag/rust-v0.46.0
- [x] Let the session overview screen own its session list state to reduce coupling with `WeaveApp`.
- [x] Simplify `SessionDetailScreen` lifecycle by relying on `on_show` and clearing pending data once applied.
- [ ] Factor session description formatting into a dedicated helper or widget to avoid duplicate strings.
- [ ] Introduce a helper/decorator to handle common “active session required” checks in actions.
- [ ] Move focus management fully into the overview screen rather than calling it from `WeaveApp`.
- [ ] Inline or relocate `description_preview`, `pinned_markup`, and `prioritize_sessions` to clarify ownership.
