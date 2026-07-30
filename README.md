# release-notes

An agent skill that writes release notes from your git history — even when your commit messages are `wip`, `fix`, and `oops`.

git-cliff needs your commits to behave; this doesn't.

## Repository layout

- `release-notes/` — the skill itself (SKILL.md, scripts, tests, assets)
- `docs/superpowers/` — design specs and implementation plans

## How it works

Every line in the generated notes traces back to a commit hash.
A `collect` script feeds the agent full diffs, so it reads what the code actually does instead of trusting messages like "stuff".
A rule-based detector scans each diff for breaking-change signals (removed/renamed APIs, config-key changes, default changes, CLI contract changes, schema changes).
A `verify` script then mechanically checks the draft: no invented sources, no missed commits, and no unacknowledged high-confidence breaking changes.

## Demo

![Demo screenshot](release-notes/assets/demo.png)

Input — eleven commits with messages like these:

```
wip
fix
oops
tweak
change api
docs
stuff
fix again
update
bump
typo
```

Output — the release notes the skill produced from those exact commits:

```markdown
# Release Notes — v2.0.0

## Highlights

This release adds CSV export: rows can now be serialized to CSV text via the new `export_csv` function. It also renames the configuration keys (`retries` → `retry_count`, `timeout` → `timeout_seconds`), which is a breaking change — existing config files must be updated when upgrading. Retry and timeout defaults are now more generous, and two crash scenarios in CSV export have been fixed.

## New

- Add CSV export: new `export_csv` function serializes rows to CSV text (c8b458a)

## Fixes

- Fix crash in CSV export when cells are not strings (010daac)
- Fix crash in CSV export on empty input (e61e615)

## Improvements

- Increase default retries from 3 to 5 and timeout from 30s to 60s (46fa767, b005b2d)
- Rename config keys: `retries` → `retry_count`, `timeout` → `timeout_seconds`. **Breaking change**: update existing config files when upgrading (e1c5737, 13d7024)

## Migration

- Config keys renamed: `retries` → `retry_count`, `timeout` → `timeout_seconds`. Update existing config files before upgrading (e1c5737, 13d7024).

## Internal

README scaffolding and version bump to 2.0.0 (02226cf, 8d54f72). Dismissed trivia: a code comment addition (438b9db) and a README punctuation typo fix (7d84c3a).

## Contributors

@Jane
```

Same history. The messages said nothing; the diffs said everything.

In this example the detector flagged the config-key rename as `config-key-changed` with `confidence: high`, so the draft is forced to acknowledge it and recommend a major bump.

## Install

Copy the `release-notes/` directory into your agent's skills folder:

| Agent | Destination |
| --- | --- |
| Codex | `~/.codex/skills/release-notes/` |
| Claude Code | `~/.claude/skills/release-notes/` |
| OpenCode | `~/.config/opencode/skills/release-notes/` |
| Hermes | Copy into the Hermes skills directory (follows the Agent Skills standard) |

## Usage

Ask your agent: **"help me write release notes"** (or 帮我写发布说明).

## Requirements

- git
- Python 3
- Optional: the `gh` CLI, for publishing the draft as a GitHub Release

## Roadmap

- **v2** — shipped: breaking-change detection with mandatory acknowledgement in drafts
- **v3** — audience-tiered versions (users vs. operators vs. developers)
- **v4** — CHANGELOG.md sync
