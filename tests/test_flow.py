import json
import os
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

    def start(self, *options, estimate=()):
        self.assertIn("New project", self.cli("init", "--idea", "A counter", *options))
        self.cli("phase", "bad", "bad", ok=False)
        self.cli("approve")
        self.cli("phase", "Count", "Full suite")
        self.cli("task", "Add", "1+1=2", *estimate)

    def check(self, assertion="assert 1+1==2"):
        return self.cli("check", "--", sys.executable, "-c", assertion).split("Ticket ")[1].split()[0]

    def test_unsupported_python_reports_version_before_reading_records(self):
        with patch.object(sys, "version_info", (3, 10)), patch.object(sys, "argv", ["axe.py", "status"]):
            with self.assertRaisesRegex(SystemExit, r"Python 3\.11\+"):
                axe.main()

    def test_task_recap(self):
        self.start("--mode", "task", estimate=("--difficulty", "Easy", "--reason", "one function"))
        self.cli("task", "Subtract", "2-1=1", "--difficulty", "Medium", "--reason", "CLI and parser")
        self.assertIn("Medium (CLI and parser)", self.cli("status", "--all"))
        tasks = self.state.with_name("TASKS.md")
        self.cli("check", "--difficulty", "Hard", "--reason", "migration", "--", sys.executable, "-c", "exit(1)", ok=False)
        self.assertIn("Easy (one function) → Hard (migration)", self.cli("status"))
        self.cli("review", self.check(), "accept", "Old verdict")
        self.assertNotIn("Last verified", self.cli("status"))
        self.assertNotIn("Old verdict", tasks.read_text(encoding="utf-8"))
        (self.root / "add.py").write_text("def add(a,b): return a+b")
        self.cli("approve", ok=False)
        self.assertIn("files changed", self.cli("status"))
        self.cli("review", self.check(), "accept", "add.py handles sums\n## Pending")
        self.cli("approve")
        status = self.cli("status")
        verified, pending = tasks.read_text(encoding="utf-8").split("\n## Pending\n")
        for report in (status, verified):
            for term in ("Hard (migration)", "add.py handles sums ## Pending", "Passed: 1+1=2", "Human approval"):
                self.assertIn(term, report)
            self.assertNotIn("assert 1+1==2", report)
            self.assertNotIn("Old verdict", report)
            self.assertNotIn("exit 1", report)
        self.assertIn("Task: Subtract — Medium", status)
        self.assertIn("Subtract", pending)
        self.assertNotIn("Subtract", verified)
        self.cli("review", self.check("assert 2-1==1"), "accept", "Subtraction works")
        self.cli("approve")
        status = self.cli("status")
        self.assertIn("Last verified task: Subtract", status)
        self.assertIn("Integration", status)
        self.assertNotIn("add.py", status)
        self.assertIn("add.py", tasks.read_text(encoding="utf-8"))
        self.state.with_name("PRD.md").write_text("New plan")
        self.cli("approve", "--replan")
        self.assertNotIn("add.py", tasks.read_text(encoding="utf-8"))
        self.assertNotIn("Last verified", self.cli("status"))

    def test_verified_guidance_and_decision_trail(self):
        self.start("--mode", "task")
        tasks = self.state.with_name("TASKS.md")
        ticket = self.check()
        guide = "Start with make dev. Run make test and expect two passes."
        decision = "Keep integers for exact sums. See test_add.py:8."
        for args in (("fix", "--verify", guide), ("accept", "--decision", "x" * 241),
                     ("accept", "--verify", "two\nlines")):
            self.cli("review", ticket, args[0], "Review", *args[1:], ok=False)
        self.cli("review", ticket, "accept", "OK", "--verify", "Stale", "--decision", "Obsolete")
        self.assertNotIn("Stale", self.cli("status"))
        self.assertNotIn("Obsolete", tasks.read_text())
        (self.root / "sum.py").write_text("total = 2")
        self.cli("approve", ok=False)
        self.cli("review", self.check(), "accept", "OK", "--verify", guide, "--decision", decision)
        self.cli("approve")
        self.assertIn(guide, self.cli("status"))
        self.assertNotIn(decision, self.cli("status"))
        self.cli("note", "Private working note")
        trail = tasks.read_text()
        self.assertIn(decision, trail)
        for hidden in ("Obsolete", "Private working note", "assert 1+1", guide):
            self.assertNotIn(hidden, trail)
        self.cli("review", self.check(), "accept", "Integrated", "--verify", "Run make ci")
        status = self.cli("status")
        self.assertIn("Run make ci", status)
        self.assertNotIn(guide, status)
        self.assertEqual(tasks.read_text().count(decision), 1)

    def test_bad_estimate_or_interrupted_check(self):
        self.start(estimate=("--difficulty", "Medium", "--reason", "two areas"))
        original = self.state.read_bytes()
        for level, reason in (("Unknown", "invalid"), ("Hard", " "), ("Easy", "less"), ("Medium", "same")):
            self.cli("check", "--difficulty", level, "--reason", reason, "--", sys.executable, "-c", "pass", ok=False)
        self.cli("task", "Next", "works", "--difficulty", "Easy", ok=False)
        self.cli("check", "--difficulty", "Hard", "--reason", "migration", "--", "./missing", ok=False)
        self.assertEqual(original, self.state.read_bytes())
        damaged = json.loads(original)
        damaged["work"][0]["estimates"].append(dict(difficulty="Easy", reason="less"))
        self.state.write_text(json.dumps(damaged))
        self.cli("status", ok=False)

    def test_history_and_promotion_on_windows_streams(self):
        self.start(estimate=("--difficulty", "Easy", "--reason", "one area"))
        tasks = self.state.with_name("TASKS.md")
        tasks.write_bytes(tasks.read_bytes().replace(b"\n", b"\r\n"))
        for args in (("check", "--difficulty", "Hard", "--reason", "migration",
                      "--", sys.executable, "-c", "assert 1+1==2"), ("status",)):
            report = subprocess.check_output(
                [sys.executable, CLI, *args], cwd=self.root, encoding="cp1252",
                env={**os.environ, "PYTHONIOENCODING": "cp1252"})
            self.assertIn("Hard (migration)", report)
            self.assertIn("Ticket ", report)
        self.assertIn("Hard (migration)", tasks.read_text(encoding="utf-8"))
        self.assertNotIn(b"\r\n", tasks.read_bytes())

    def test_history_is_optional(self):
        self.start()
        tasks = self.state.with_name("TASKS.md")
        tasks.unlink()
        self.cli("status")
        self.assertFalse(tasks.exists())
        tasks.write_text("My own notes")
        self.assertIn("State saved", self.cli("note", "first"))
        self.assertEqual(tasks.read_text(encoding="utf-8"), "My own notes")
        target = self.root / "notes"
        tasks.rename(target)
        tasks.symlink_to(target)
        self.cli("review", self.check(), "accept", "Verified addition")
        self.assertTrue(tasks.is_symlink())
        self.assertEqual(target.read_text(), "My own notes")
        self.assertIn("Verified addition", self.cli("status"))
        tasks.unlink()
        self.cli("note", "refresh")
        self.assertIn("Verified addition", tasks.read_text(encoding="utf-8"))

    def test_compact_resume_and_unchanged_retry(self):
        self.start()
        self.cli("note", "Keep integers")
        self.cli("note", "Support negatives")
        self.cli("review", self.check(), "fix", "Check the lower bound")
        check = ("--", sys.executable, "-c", "assert open('value').read() == '2'")
        value = self.root / "value"
        value.write_text("1")
        self.cli("check", *check, ok=False)
        before = self.state.read_bytes()
        self.assertIn("--retry", self.cli("check", *check, ok=False))
        self.cli("check", "--retry", " ", *check, ok=False)
        self.assertEqual(self.state.read_bytes(), before)
        retry = ("check", "--retry", "Restored test fixture outside project", *check)
        self.assertIn("exit 1", self.cli(*retry, ok=False))
        self.assertIn("--retry", self.cli(*retry, ok=False))
        compact = self.cli("status")
        full = self.cli("status", "--all")
        self.assertNotIn("Keep integers", compact)
        self.assertIn("Keep integers", full)
        self.assertEqual(compact.count("exit 1"), 1)
        self.assertEqual(full.count("exit 1"), 2)
        self.assertIn("same assumption", compact)
        for term in ("--all", "Support negatives", "Check the lower bound", "Restored test fixture"):
            self.assertIn(term, compact)
        value.write_text("2")
        passed = self.cli("check", *check)
        self.assertIn("fresh review", passed)
        self.assertNotIn("same assumption", passed)

    def test_retry_compares_inputs_when_check_creates_a_file(self):
        self.start()
        check = ("check", "--", sys.executable, "-c",
                 "from pathlib import Path; Path('result').write_text('ok')")
        self.assertIn("Files changed", self.cli(*check, ok=False))
        result = self.root / "result"
        result.unlink()
        self.assertIn("--retry", self.cli(*check, ok=False))
        self.assertFalse(result.exists())
        result.write_text("ok")
        self.assertIn("fresh review", self.cli(*check))

    def test_already_satisfied_still_needs_both_reviews(self):
        self.start("--mode", "auto")
        self.cli("review", self.check(), "accept", "Already satisfied")
        self.assertIn("No checks run", self.cli("status"))
        self.assertIn("All phases passed", self.cli("review", self.check(), "accept", "Verified together"))
        self.assertEqual(list(self.root.iterdir()), [self.state.parent])

    def test_repair_resume(self):
        self.start("--mode", "auto")
        self.cli("note", "Keep integers")
        for i in range(3):
            token = self.check()
            report = self.cli("review", token, "fix", f"Problem {i}")
            self.assertEqual("same assumption" in report, i == 1)
            self.cli("review", token, "fix", "duplicate", ok=False)
        status = self.cli("status")
        for term in ("Blocked", "Keep integers", "Problem 2"):
            self.assertIn(term, status)
        self.cli("check", "--", sys.executable, "-c", "pass", ok=False)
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
        (legacy / "TASKS.md").unlink()
        self.assertIn(ticket, self.cli("status"))
        self.cli("review", ticket, "accept", "OK")
        self.assertIn("Automatic", (legacy / "TASKS.md").read_text())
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
            state = json.loads(original)
            state["decisions"].append("Kept after interrupted history write")
            replace = axe.os.replace

            def interrupt_history(src, dest):
                if dest.name == "TASKS.md":
                    raise OSError("interrupted")
                replace(src, dest)

            with patch("os.replace", interrupt_history), patch("sys.stderr") as stderr:
                axe.save(state, original)
                stderr.write.assert_called()
        self.assertEqual(state, json.loads(self.state.read_bytes()))
