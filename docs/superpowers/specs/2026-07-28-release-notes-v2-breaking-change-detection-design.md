# release-notes v2 breaking-change detection design

## Goal

Add automatic breaking-change detection to the `release-notes` skill so the agent can surface likely breaking changes from raw diffs, highlight them in drafts, and suggest a major version bump with migration notes when warranted.

## Why now

v1 solved evidence-backed drafting from messy history. The next failure mode is more specific: a repo can ship a breaking change without any commit message admitting it. The skill should detect those changes early enough that the release notes do not understate upgrade risk.

## Non-goals

- Full semantic understanding across every programming language.
- Perfect recall for every possible breaking change.
- Publishing decisions without user confirmation.

## Design

Add a rule-based detector that scans each commit diff and emits structured signals.

### Signal model

Each commit may include `breaking_signals`, a list of findings:

- `kind`: stable machine-readable category
- `confidence`: `high` or `medium`
- `reason`: short human explanation
- `evidence`: the exact diff lines or patterns that triggered the finding

### Initial signal kinds

- `api-removed`: exported function/class/command removed
- `api-renamed`: public name replaced by another name
- `config-key-changed`: config key renamed, removed, or retyped
- `default-changed`: user-visible default changed in a way that may alter behavior
- `cli-contract-changed`: command, flag, or output contract changed
- `schema-changed`: stored data / payload shape changed incompatibly

### Confidence policy

- `high`: direct removal/rename of a likely public API, config key, CLI flag, or persisted schema field
- `medium`: suspicious contract change that needs agent/human review before being labeled breaking

### Skill workflow changes

Update the release-notes workflow to:

1. collect breaking signals alongside commit diffs
2. treat high-confidence signals as mandatory review items in the draft
3. mention confirmed breaking changes in Highlights and, when needed, Migration
4. recommend `major` bump only when at least one breaking signal survives review

### Verification changes

Extend the mechanical verifier so it can warn or fail when high-confidence breaking signals were detected but the draft contains no breaking-change acknowledgement.

## Error handling

The detector must be conservative enough to avoid blocking release note generation. If no signals are found, behavior stays identical to v1. If parsing fails for a file type, that file is ignored rather than failing the whole run.

## Testing

Add unit tests for detector rules using synthetic diffs. Add integration coverage proving `collect.py` emits structured signals and `verify.py` can enforce acknowledgement of high-confidence findings.

## Rollout

Ship as v2 while preserving v1 behavior when no breaking signals are present. Documentation should show one example of a detected rename/removal and the resulting release-notes treatment.
