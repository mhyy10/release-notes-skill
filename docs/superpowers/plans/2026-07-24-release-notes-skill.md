# release-notes 技能实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建一个跨平台 Agent Skill：从纯 git 历史（烂 commit 也行）生成证据锚定的发布说明，确认后直发 GitHub Release。

**Architecture:** 单文件技能 `SKILL.md`（七步证据锚定流程）+ 一个 Python 采集脚本（`collect.py` 把 git 历史抽成 JSON，省 token 且四端可跑）+ 烂 commit 测试语料仓库做验收。无平台专属指令，仅依赖 git + gh + python。

**Tech Stack:** Agent Skills 标准（SKILL.md + YAML frontmatter）、Python 3、git CLI、gh CLI。

## Global Constraints

- 技能名必须为 `release-notes`
- frontmatter 仅含 `name` / `description` 两个字段
- 正文禁止出现任何平台专属指令（Codex directive、Claude slash command、特定工具名）
- 外部命令只允许 `git`、`gh`、`python`
- 辅助脚本必须用 Python（禁止 bash/ps1）
- 输出语言规则：跟随仓库现有文档主要语言，无法判断时默认英文
- 兼容目标：Codex / Claude Code / OpenCode / Hermes（Hermes 兼容性已验证：superpowers-zh 7.2k★ 项目证实其采用 Agent Skills 标准）
- 验收标准：零虚构条目、重大变更零遗漏、Highlights 准确反映版本重点

---

### Task 1: 采集脚本 collect.py

**Files:**
- Create: `release-notes/scripts/collect.py`
- Test: `release-notes/tests/test_collect.py`

**Interfaces:**
- Produces: CLI `python collect.py [--from <ref>] [--to <ref>] [--max N]`，stdout 输出 JSON：
  `{"range": {"from": "v1.0.0", "to": "HEAD"}, "commits": [{"hash": "abc1234", "subject": "wip", "author": "Jane <j@x.com>", "body": "...", "diff": "..."}], "truncated": false}`
- Consumes（消费方是 Task 3 的 SKILL.md 流程）：agent 运行此脚本拿到结构化历史，而不是自己逐条跑 git 命令。实现上先 `git log` 取元数据再逐 commit `git show --patch` 取 diff（避免解析日志与补丁混合输出）

- [ ] **Step 1: 写失败测试**

```python
# release-notes/tests/test_collect.py
import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "collect.py"

def git(cwd, *args, env=None):
    e = dict(os.environ)
    e.update({"GIT_AUTHOR_NAME": "Jane", "GIT_AUTHOR_EMAIL": "j@x.com",
              "GIT_COMMITTER_NAME": "Jane", "GIT_COMMITTER_EMAIL": "j@x.com",
              "GIT_AUTHOR_DATE": "2026-01-01T00:00:00", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00"})
    if env: e.update(env)
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, env=e)

def make_repo(path):
    git(path, "init", "-b", "main")
    (Path(path) / "a.txt").write_text("v1\n")
    git(path, "add", "."); git(path, "commit", "-m", "initial")
    git(path, "tag", "v1.0.0")
    (Path(path) / "a.txt").write_text("v2\n")
    git(path, "add", "."); git(path, "commit", "-m", "wip")

def run_collect(cwd, *args):
    r = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd, capture_output=True, text=True)
    return r

class TestCollect(unittest.TestCase):
    def test_range_and_fields(self):
        with tempfile.TemporaryDirectory() as d:
            make_repo(d)
            r = run_collect(d)
            self.assertEqual(r.returncode, 0, r.stderr)
            data = json.loads(r.stdout)
            self.assertEqual(data["range"]["from"], "v1.0.0")
            self.assertEqual(data["range"]["to"], "HEAD")
            self.assertEqual(len(data["commits"]), 1)
            c = data["commits"][0]
            self.assertEqual(c["subject"], "wip")
            self.assertIn("j@x.com", c["author"])
            self.assertIn("v2", c["diff"])
            self.assertFalse(data["truncated"])

    def test_no_tags_uses_root(self):
        with tempfile.TemporaryDirectory() as d:
            git(d, "init", "-b", "main")
            (Path(d) / "a.txt").write_text("x\n")
            git(d, "add", "."); git(d, "commit", "-m", "first")
            r = run_collect(d)
            data = json.loads(r.stdout)
            self.assertIsNone(data["range"]["from"])
            self.assertEqual(len(data["commits"]), 1)

    def test_max_truncates(self):
        with tempfile.TemporaryDirectory() as d:
            make_repo(d)
            (Path(d) / "b.txt").write_text("extra\n")
            git(d, "add", "."); git(d, "commit", "-m", "more stuff")
            r = run_collect(d, "--max", "1")
            data = json.loads(r.stdout)
            self.assertTrue(data["truncated"])
            self.assertEqual(len(data["commits"]), 1)

if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd release-notes; python -m unittest tests.test_collect -v`
Expected: FAIL，报错 `collect.py` 不存在 / FileNotFoundError

