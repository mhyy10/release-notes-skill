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

    def test_non_ascii_survives_gbk_locale(self):
        # regression: on a GBK-locale Windows host, UTF-8 git output used to
        # crash collect with UnicodeDecodeError
        with tempfile.TemporaryDirectory() as d:
            git(d, "init", "-b", "main")
            (Path(d) / "a.txt").write_text("v1\n")
            git(d, "add", ".")
            git(d, "-c", "i18n.commitencoding=utf-8", "commit", "-m",
                "修复导出崩溃")
            env = {"PYTHONIOENCODING": "gbk", "PYTHONUTF8": "0"}
            e = dict(os.environ); e.update(env)
            r = subprocess.run([sys.executable, str(SCRIPT)], cwd=d,
                               capture_output=True, text=True,
                               encoding="utf-8", errors="replace", env=e)
            self.assertEqual(r.returncode, 0, r.stderr)
            data = json.loads(r.stdout)
            self.assertEqual(data["commits"][0]["subject"], "修复导出崩溃")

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

if __name__ == "__main__":
    unittest.main()
