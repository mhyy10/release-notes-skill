# Release Notes — v1.0.0

## Highlights

First release of **release-notes**, an agent skill that writes evidence-backed
release notes from raw git history — even when commit messages are `wip`, `fix`,
and `oops`. Every generated line traces back to a commit hash: a collector script
feeds the agent full diffs, and a mechanical verifier rejects invented sources and
missed commits before you ever see the draft.

## New

- The skill itself: a 7-step evidence-anchored workflow (survey → understand →
  merge → draft → self-check → present → publish), compatible with Codex, Claude
  Code, OpenCode, and Hermes via the Agent Skills standard (1909c37)
- `collect.py`: turns git history into structured JSON — commit range detection
  from tags, per-commit metadata and full diffs, truncation flag (a4b724a)
- `verify.py`: mechanical hallucination check — fails if a draft cites a hash
  that doesn't exist or silently skips a commit (7432587)
- Messy-history acceptance corpus: builds a 12-commit repo with terrible messages
  hiding a feature, two fixes, and a breaking change, for end-to-end testing (9fe53de)
- README with a real before/after demo and install instructions for all four
  supported agents (23d4aef)

## Fixes

- Decode git output as UTF-8 regardless of system locale — previously crashed with
  `UnicodeDecodeError` on GBK-locale Windows when history contained non-ASCII text;
  includes a regression test simulating a GBK environment (c8a7a9e)

## Internal

Design spec and implementation plan documents (685a519, 0448597). Dismissed
trivia: none.

## Contributors

@yuemengtao
