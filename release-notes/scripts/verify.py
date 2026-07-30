"""Mechanical hallucination check: every draft entry must cite a real commit,
and every commit must be covered or explicitly dismissed."""
import json, sys

def main():
    collect = json.load(open(sys.argv[1], encoding="utf-8"))
    draft = json.load(open(sys.argv[2], encoding="utf-8"))

    known = {c["hash"] for c in collect["commits"]}
    cited = [e["hash"] for e in draft.get("entries", [])]
    dismissed = set(draft.get("dismissed", []))  # trivial commits: typo, fmt, etc.

    unknown = sorted(set(cited) - known)
    uncovered = sorted(h for h in known - set(cited) - dismissed)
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

    json.dump({"unknown_hashes": unknown, "uncovered_commits": uncovered,
               "missing_breaking_acknowledgement": missing_breaking, "ok": ok},
              sys.stdout, ensure_ascii=False, indent=2)
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
