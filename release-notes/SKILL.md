---
name: release-notes
description: Generate polished, evidence-backed release notes from raw git history — even with messy commit messages — and publish as a GitHub Release after user confirmation. Use when the user wants to write release notes, prepare a changelog, cut a release, draft a GitHub Release, or says in Chinese: 写发布说明, 生成 release notes, 准备发版, 更新 changelog, 帮我发一版.
---

# Release Notes

Write release notes that tell the truth about what shipped, from commit history alone.
Unlike conventional-commit tools, this works on messy history: read the diffs, not the messages.

## Workflow

Follow these eight steps in order. Do not skip the evidence steps — the skill's value is accuracy.

### 1. Survey

Run `python scripts/collect.py` (relative to this skill's directory) from the user's repo root.
It prints JSON: commit range, each commit's hash/subject/author/body/diff/`breaking_signals`, and a `truncated` flag.

- If `truncated` is true: report the overview and ask the user for a narrower range (`--from`), do not proceed with partial data silently.
- If the user gave explicit refs, pass `--from <ref> --to <ref>`.

### 2. Review Breaking Signals

`collect.py` attaches `breaking_signals` to each commit. Review every signal:

- `confidence: high` — direct removal/rename of a public API, config key, CLI flag, or persisted schema field. Treat as a mandatory review item: the draft must acknowledge it.
- `confidence: medium` — suspicious contract change. Investigate the diff; if confirmed, treat as high.

Signals with `confidence: low` or absent can be ignored unless the diff clearly contradicts them.

### 3. Understand

For each commit, read the **diff**, not the message. A commit named "wip" or "fix stuff"
may contain a real feature. Translate what the code change actually does into
user-perceivable behavior. Commits with no user-perceivable effect (typo, formatting,
comment changes, dev-only config) go on a dismiss list with a one-word reason.

### 4. Merge

Group commits into user-facing entries. Three commits touching the payment retry logic
become one entry. Order entries by user impact, not chronology.

### 5. Draft

Write in the dominant language of the repo's existing docs/CHANGELOG; default to English.

Structure:

## Highlights
2-4 sentences: why this release is worth upgrading to. Lead with the single biggest change.
If any breaking signal survived review, mention it here explicitly.

## New / ## Fixes / ## Improvements
- Entry text (abc1234)

Omit empty sections. Append each entry's source commit short-hash in parentheses.

## Migration
Required only when at least one breaking signal survived review.
One line per breaking change: what changed, who is affected, and what to do.

## Internal
One line summarizing dismissed trivia, or omit.

## Contributors
@mentions of non-bot authors.

### 6. Self-check

Write the draft mapping to a temp file: `{"entries": [{"text": "...", "hash": "abc1234"}],
"dismissed": ["def5678", ...]}` and run
`python scripts/verify.py <collect-output.json> <mapping.json>`.
- exit 0: continue.
- exit 1: fix the draft — `unknown_hashes` means invented sources (remove/re-anchor),
  `uncovered_commits` means missed changes (add entries or dismiss with reason),
  `missing_breaking_acknowledgement` means a high-confidence breaking change is not acknowledged
  in any entry text (add "breaking", "migration", or "incompatible" to the entry).

### 7. Present

Show the user: the draft, the version-bump suggestion (breaking → major, new features → minor,
fixes only → patch) with one line of reasoning, and the count of dismissed trivia.
Wait for explicit confirmation or edits.

### 8. Publish

On confirmation, run:
`gh release create <tag> --title <title> --notes-file <draft-file>`
If `gh` is missing, unauthenticated, or the repo has no GitHub remote: save the draft to a file
and print the manual publishing steps instead. Never publish without step-7 confirmation.

## Rules

- Every entry must trace to a commit hash. No exceptions.
- Never invent features not visible in a diff.
- Trivia is dismissed, never deleted silently — it appears in Internal or the dismiss count.
- No tags in repo: collect from root commit and say so.
- Ask before creating a git tag that does not exist yet.
