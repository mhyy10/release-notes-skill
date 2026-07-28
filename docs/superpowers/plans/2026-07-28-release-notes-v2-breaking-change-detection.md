# release-notes v2 breaking-change detection Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add automatic breaking-change signal detection to the release-notes skill and make the drafting workflow acknowledge high-confidence findings.

**Architecture:** Introduce a small rule-based detector module that scans commit diffs and returns structured signals, wire it into `collect.py`, extend `verify.py` to require acknowledgement for high-confidence signals, and update `SKILL.md` so the drafting workflow treats those signals as mandatory review items.

**Tech Stack:** Python 3, unittest, git

## Global Constraints

- Follow existing Python/stdlib-only style in `release-notes/scripts/`.
- Preserve v1 behavior when no breaking signals are found.
- All new behavior must be covered by tests written before implementation.
- Commit frequently, scoped to this feature only.

## File Structure

- Create: `release-notes/scripts/breaking_changes.py`
- Modify: `release-notes/scripts/collect.py`
- Modify: `release-notes/scripts/verify.py`
- Modify: `release-notes/SKILL.md`
- Test: `release-notes/tests/test_breaking_changes.py`
- Test: `release-notes/tests/test_collect.py`
- Test: `release-notes/tests/test_verify.py`

## Task 1: Add rule-based breaking-change detector

**Files:**
- Create: `release-notes/scripts/breaking_changes.py`
- Test: `release-notes/tests/test_breaking_changes.py`

**Interfaces:**
- Consumes: raw unified diff text for one commit
- Produces: `detect_breaking_signals(diff_text: str) -> list[dict]`

- [ ] **Step 1: Write failing tests for detector rules**

```python
import unittest

from scripts.breaking_changes import detect_breaking_signals


class TestBreakingChanges(unittest.TestCase):
    def test_detects_config_key_rename(self):
        diff = """diff --git a/config.yaml b/config.yaml
-retries: 3
-timeout: 30
+retry_count: 5
+timeout_seconds: 60
"""
        signals = detect_breaking_signals(diff)
        kinds = {s["kind"] for s in signals}
        self.assertIn("config-key-changed", kinds)

    def test_detects_public_api_removal(self):
        diff = """diff --git a/app.py b/app.py
-def export_csv(rows):
-    return ''
"""
        signals = detect_breaking_signals(diff)
        self.assertTrue(any(s["kind"] == "api-removed" for s in signals))

    def test_detects_default_change(self):
        diff = """diff --git a/settings.py b/settings.py
-DEFAULT_TIMEOUT = 30
+DEFAULT_TIMEOUT = 60
"""
        signals = detect_breaking_signals(diff)
        self.assertTrue(any(s["kind"] == "default-changed" for s in signals))

    def test_returns_empty_list_for_trivia(self):
        diff = """diff --git a/README.md b/README.md
-Config: retry_count, timeout_seconds
+Config: retry_count, timeout_seconds.
"""
        self.assertEqual(detect_breaking_signals(diff), [])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run tests and verify failure**

Run: `python -m unittest release-notes.tests.test_breaking_changes -v`
Expected: FAIL with `ModuleNotFoundError` or missing function

- [ ] **Step 3: Implement minimal detector**

```python
"""Heuristic breaking-change detector for unified diffs."""

import re


def detect_breaking_signals(diff_text: str) -> list[dict]:
    signals = []
    removed = []
    added = []

    for line in diff_text.splitlines():
        if line.startswith("+++") or line.startswith("---"):
            continue
        if line.startswith("-"):
            removed.append(line[1:].strip())
        elif line.startswith("+"):
            added.append(line[1:].strip())

    removed_defs = [x for x in removed if re.match(r"^(def|class)\s+\w+", x)]
    if removed_defs:
        signals.append({
            "kind": "api-removed",
            "confidence": "high",
            "reason": "public function or class removed",
            "evidence": removed_defs,
        })

    removed_kv = {x.split(":", 1)[0].strip() for x in removed if ":" in x}
    added_kv = {x.split(":", 1)[0].strip() for x in added if ":" in x}
    if removed_kv and added_kv and removed_kv != added_kv:
        signals.append({
            "kind": "config-key-changed",
            "confidence": "high",
            "reason": "configuration keys renamed or removed",
            "evidence": sorted(removed_kv | added_kv),
        })

    removed_defaults = [x for x in removed if re.match(r"^[A-Z_]+\s*=", x)]
    added_defaults = [x for x in added if re.match(r"^[A-Z_]+\s*=", x)]
    if removed_defaults and added_defaults:
        signals.append({
            "kind": "default-changed",
            "confidence": "medium",
            "reason": "user-visible default value changed",
            "evidence": removed_defaults + added_defaults,
        })

    return signals