- [ ] **Step 3: 实现 collect.py**

```python
# release-notes/scripts/collect.py
"""Collect commit history with diffs as JSON for the release-notes skill."""
import argparse, json, subprocess, sys

SEP = "\x1e"  # record separator, cannot appear in commit messages

def git(*args, check=True):
    r = subprocess.run(["git", *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        sys.stderr.write(r.stderr)
        sys.exit(r.returncode)
    return r.stdout

def latest_tag():
    out = git("tag", "--sort=-version:refname", check=False).split()
    semverish = [t for t in out if any(ch.isdigit() for ch in t)]
    return semverish[0] if semverish else (out[0] if out else None)

def main():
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
                        "body": body, "diff": diff})

    json.dump({"range": {"from": frm, "to": args.to}, "commits": commits,
               "truncated": truncated}, sys.stdout, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd release-notes; python -m unittest tests.test_collect -v`
Expected: 3 个测试全部 PASS

- [ ] **Step 5: Commit**

```bash
git add release-notes/scripts/collect.py release-notes/tests/test_collect.py
git commit -m "feat: add collect.py history collector with tests"
```

---

### Task 2: 证据核对脚本 verify.py

**Files:**
- Create: `release-notes/scripts/verify.py`
- Test: `release-notes/tests/test_verify.py`

**Interfaces:**
- Consumes: 两个 JSON 文件——collect.py 的输出（事实源）、草稿映射 `{"entries": [{"text": "...", "hash": "abc1234"}, ...]}`（agent 起草时产出）
- Produces: CLI `python verify.py <collect.json> <draft.json>`；stdout 输出 JSON `{"unknown_hashes": [...], "uncovered_commits": [...], "ok": true|false}`，exit code 0 = ok

- [ ] **Step 1: 写失败测试**

```python
# release-notes/tests/test_verify.py
import json, subprocess, sys, tempfile, unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "verify.py"

COLLECT = {"range": {"from": "v1.0.0", "to": "HEAD"}, "truncated": False,
           "commits": [{"hash": "abc1234", "subject": "wip", "author": "J <j@x.com>", "body": "", "diff": "d1"},
                        {"hash": "def5678", "subject": "fix", "author": "J <j@x.com>", "body": "", "diff": "d2"}]}

def run_verify(collect, draft):
    with tempfile.TemporaryDirectory() as d:
        c = Path(d) / "c.json"; m = Path(d) / "m.json"
        c.write_text(json.dumps(collect)); m.write_text(json.dumps(draft))
        return subprocess.run([sys.executable, str(SCRIPT), str(c), str(m)], capture_output=True, text=True)

class TestVerify(unittest.TestCase):
    def test_all_covered_ok(self):
        r = run_verify(COLLECT, {"entries": [{"text": "a", "hash": "abc1234"}, {"text": "b", "hash": "def5678"}]})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(json.loads(r.stdout)["ok"])

    def test_unknown_hash_fails(self):
        r = run_verify(COLLECT, {"entries": [{"text": "ghost", "hash": "fff0000"}]})
        self.assertEqual(r.returncode, 1)
        self.assertIn("fff0000", json.loads(r.stdout)["unknown_hashes"])

    def test_uncovered_commit_fails(self):
        r = run_verify(COLLECT, {"entries": [{"text": "a", "hash": "abc1234"}]})
        self.assertEqual(r.returncode, 1)
        self.assertIn("def5678", json.loads(r.stdout)["uncovered_commits"])

if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: 运行测试确认失败**

Run: `cd release-notes; python -m unittest tests.test_verify -v`
Expected: FAIL，`verify.py` 不存在

- [ ] **Step 3: 实现 verify.py**

```python
# release-notes/scripts/verify.py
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
    ok = not unknown and not uncovered

    json.dump({"unknown_hashes": unknown, "uncovered_commits": uncovered, "ok": ok},
              sys.stdout, ensure_ascii=False, indent=2)
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
```

- [ ] **Step 4: 运行测试确认通过**

Run: `cd release-notes; python -m unittest tests.test_verify -v`
Expected: 3 个测试全部 PASS

- [ ] **Step 5: Commit**

```bash
git add release-notes/scripts/verify.py release-notes/tests/test_verify.py
git commit -m "feat: add verify.py evidence checker with tests"
```

---

### Task 3: SKILL.md 主体

**Files:**
- Create: `release-notes/SKILL.md`

**Interfaces:**
- Consumes: `scripts/collect.py`（Task 1）、`scripts/verify.py`（Task 2）——路径相对 SKILL.md 所在目录
- Produces: 完整技能定义，agent 装载后按七步流程执行

- [ ] **Step 1: 写 SKILL.md**

```markdown
---
name: release-notes
description: Generate polished, evidence-backed release notes from raw git history — even with messy commit messages — and publish as a GitHub Release after user confirmation. Use when the user wants to write release notes, prepare a changelog, cut a release, draft a GitHub Release, or says in Chinese: 写发布说明, 生成 release notes, 准备发版, 更新 changelog, 帮我发一版.
---

