# release-notes/tests/corpus/build_corpus.py
"""Build a messy-history test repo: 12 commits with terrible messages
hiding known real changes (1 feature, 2 fixes, 1 breaking, trivia)."""
import json, subprocess, sys
from pathlib import Path

PLAN = [
    ("init", {"app.py": "def main():\n    print('hello')\n"}),
    ("wip", {"app.py": "def main():\n    print('hello world')\n\ndef export_csv(rows):\n    return '\\n'.join(','.join(r) for r in rows)\n"}),  # FEATURE: CSV export
    ("fix", {"app.py": "def main():\n    print('hello world')\n\ndef export_csv(rows):\n    return '\\n'.join(','.join(str(c) for c in r) for r in rows)\n"}),  # FIX: non-str cell crash
    ("update", {"README.md": "# demo\n"}),
    ("stuff", {"config.yaml": "retries: 3\ntimeout: 30\n"}),
    ("fix again", {"config.yaml": "retries: 5\ntimeout: 60\n"}),
    ("oops", {"app.py": "def main():\n    print('hello world')\n\ndef export_csv(rows):\n    if not rows:\n        return ''\n    return '\\n'.join(','.join(str(c) for c in r) for r in rows)\n"}),  # FIX: empty input crash
    ("tweak", {"app.py": "# Export rows as CSV text.\ndef main():\n    print('hello world')\n\ndef export_csv(rows):\n    if not rows:\n        return ''\n    return '\\n'.join(','.join(str(c) for c in r) for r in rows)\n"}),  # trivia: comment
    ("change api", {"config.yaml": "retry_count: 5\ntimeout_seconds: 60\n"}),  # BREAKING: config keys renamed
    ("docs", {"README.md": "# demo\n\nConfig: retry_count, timeout_seconds\n"}),
    ("bump", {"version.txt": "2.0.0\n"}),
    ("typo", {"README.md": "# demo\n\nConfig: retry_count, timeout_seconds.\n"}),  # trivia
]

EXPECTED = {
    "must_mention": ["CSV export feature", "crash on non-string cells fixed",
                     "empty input no longer crashes", "config keys renamed (breaking)"],
    "must_dismiss_or_internal": ["comment added", "typo"],
}

def git(cwd, *args):
    env = {"GIT_AUTHOR_NAME": "Jane", "GIT_AUTHOR_EMAIL": "jane@example.com",
           "GIT_COMMITTER_NAME": "Jane", "GIT_COMMITTER_EMAIL": "jane@example.com"}
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                   env={**__import__("os").environ, **env})

def main():
    target = Path(sys.argv[1]); target.mkdir(parents=True, exist_ok=True)
    git(target, "init", "-b", "main")
    for i, (msg, files) in enumerate(PLAN):
        for name, content in files.items():
            (target / name).write_text(content)
        git(target, "add", ".")
        git(target, "commit", "-m", msg)
        if i == 0:
            git(target, "tag", "v1.0.0")
    (target / "expected.json").write_text(json.dumps(EXPECTED, indent=2))
    print(f"corpus repo ready at {target}; expected.json written")

if __name__ == "__main__":
    main()
