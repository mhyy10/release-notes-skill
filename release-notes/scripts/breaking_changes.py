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
