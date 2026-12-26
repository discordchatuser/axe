from contextlib import chdir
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

    def ticket(self, assertion="assert 1+1==2"):
        return self.cli("check", "--", sys.executable, "-c", assertion).split("Ticket ")[1].split()[0]

    def check(self, assertion="assert 1+1==2"):
        ticket = self.ticket(assertion)
        expected = assertion.removeprefix("assert ")
        (self.root / ".axe/proof" / ticket / "run.txt").write_text(expected + " is true")
        self.cli("test", ticket, "--evidence", expected, "True", "run.txt")
        return ticket

    def test_runtime_proof_required_through_approval(self):
        self.start("--mode", "task")
        ticket = self.ticket()
        folder = self.root / ".axe/proof" / ticket
        proof = folder / "api.json"
        before = self.state.read_bytes()
        self.accept(ticket, "Missing Tester", ok=False)
        proof.touch()
        (folder / "link").symlink_to(proof)
        long_name = "x" * 230
        (folder / long_name).write_text("data")
        for name in ("missing", "../state.json", str(proof), "api.json", "link", long_name):
            self.cli("test", ticket, "--evidence", "GET", "2", name, ok=False)
        self.assertEqual(before, self.state.read_bytes())
        proof.write_text('{"count":2}')
        self.cli("test", ticket, "--evidence", "GET", "2", "link", ok=False)
        self.cli("test", ticket, "--evidence", "GET", "2", proof.name)
        self.assertIn("api.json", self.cli("status"))
        proof.write_text('{"count":3}')
        self.assertIn("changed proof", self.cli("status"))
        self.accept(ticket, "Changed", ok=False)
        proof.write_text('{"count":2}')
        self.accept(ticket, "Verified")
        proof.unlink()
        self.assertIn("missing or changed proof", self.cli("status"))
        self.cli("approve", "--ticket", ticket, ok=False)
        fresh = self.check()
        self.accept(fresh, "Rechecked")
        self.cli("approve", "--ticket", fresh)
        integration = self.ticket()
        self.accept(integration, "Old proof", ok=False)
        self.cli("test", integration, "--evidence", "GET", "2", f"../{fresh}/run.txt", ok=False)

    def test_tester_and_reviewer_share_retry_limit(self):
        self.start("--limit", "2")
        first = self.ticket()
        self.cli("test", first, "--fail", "Reload lost the save")
        self.accept(first, "Failed", ok=False)
        fresh = self.check()
        self.cli("test", first, "--fail", "Expired", ok=False)
        self.assertIn("Blocked", self.cli("review", fresh, "fix", "Wrong route", "--via", "fresh"))
        self.assertIn("Reload lost the save", self.cli("status"))

    def accept(self, ticket, reason, *options, via="fresh", ok=True):
        return self.cli("review", ticket, "accept", reason, "--via", via,
                        "--evidence", "1+1=2", "Sum was 2", "Addition assertion", *options, ok=ok)

    def test_approval_is_bound_to_scope_or_exact_ticket(self):
        self.start("--mode", "task")
        old = self.check()
        self.accept(old, "First review")
        current = self.check()
        self.assertIn(current, self.accept(current, "Second review"))
        self.assertIn(current, self.cli("status"))
        before = self.state.read_bytes()
        for args in ((), ("--replan",), ("--ticket", old), ("--ticket", current, "--replan")):
            self.cli("approve", *args, ok=False)
            self.assertEqual(before, self.state.read_bytes())
        prd = self.state.with_name("PRD.md")
        original = prd.read_bytes()
        prd.write_text("Different scope")
        self.cli("approve", "--ticket", current, ok=False)
        self.assertEqual(before, self.state.read_bytes())
        prd.write_bytes(original)
        self.assertIn("Integration", self.cli("approve", "--ticket", current))

    def test_approved_prd_survives_replan_exactly(self):
        self.cli("init", "--idea", "Draft")
        prd = self.state.with_name("PRD.md")
        original = "# Brojač\r\n\r\nKeep integers.\r\n"
        prd.write_bytes(original.encode())
        self.cli("approve", "--replan", ok=False)
        self.cli("approve")
        self.cli("phase", "Count", "Full suite")
        prd.write_text("Replacement")
        self.cli("approve", "--replan")
        state = json.loads(self.state.read_bytes())
        self.assertEqual(state["archives"][0]["prd"], original)
        self.assertEqual(state["approved_prd"], "Replacement")
        self.assertEqual(state["work"], [])

    def test_legacy_upgrade_keeps_completed_work_and_rechecks_pending_approval(self):
        self.start()
        self.accept(self.check(), "Legacy task")
        ticket = self.check()
        self.accept(ticket, "Legacy integration")
        old = json.loads(self.state.read_bytes())
        original = old.pop("approved_prd")
        for item in old["work"]:
            verdict = next(e for e in item["history"] if e["result"] == "accept")
            del verdict["via"], verdict["evidence"]
        self.state.write_text(json.dumps(old))
        before = self.state.read_bytes()
        status = self.cli("status")
        self.assertIn("Legacy task", status)
        self.assertIn("Recheck", status)
        self.cli("approve", "--ticket", ticket, ok=False)
        self.assertEqual(self.state.read_bytes(), before)
        current = self.check()
        self.accept(current, "Verified integration")
        self.assertIn("Complete.", self.cli("approve", "--ticket", current))
        state = json.loads(self.state.read_bytes())
        self.assertEqual(state["approved_prd"], original)
        self.assertEqual(state["work"][0], old["work"][0])

    def test_changed_legacy_prd_is_never_archived_as_the_original(self):
        self.start()
        old = json.loads(self.state.read_bytes())
        del old["approved_prd"]
        self.state.write_text(json.dumps(old))
        self.state.with_name("PRD.md").write_text("Different brief")
        self.assertIn("no saved PRD text", self.cli("approve", "--replan"))
        archive = json.loads(self.state.read_bytes())["archives"][0]
        self.assertEqual(archive, dict(scope=old["scope"], prd=None, work=old["work"]))

    def test_corrupt_approval_or_evidence_stops_writes(self):
        self.start()
        self.accept(self.check(), "Accepted")
        original = self.state.read_bytes()
        for key, value in (("approved_prd", "Unapproved"), ("via", "self"), ("evidence", [["partial"]])):
            state = json.loads(original)
            target = state if key == "approved_prd" else state["work"][0]["history"][-2]
            target[key] = value
            damaged = json.dumps(state)
            self.state.write_text(damaged)
            self.cli("note", "Should not be recorded", ok=False)
            self.assertEqual(self.state.read_text(), damaged)

    def test_check_rejects_import_only_and_acceptance_needs_evidence(self):
        self.start("--mode", "auto")
        (self.root / "counter.py").write_text("def add(a, b): return 0")
        for source in ("import counter", "from counter import add", "pass"):
            self.cli("check", "--", sys.executable, "-B", "-c", source, ok=False)
        self.assertIn("exercises the criterion", self.cli("check", "--", "true", ok=False))
        self.assertNotIn("Ticket ", self.cli("status"))
        ticket = self.check()
        before = self.state.read_bytes()
        self.cli("review", ticket, "accept", "OK", "--evidence", "Sum", "2", "Test", ok=False)
        for args in (("--evidence", "1+1=2", "  ", "unit test"),
                     ("--evidence", "1+1=2", "Sum was 2", "x" * 241)):
            self.cli("review", ticket, "accept", "OK", "--via", "fresh", *args, ok=False)
        self.accept(ticket, "OK", via="self", ok=False)
        self.assertEqual(before, self.state.read_bytes())
        self.accept(ticket, "OK", via="handoff")
        full = self.cli("status", "--all")
        for part in ("1+1=2", "Sum was 2", "Addition assertion", "handoff"):
            self.assertIn(part, full)
            self.assertIn(part, self.state.with_name("TASKS.md").read_text())
        self.assertNotIn("Addition assertion", self.cli("status"))

    def test_new_decision_requires_fresh_check_before_review_or_approval(self):
        self.start("--mode", "task")
        first = self.check()
        self.cli("note", "Keep integers")
        self.accept(first, "Stale", ok=False)
        second = self.check()
        self.accept(second, "OK")
        self.cli("note", "Support negative integers")
        self.cli("approve", "--ticket", second, ok=False)
        status = self.cli("status")
        self.assertNotIn(second, status)
        self.assertIn("Recheck and review", status)
        self.assertNotEqual(second, self.check())

    def test_snapshot_reuse_is_local_to_the_command(self):
        self.start("--mode", "auto")
        def run(*args):
            with patch.object(sys, "argv", ["axe.py", *args]), patch("builtins.print"):
                self.assertEqual(axe.main() or 0, 0)
        with chdir(self.root), patch.object(axe, "fingerprint", wraps=axe.fingerprint) as scan:
            for index in range(2):
                run("check", "--", sys.executable, "-c", "assert 1+1==2")
                self.assertEqual(scan.call_count, 2)
                run("status")
                self.assertEqual(scan.call_count, 3)
                ticket = json.loads(self.state.read_bytes())["work"][index]["ticket"]
                (Path(".axe/proof") / ticket / "run.txt").write_text("2")
                run("test", ticket, "--evidence", "Sum", "2", "run.txt")
                self.assertEqual(scan.call_count, 4)
                run("review", ticket, "accept", "OK", "--via", "fresh",
                    "--evidence", "1+1=2", "Sum was 2", "Addition assertion")
                self.assertEqual(scan.call_count, 5)
                scan.reset_mock()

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
        old = self.check()
        self.accept(old, "Old verdict")
        self.assertNotIn("Last verified", self.cli("status"))
        self.assertNotIn("Old verdict", tasks.read_text(encoding="utf-8"))
        (self.root / "add.py").write_text("def add(a,b): return a+b")
        self.cli("approve", "--ticket", old, ok=False)
        self.assertIn("files changed", self.cli("status"))
        ticket = self.check()
        self.accept(ticket, "add.py handles sums\n## Pending")
        self.cli("approve", "--ticket", ticket)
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
        ticket = self.check("assert 2-1==1")
        self.cli("review", ticket, "accept", "Subtraction works", "--via", "fresh",
                 "--evidence", "2-1=1", "Difference was 1", "Subtraction assertion")
        self.cli("approve", "--ticket", ticket)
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
        self.cli("review", ticket, "fix", "Review", "--via", "fresh", "--verify", guide, ok=False)
        for option in (("--decision", "x" * 241), ("--verify", "two\nlines")):
            self.accept(ticket, "Review", *option, ok=False)
        self.accept(ticket, "OK", "--verify", "Stale", "--decision", "Obsolete")
        self.assertNotIn("Stale", self.cli("status"))
        self.assertNotIn("Obsolete", tasks.read_text())
        (self.root / "sum.py").write_text("total = 2")
        self.cli("approve", "--ticket", ticket, ok=False)
        ticket = self.check()
        self.accept(ticket, "OK", "--verify", guide, "--decision", decision)
        self.assertNotIn(decision, self.cli("status", "--all"))
        self.cli("approve", "--ticket", ticket)
        self.assertIn(guide, self.cli("status"))
        self.assertNotIn(decision, self.cli("status"))
        self.assertIn(decision, self.cli("status", "--all"))
        self.cli("note", "Private working note")
        trail = tasks.read_text()
        self.assertIn(decision, trail)
        for hidden in ("Obsolete", "Private working note", "assert 1+1", guide):
            self.assertNotIn(hidden, trail)
        self.accept(self.check(), "Integrated", "--verify", "Run make ci", "--decision", "Use CI for integration")
        full = self.cli("status", "--all")
        self.assertIn("Use CI for integration", full)
        self.assertNotIn("Obsolete", full)
        status = self.cli("status")
        self.assertIn("Run make ci", status)
        self.assertNotIn(guide, status)
        self.assertEqual(tasks.read_text().count(decision), 1)

    def test_bad_estimate_or_interrupted_check(self):
        self.start(estimate=("--difficulty", "Medium", "--reason", "two areas"))
        original = self.state.read_bytes()
        for level, reason in (("Unknown", "invalid"), ("Hard", " "), ("Easy", "less"), ("Medium", "same")):
            self.cli("check", "--difficulty", level, "--reason", reason, "--", sys.executable, "-c", "assert 1+1==2", ok=False)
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
        self.accept(self.check(), "Verified addition")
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
        self.cli("review", self.check(), "fix", "Check the lower bound", "--via", "fresh")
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
        self.assertIn("run Tester", passed)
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
        self.assertIn("run Tester", self.cli(*check))

    def test_already_satisfied_still_needs_both_reviews(self):
        self.start("--mode", "auto")
        self.accept(self.check(), "Already satisfied")
        self.assertIn("No checks run", self.cli("status"))
        self.assertIn("All phases passed", self.accept(self.check(), "Verified together"))
        self.assertEqual(list(self.root.iterdir()), [self.state.parent])

    def test_repair_resume(self):
        self.start("--mode", "auto")
        self.cli("note", "Keep integers")
        for i in range(3):
            token = self.check()
            report = self.cli("review", token, "fix", f"Problem {i}", "--via", "fresh")
            self.assertEqual("same assumption" in report, i == 1)
            self.cli("review", token, "fix", "duplicate", "--via", "fresh", ok=False)
        status = self.cli("status")
        for term in ("Blocked", "Keep integers", "Problem 2"):
            self.assertIn(term, status)
        self.assertIn("Human decision required", self.cli("check", "--", sys.executable, "-c", "assert 1+1==2", ok=False))
        self.cli("unblock", "Use new test data")
        self.accept(self.check(), "Good")
        self.assertIn("Complete.", self.accept(self.check(), "Integrated"))

    def test_handoffs(self):
        self.start("--mode", "task", "--reviewer", "cross", "--limit", "1")
        self.cli("task", "Subtract", "2-1=1")
        self.cli("phase", "Print", "CLI")
        self.cli("task", "Display", "Show result")
        ticket = self.check()
        self.assertIn("cross review", self.cli("status"))
        self.assertIn("Blocked", self.cli("review", ticket, "fix", "Missing zero", "--via", "cross"))
        self.cli("unblock", "Handle zero")
        for _ in range(2):
            fresh = self.check()
            self.assertIn("human approval", self.accept(fresh, "OK", via="cross"))
            self.cli("approve", "--ticket", fresh)
        self.assertIn("Integration", self.cli("status"))
        self.cli("check", "--", sys.executable, "-c", "exit(1)", ok=False)
        self.assertIn("exit 1", self.cli("status"))
        self.accept(ticket, "bad", via="cross", ok=False)
        self.assertIn("Display", self.accept(self.check(), "OK", via="cross"))

    def test_stale_and_phase_gate(self):
        self.start("--reviewer", "self")
        ticket = self.check()
        (self.root / "new").write_text("change")
        self.accept(ticket, "bad", via="self", ok=False)
        fresh = self.check()
        self.accept(ticket, "bad", via="self", ok=False)
        self.accept(fresh, "OK", via="self")
        phase = self.check()
        self.accept(phase, "OK", via="self")
        (self.root / "new").unlink()
        self.cli("approve", "--ticket", phase, ok=False)
        current = self.check()
        self.accept(current, "OK", via="self")
        self.cli("approve", "--ticket", phase, ok=False)
        self.assertIn("Complete.", self.cli("approve", "--ticket", current))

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
        self.accept(ticket, "OK")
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
