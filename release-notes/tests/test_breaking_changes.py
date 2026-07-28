import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parent.parent / "scripts" / "breaking_changes.py"
SPEC = importlib.util.spec_from_file_location("breaking_changes", MODULE_PATH)
breaking_changes = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(breaking_changes)
detect_breaking_signals = breaking_changes.detect_breaking_signals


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
