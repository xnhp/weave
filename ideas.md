

# Weave (now)

## Let LLM summarise/name branches

## Let LLM discover where we went on a tangent in order to split off branch from there

# Associate Jira issues, build stati, local/remotebranches/clones, ... with tree/branch
---

# Future (weave also serves as chat UI)

## Speech-to-text
cf OpenAI whisper API, can also just use with my OpenAI key

## Automatically pick model
cf `mini-model-router`

## Create prompts / to-dos without having to submit/queue them yet
file-based would be nice because then agent could contribute to it

## Better text input for writing / editing prompts
just delegate to $EDITOR

## Automate multiple agents working in parallel
cf `git-make-clone` etc.




# Other thoughts
really for managing my own internal context just as much as managing the LLM context





## Branch inference for session tree
- Keep Codex data untouched; derive ancestry on demand.
- While loading a session, compute 64-bit hash per line plus prefix hashes to form a cumulative hash chain.
- Store prefix hashes in memory (and optionally persist the chain under `.weave` to avoid recomputation).
- To detect a parent, walk the new session's prefix hashes from longest to shortest until a matching hash chain from an older session is found; the longest match identifies the branching point and cutoff index.
- This makes parent detection O(total messages) rather than O(sessions² × messages), since each session contributes its hash chain once and lookups are dictionary hits.
- Edge cases: cache needs invalidation when sessions change; should verify that branching copies preserve message order, otherwise fall back to disk diffing for those outliers.
