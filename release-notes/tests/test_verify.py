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

if __name__ == "__main__":
    unittest.main()
