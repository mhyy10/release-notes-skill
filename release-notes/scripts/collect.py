"""Collect commit history with diffs as JSON for the release-notes skill."""
import argparse, json, subprocess, sys

from breaking_changes import detect_breaking_signals

SEP = "\x1e"  # record separator, cannot appear in commit messages

def git(*args, check=True):
    # -c core.quotepath=false: keep non-ASCII names raw instead of \octal escapes
    r = subprocess.run(["git", "-c", "core.quotepath=false", *args],
                       capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        sys.stderr.write(r.stderr)
        sys.exit(r.returncode)
    return r.stdout

def latest_tag():
    out = git("tag", "--sort=-version:refname", check=False).split()
    semverish = [t for t in out if any(ch.isdigit() for ch in t)]
    return semverish[0] if semverish else (out[0] if out else None)

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--from", dest="frm", default=None)
    p.add_argument("--to", dest="to", default="HEAD")
    p.add_argument("--max", dest="max_n", type=int, default=200)
    args = p.parse_args()

    frm = args.frm if args.frm is not None else latest_tag()
    rev = f"{frm}..{args.to}" if frm else args.to

    fmt = f"%h{SEP}%s{SEP}%an <%ae>{SEP}%b{SEP}%x1d"  # \x1d ends one record
    raw = git("log", f"--max-count={args.max_n + 1}", f"--format={fmt}", rev)
    records = [r for r in raw.split("\x1d") if r.strip()]
    truncated = len(records) > args.max_n

    commits = []
    for rec in records[: args.max_n]:
        parts = [x.strip() for x in rec.split(SEP)]
        h, subject, author, body = (parts + ["", "", "", ""])[:4]
        diff = git("show", "--format=", "--patch", h)
        commits.append({"hash": h, "subject": subject, "author": author,
                        "body": body, "diff": diff,
                        "breaking_signals": detect_breaking_signals(diff)})

    json.dump({"range": {"from": frm, "to": args.to}, "commits": commits,
               "truncated": truncated}, sys.stdout, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
