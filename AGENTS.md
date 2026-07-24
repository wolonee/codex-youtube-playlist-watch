# Agent instructions

When working in this repository:

1. Read `README.md`, `config.json`, and `skills/watch/SKILL.md`.
2. Never use Whisper or another speech-to-text fallback.
3. Never commit `config.json`, `state.json`, cookies, downloaded media, or notes.
4. Process queue items only after `scan --claim`.
5. Call `done` only after verifying the Markdown note exists.
6. Call `fail` for every claimed item that cannot be completed.
7. Preserve idempotency and process all returned queue items sequentially.
8. Classify notes by broad subject; keep products and libraries in YAML metadata.
9. After relevant checks pass, publish the agent's changes, mark its PR ready,
   and merge it into `main` without requesting a separate approval.
