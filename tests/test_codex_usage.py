import json
import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    from compression import zstd
except ImportError:
    zstd = None


class UsageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root / "data"
        self.cli = [sys.executable, "-I", "-m", "codex_usage_card.cli"]
        self.card = self.root / "assets/codex-usage.svg"
        self.run_cmd("git", "init", "-b", "main")

    def run_cmd(self, *args, check=True):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(
            CODEX_HOME=str(self.home),
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_NOSYSTEM="1",
        )
        result = subprocess.run(
            args, cwd=self.root, env=env, capture_output=True, check=False
        )
        if check:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def log(self, name, model, total, cwd=None, session="one"):
        path = self.home / name
        path.parent.mkdir(parents=True, exist_ok=True)
        usage = {"total_tokens": total, "input_tokens": total - 1, "output_tokens": 1}
        events = [
            {
                "type": "session_meta",
                "payload": {"id": session, "cwd": str(cwd or self.root)},
            },
            {"type": "turn_context", "payload": {"model": model}},
            {
                "type": "event_msg",
                "timestamp": f"2026-01-0{total // 100}T00:00:00Z",
                "payload": {
                    "type": "token_count",
                    "info": {"total_token_usage": usage},
                },
            },
        ]
        data = ("".join(json.dumps(e) + "\n" for e in events) + '{"partial"').encode()
        path.write_bytes(zstd.compress(data) if path.suffix == ".zst" else data)

    @unittest.skipIf(zstd is None, "compression.zstd unavailable")
    def test_compressed_sessions_merge_with_plain_logs(self):
        self.log("archived_sessions/old.jsonl.zst", "old", 100, self.root / "src")
        self.log("sessions/new.jsonl", "new", 300)
        self.log("sessions/copy.jsonl.zst", "new", 300)
        self.log("sessions/2026/01/only.jsonl.zst", "only", 400, session="two")
        self.log("sessions/other.jsonl.zst", "other", 900, self.root.parent)
        stats = self.run_cmd(*self.cli, "stats").stdout.splitlines()
        self.assertEqual(
            stats, [b"2 sessions, 700 tokens", b"only: 400", b"new: 200", b"old: 100"]
        )

    def test_unreadable_compressed_log_preserves_card(self):
        self.log("sessions/new.jsonl", "new", 300)
        (self.home / "sessions/bad.jsonl.zst").write_bytes(b"invalid")
        self.card.parent.mkdir()
        self.card.write_bytes(b"existing")
        result = self.run_cmd(*self.cli, "generate", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b".jsonl.zst", result.stderr)
        self.assertNotIn(b"Traceback", result.stderr)
        self.assertEqual(self.card.read_bytes(), b"existing")

    def test_commit(self):
        self.log("sessions/new.jsonl", "auto/b&c", 300)
        self.log("archived_sessions/old.jsonl", "a", 100, self.root / "src")
        self.log("sessions/copy.jsonl", "a", 100)
        self.log("sessions/ignored.jsonl", "private", 900, self.root.parent)
        self.run_cmd(*self.cli, "init")
        self.assertFalse((self.root / "README.md").exists())
        (self.root / "main.py").touch()
        self.run_cmd("git", "add", "main.py")
        self.run_cmd(
            "git",
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.org",
            "commit",
            "-m",
            "test\n\nCo-authored-by: Codex <codex@openai.com>",
        )
        svg = self.run_cmd("git", "show", "HEAD:assets/codex-usage.svg").stdout
        text = " ".join(ET.fromstring(svg).itertext())
        self.assertIn("300 tokens · 1 sessions", text)
        self.assertIn("b&c", text)
        self.assertIn("66.67%", text)
        self.assertNotIn("private", text)
        self.card.write_text("manual change")
        self.run_cmd(*self.cli, "hook")
        self.assertEqual(self.card.read_text(), "manual change")

    def test_custom_output(self):
        self.log("sessions/a.jsonl", "abc", 100)
        self.run_cmd(*self.cli, "init")
        path = "docs/my cards/usage.svg"
        self.run_cmd(*self.cli, "init", "--output", path)
        self.run_cmd(*self.cli, "init")
        self.assertTrue((self.root / path).exists())
        self.assertTrue(self.card.exists())
        self.run_cmd(*self.cli, "generate", "-o", "preview.svg")
        self.assertTrue((self.root / "preview.svg").exists())
        (self.root / path).unlink()
        self.run_cmd(*self.cli, "generate")
        self.assertTrue((self.root / path).exists())
        self.run_cmd(*self.cli, "hook")
        self.assertEqual(self.run_cmd("git", "ls-files").stdout.strip(), path.encode())

    def test_install_output_and_invalid_paths(self):
        for path in ("../out.svg", ".git/out.svg", "README.md", str(self.card)):
            result = self.run_cmd(*self.cli, "init", "-o", path, check=False)
            self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / ".git/hooks/pre-commit").exists())
        self.run_cmd(*self.cli, "install", "-o", "usage.svg")
        self.log("sessions/a.jsonl", "abc", 100)
        self.run_cmd(*self.cli, "hook")
        self.assertTrue((self.root / "usage.svg").exists())
        self.assertFalse(self.card.exists())

    def test_existing_hook_and_no_data(self):
        hook = self.root / ".git/hooks/pre-commit"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("existing")
        self.assertNotEqual(
            self.run_cmd(*self.cli, "install", check=False).returncode, 0
        )
        self.assertEqual(hook.read_text(), "existing")
        self.run_cmd(*self.cli, "generate")
        self.assertFalse(self.card.exists())

    def test_init_and_uninstall(self):
        self.log("sessions/a.jsonl", "abc", 100)
        readme = self.root / "README.md"
        readme.write_bytes(b"# Example\r\n")
        for _ in range(2):
            self.run_cmd(*self.cli, "init")
        self.assertEqual(readme.read_bytes(), b"# Example\r\n")
        self.assertIn(b"100 tokens", self.run_cmd(*self.cli, "stats").stdout)
        self.run_cmd(*self.cli, "uninstall")
        self.assertFalse((self.root / ".git/hooks/pre-commit").exists())
        self.assertTrue(self.card.exists())
