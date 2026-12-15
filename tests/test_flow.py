import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from skills.axe import axe

CLI = Path(axe.__file__).resolve()


class Flow(unittest.TestCase):
    def setUp(self):
        project = tempfile.TemporaryDirectory()
        self.addCleanup(project.cleanup)
        self.root = Path(project.name)
        self.state = self.root / ".axe/state.json"

    def cli(self, *args, ok=True):
        proc = subprocess.run([sys.executable, CLI, *args], cwd=self.root, text=True, capture_output=True)
        self.assertEqual(proc.returncode == 0, ok, proc.stdout + proc.stderr)
        return proc.stdout + proc.stderr

    def start(self, *options):
        self.assertIn("New project", self.cli("init", "--idea", "A counter", *options))
        self.cli("phase", "bad", "bad", ok=False)
        self.cli("approve")
        self.cli("phase", "Count", "Full suite")
        self.cli("task", "Add", "1+1=2")

    def check(self):
        return self.cli("check", "--", sys.executable, "-c", "assert 1+1==2").split("Ticket ")[1].split()[0]

    def test_repair_resume(self):
        self.start("--mode", "auto")
        self.cli("note", "Keep integers")
        for i in range(3):
            token = self.check()
            self.cli("review", token, "fix", f"Problem {i}")
            self.cli("review", token, "fix", "duplicate", ok=False)
        status = self.cli("status")
        for term in ("Blocked", "Keep integers", "Problem 2"):
            self.assertIn(term, status)
        self.cli("check", "true", ok=False)
        self.cli("unblock", "Use new test data")
        self.cli("review", self.check(), "accept", "Good")
        self.assertIn("Complete.", self.cli("review", self.check(), "accept", "Integrated"))

    def test_handoffs(self):
        self.start("--mode", "task", "--reviewer", "cross", "--limit", "1")
        self.cli("task", "Subtract", "2-1=1")
        self.cli("phase", "Print", "CLI")
        self.cli("task", "Display", "Show result")
        ticket = self.check()
        self.assertIn("cross review", self.cli("status"))
        self.assertIn("Blocked", self.cli("review", ticket, "fix", "Missing zero"))
        self.cli("unblock", "Handle zero")
        for _ in range(2):
            self.assertIn("human approval", self.cli("review", self.check(), "accept", "OK"))
            self.cli("approve")
        self.assertIn("Integration", self.cli("status"))
        self.cli("check", "--", sys.executable, "-c", "exit(1)", ok=False)
        self.assertIn("exit 1", self.cli("status"))
        self.cli("review", ticket, "accept", "bad", ok=False)
        self.assertIn("Display", self.cli("review", self.check(), "accept", "OK"))

    def test_stale_and_phase_gate(self):
        self.start("--reviewer", "self")
        ticket = self.check()
        (self.root / "new").write_text("change")
        self.cli("review", ticket, "accept", "bad", ok=False)
        fresh = self.check()
        self.cli("review", ticket, "accept", "bad", ok=False)
        self.cli("review", fresh, "accept", "OK")
        self.cli("review", self.check(), "accept", "OK")
        (self.root / "new").unlink()
        self.cli("approve", ok=False)
        self.cli("review", self.check(), "accept", "OK")
        self.assertIn("Complete.", self.cli("approve"))

    def test_scope_and_corruption(self):
        source = self.root / "brief"
        source.write_text("Save")
        self.assertIn("Existing", self.cli("init", "--prd", "brief"))
        self.cli("approve")
        self.cli("phase", "Save", "Read it")
        (self.root / ".axe/PRD.md").write_text("Load")
        self.assertEqual(source.read_text(), "Save")
        self.cli("task", "x", "y", ok=False)
        self.cli("approve", ok=False)
        self.cli("approve", "--replan")
        self.assertTrue(json.loads(self.state.read_text())["archives"])
        for damaged in ("{", '{"version": 7}', '[]'):
            self.state.write_text(damaged)
            self.cli("note", "x", ok=False)
            self.assertEqual(self.state.read_text(), damaged)

    def test_legacy_resume(self):
        self.start()
        ticket = self.check()
        legacy = self.root / ".harness"
        self.state.parent.rename(legacy)
        self.assertIn(ticket, self.cli("status"))
        self.cli("review", ticket, "accept", "OK")
        self.assertFalse(self.state.parent.exists())
        original = (legacy / "state.json").read_bytes()
        self.state.parent.mkdir()
        self.assertIn("Both .axe and .harness", self.cli("note", "ambiguous", ok=False))
        self.assertEqual(original, (legacy / "state.json").read_bytes())

    def test_interrupted_save(self):
        self.start()
        original = self.state.read_bytes()
        with patch.object(axe, "ROOT", self.state.parent), patch.object(axe, "STATE", self.state):
            with patch("os.replace", side_effect=OSError("interrupted")), self.assertRaises(OSError):
                axe.save({}, original)
            with self.assertRaises(ValueError):
                axe.save({}, b"stale")
        self.assertEqual(original, self.state.read_bytes())