```

- [ ] **Step 4: Run tests and verify pass**

Run: `python -m unittest release-notes.tests.test_breaking_changes -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add release-notes/scripts/breaking_changes.py release-notes/tests/test_breaking_changes.py
git commit -m "feat: add breaking-change signal detector"
```

## Task 2: Emit breaking signals from collect.py

**Files:**
- Modify: `release-notes/scripts/collect.py`
- Test: `release-notes/tests/test_collect.py`

**Interfaces:**
- Consumes: `detect_breaking_signals(diff_text)`
- Produces: commit objects with optional `breaking_signals`

- [ ] **Step 1: Add failing integration test**

```python
def test_collect_includes_breaking_signals(self):
    with tempfile.TemporaryDirectory() as d:
        git(d, "init", "-b", "main")
        (Path(d) / "config.yaml").write_text("retries: 3\n")
        git(d, "add", "."); git(d, "commit", "-m", "initial")
        git(d, "tag", "v1.0.0")
        (Path(d) / "config.yaml").write_text("retry_count: 5\n")
        git(d, "add", "."); git(d, "commit", "-m", "change api")
        r = run_collect(d)
        data = json.loads(r.stdout)
        self.assertIn("breaking_signals", data["commits"][0])
        self.assertTrue(any(s["kind"] == "config-key-changed" for s in data["commits"][0]["breaking_signals"]))
```

- [ ] **Step 2: Run test and verify failure**

Run: `python -m unittest release-notes.tests.test_collect -v`
Expected: FAIL with missing `breaking_signals`

- [ ] **Step 3: Implement collect integration**

```python
from breaking_changes import detect_breaking_signals
...
commits.append({
    "hash": h,
    "subject": subject,
    "author": author,
    "body": body,
    "diff": diff,
    "breaking_signals": detect_breaking_signals(diff),
})
```

- [ ] **Step 4: Run test and verify pass**

Run: `python -m unittest release-notes.tests.test_collect -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add release-notes/scripts/collect.py release-notes/tests/test_collect.py
git commit -m "feat: include breaking signals in collect output"
```

## Task 3: Extend verify.py for breaking-change acknowledgement

**Files:**
- Modify: `release-notes/scripts/verify.py`
- Test: `release-notes/tests/test_verify.py`

**Interfaces:**
- Consumes: collect JSON with `breaking_signals`
- Produces: JSON result including `missing_breaking_acknowledgement`

- [ ] **Step 1: Add failing verifier test**

```python
def test_high_confidence_breaking_requires_acknowledgement(self):
    collect = dict(COLLECT)
    collect["commits"] = [
        dict(COLLECT["commits"][0], breaking_signals=[{
            "kind": "config-key-changed",
            "confidence": "high",
            "reason": "configuration keys renamed or removed",
            "evidence": ["retries", "retry_count"],
        }]),
        COLLECT["commits"][1],
    ]
    r = run_verify(collect, {"entries": [{"text": "a", "hash": "abc1234"}, {"text": "b", "hash": "def5678"}]})
    self.assertEqual(r.returncode, 1)
    self.assertIn("abc1234", json.loads(r.stdout)["missing_breaking_acknowledgement"])
```

- [ ] **Step 2: Run test and verify failure**

Run: `python -m unittest release-notes.tests.test_verify -v`
Expected: FAIL with no `missing_breaking_acknowledgement`

- [ ] **Step 3: Implement minimal acknowledgement rule**

```python
breaking_hashes = {
    c["hash"] for c in collect["commits"]
    if any(s.get("confidence") == "high" for s in c.get("breaking_signals", []))
}
acknowledged = {
    e["hash"] for e in draft.get("entries", [])
    if any(token in e.get("text", "").lower() for token in ["breaking", "migration", "incompatible"])
}
missing_breaking = sorted(breaking_hashes - acknowledged)
ok = not unknown and not uncovered and not missing_breaking
```

- [ ] **Step 4: Run test and verify pass**

Run: `python -m unittest release-notes.tests.test_verify -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add release-notes/scripts/verify.py release-notes/tests/test_verify.py
git commit -m "feat: require acknowledgement for high-confidence breaking signals"
```

## Task 4: Update skill workflow for v2

**Files:**
- Modify: `release-notes/SKILL.md`
- Test: `release-notes/tests/test_collect.py` or smoke validation via existing tests

**Interfaces:**
- Consumes: new `breaking_signals` field
- Produces: updated agent instructions for drafting and version-bump suggestions

- [ ] **Step 1: Update workflow text**

Add explicit instructions to:
- review `breaking_signals` before drafting
- treat high-confidence findings as mandatory candidate breaking changes
- mention confirmed breaking changes in Highlights and Migration
- suggest major bump only after review confirms a breaking signal

- [ ] **Step 2: Run all tests**

Run: `python -m unittest discover release-notes/tests -v`
Expected: PASS

- [ ] **Step 3: Commit**

```bash
git add release-notes/SKILL.md
git commit -m "docs: teach release-notes workflow to handle breaking signals"
```

## Self-Review

- Spec coverage: detector, collect integration, verifier enforcement, workflow updates are all represented.
- Placeholder scan: no TBD/TODO placeholders.
- Type consistency: `breaking_signals` and `missing_breaking_acknowledgement` names are consistent across tasks.