# Release Notes

Write release notes that tell the truth about what shipped, from commit history alone.
Unlike conventional-commit tools, this works on messy history: read the diffs, not the messages.

## Workflow

Follow these seven steps in order. Do not skip the evidence steps — the skill's value is accuracy.

### 1. Survey

Run `python scripts/collect.py` (relative to this skill's directory) from the user's repo root.
It prints JSON: commit range, each commit's hash/subject/author/body/diff, and a `truncated` flag.

- If `truncated` is true: report the overview and ask the user for a narrower range (`--from`), do not proceed with partial data silently.
- If the user gave explicit refs, pass `--from <ref> --to <ref>`.

### 2. Understand

For each commit, read the **diff**, not the message. A commit named "wip" or "fix stuff"
may contain a real feature. Translate what the code change actually does into
user-perceivable behavior. Commits with no user-perceivable effect (typo, formatting,
comment changes, dev-only config) go on a dismiss list with a one-word reason.

### 3. Merge

Group commits into user-facing entries. Three commits touching the payment retry logic
become one entry. Order entries by user impact, not chronology.

### 4. Draft

Write in the dominant language of the repo's existing docs/CHANGELOG; default to English.

Structure:

## Highlights
2-4 sentences: why this release is worth upgrading to. Lead with the single biggest change.

## New / ## Fixes / ## Improvements
- Entry text (abc1234)

Omit empty sections. Append each entry's source commit short-hash in parentheses.

## Internal
One line summarizing dismissed trivia, or omit.

## Contributors
@mentions of non-bot authors.

### 5. Self-check

Write the draft mapping to a temp file: `{"entries": [{"text": "...", "hash": "abc1234"}],
"dismissed": ["def5678", ...]}` and run
`python scripts/verify.py <collect-output.json> <mapping.json>`.
- exit 0: continue.
- exit 1: fix the draft — `unknown_hashes` means invented sources (remove/re-anchor),
  `uncovered_commits` means missed changes (add entries or dismiss with reason).

### 6. Present

Show the user: the draft, the version-bump suggestion (breaking → major, new features → minor,
fixes only → patch) with one line of reasoning, and the count of dismissed trivia.
Wait for explicit confirmation or edits.

### 7. Publish

On confirmation, run:
`gh release create <tag> --title <title> --notes-file <draft-file>`
If `gh` is missing, unauthenticated, or the repo has no GitHub remote: save the draft to a file
and print the manual publishing steps instead. Never publish without step-6 confirmation.

## Rules

- Every entry must trace to a commit hash. No exceptions.
- Never invent features not visible in a diff.
- Trivia is dismissed, never deleted silently — it appears in Internal or the dismiss count.
- No tags in repo: collect from root commit and say so.
- Ask before creating a git tag that does not exist yet.
```

- [ ] **Step 2: 人工审查清单核对**

逐条核对 SKILL.md 是否满足 Global Constraints：
- frontmatter 仅 name/description → 检查
- 无平台专属指令 → 全文搜索 `::`、slash command、Codex/Claude 字样（除 description 中的触发词外不应出现）
- 命令仅 git/gh/python → 检查
- 七步流程与 spec §3 一致 → 检查
- 错误边界（无 tag / 超量 / gh 不可用 / 无感知变更）全部覆盖 → 检查

- [ ] **Step 3: Commit**

```bash
git add release-notes/SKILL.md
git commit -m "feat: add release-notes SKILL.md with evidence-anchored workflow"
```

---

### Task 4: 烂 commit 语料测试仓库（验收）

**Files:**
- Create: `release-notes/tests/corpus/build_corpus.py`

**Interfaces:**
- Produces: CLI `python build_corpus.py <target-dir>`，生成含 12 条烂 message commit 的 git 仓库，并打印 `expected.json`（预埋真实变更清单，用于人工对照验收）

- [ ] **Step 1: 实现 build_corpus.py**

```python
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
```

- [ ] **Step 2: 构建语料仓库并冒烟 collect.py**

Run: `python release-notes/tests/corpus/build_corpus.py C:\tmp\rn-corpus; cd C:\tmp\rn-corpus; python <技能目录>/scripts/collect.py`
Expected: JSON 含 11 条 commit（v1.0.0 之后），`truncated: false`，"wip" 的 diff 里能看到 `export_csv`

- [ ] **Step 3: 端到端人工验收**

在语料仓库上按 SKILL.md 流程完整走一遍（可由执行 agent 代行，按七步严格执行），用 `expected.json` 对照产出草稿：
- `must_mention` 四条全部出现在草稿中（重大变更零遗漏）
- 每条都带真实 hash，verify.py exit 0（零虚构）
- trivia 两条不出现在 New/Fixes/Improvements（进了 Internal 或 dismiss）
- Highlights 首句聚焦 CSV export 或 config breaking change

- [ ] **Step 4: Commit**

```bash
git add release-notes/tests/corpus/build_corpus.py
git commit -m "test: add messy-history corpus builder for acceptance"
```

---

### Task 5: README 与发布物料

**Files:**
- Create: `release-notes/README.md`

- [ ] **Step 1: 写 README**

内容要点（英文为主，传播面向国际受众）：
- 一句话定位 + "git-cliff needs your commits to behave; this doesn't."
- 前后对比 demo（Task 4 的真实输出：左边 12 条烂 message，右边生成的发布说明）
- 安装方式：Codex（`~/.codex/skills/`）、Claude Code（`~/.claude/skills/`）、OpenCode（`~/.config/opencode/skills/`）、Hermes（技能目录）四种路径
- 用法一句话："ask your agent: help me write release notes"
- 证据锚定机制的 3 行解释（这是信任点）
- v2-v4 roadmap（breaking 检测、受众分层、CHANGELOG 同步）

- [ ] **Step 2: 全量测试回归**

Run: `cd release-notes; python -m unittest discover tests -v`
Expected: collect 3 + verify 3 全部 PASS

- [ ] **Step 3: Commit**

```bash
git add release-notes/README.md
git commit -m "docs: add README with demo and install instructions"
```

---

## Self-Review 记录

- Spec 覆盖：§3 七步流程 → Task 3；证据锚定 → Task 2 + Task 3 step 5；采集 → Task 1；§5 错误边界 → Task 3 Rules + collect.py truncated；§6 输出格式 → Task 3 step 4；§8 验收 → Task 4；四端兼容 → Global Constraints + Task 5 安装说明。无缺口。
- 占位符扫描：无 TBD/TODO，所有代码步骤含完整代码。
- 类型一致性：collect 输出 JSON 字段（hash/subject/author/body/diff/truncated/range.from/range.to）在 Task 1 测试、Task 2 消费、Task 3 SKILL.md 中一致；verify 输入（entries[].text/.hash, dismissed[]）与输出（unknown_hashes/uncovered_commits/ok）在 Task 2/3 间一致。
- 已修正：collect.py 初版用 \x1e 分割 `git log -p` 混合输出的方案解析脆弱，改为先 log 取元数据、再逐 commit `git show --patch`；`--max 0` 的边界测试改为 `--max 1` 断言行数，语义更明确。

