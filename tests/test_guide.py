import base64
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site/dist"


class Guide(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.skills = ROOT / "skills"
        self.project = Path(temp.name) / "new project"
        self.project.mkdir()

    def run_helper(self, *args):
        return subprocess.check_output(
            [sys.executable, self.skills / "axe/axe.py", *args],
            cwd=self.project, text=True)

    def test_progress(self):
        skill = self.skills / "axe-status/SKILL.md"
        self.assertTrue(skill.is_file(), "Missing packaged progress skill")
        self.assertIn("../axe/SKILL.md", skill.read_text())
        self.run_helper("init", "--idea", "A greeting")
        self.run_helper("note", "Use plain text")
        records = self.project / ".axe"
        before = {p: p.read_bytes() for p in records.iterdir()}
        report = self.run_helper("status", "--all")
        self.assertIn("Use plain text", report)
        self.assertIn("inspect .axe/PRD.md and approve", report)
        self.assertEqual({p: p.read_bytes() for p in records.iterdir()}, before)

    def test_guide(self):
        guide = (ROOT / "AXE.html").read_text()
        self.assertNotIn(".zip", guide.lower())
        self.assertNotIn("data:application/zip", guide)
        self.assertFalse((SITE / "axe.zip").exists())
        self.assertIn('href="#install"', guide)
        mark = base64.b64encode((SITE / "axe-logo.svg").read_bytes()).decode()
        self.assertEqual(guide.count("data:image/svg+xml;base64," + mark), 2)
        loop = base64.b64encode((SITE / "axe-loop.svg").read_bytes()).decode()
        self.assertIn('src="axe-loop.svg"', (SITE / "index.html").read_text())
        self.assertIn("](site/dist/axe-loop.svg)", (ROOT / "README.md").read_text())
        self.assertIn('src="data:image/svg+xml;base64,' + loop + '"', guide)
        self.assertIn("axeMascot.draw(", guide)
        for name in ("style.css", "mascot.js", "world.js", "guide.js"):
            self.assertIn((SITE / name).read_text(), guide)
        skills = {"axe", "axe-status", "axe-quick", "axe-review",
                  "axe-new", "axe-plan", "axe-build"}
        for text in (guide, (ROOT / "README.md").read_text()):
            self.assertEqual(set(re.findall(r"\$axe:(axe[\w-]*)", text)), skills)

    def test_plugin(self):
        codex, claude, gemini = [
            json.loads((ROOT / file).read_text()) for file in
            (".codex-plugin/plugin.json", ".claude-plugin/plugin.json", "gemini-extension.json")
        ]
        market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
        self.assertEqual(market["name"], "axe")
        self.assertEqual(market["plugins"][0]["source"], "./")
        self.assertEqual(market["plugins"][0]["name"], "axe")
        for plugin in (codex, claude, gemini):
            self.assertEqual(plugin["name"], "axe")
            self.assertEqual(plugin["version"], codex["version"])
        self.assertEqual(ROOT / codex["skills"], self.skills)
        skills = {p.parent.name for p in self.skills.glob("*/SKILL.md")}
        self.assertEqual(skills, {"axe", "axe-new", "axe-plan", "axe-build",
                                  "axe-quick", "axe-status", "axe-review"})
        for skill in skills:
            manifest = (self.skills / skill / "SKILL.md").read_text()
            self.assertTrue(manifest.startswith(f"---\nname: {skill}\ndescription: "))
            if skill != "axe":
                self.assertIn("../axe/SKILL.md", manifest)

    def test_role_handoffs(self):
        core = self.skills / "axe"
        workflow = (core / "SKILL.md").read_text()
        for section, role in (("Plan", "explorer"), ("Execute", "builder"),
                              ("Test", "tester"), ("Review", "reviewer")):
            step = workflow.split(f"## {section}\n", 1)[1].split("\n## ", 1)[0]
            self.assertIn(f"(roles/{role}.md)", step)
            instructions = (core / "roles" / f"{role}.md").read_text()
            self.assertNotIn("h review", instructions)
            self.assertNotIn("h approve", instructions)
            self.assertNotIn("SKILL.md", instructions)
        explorer = (core / "roles/explorer.md").read_text()
        self.assertIn("(../code_map.py)", explorer)
        self.assertTrue((core / "code_map.py").is_file())
        entry = (self.skills / "axe-review/SKILL.md").read_text()
        self.assertIn("(../axe/roles/reviewer.md)", entry)

    @unittest.skipUnless(shutil.which("node"), "Node.js is needed for the interactive guide test")
    def test_workflow_counter(self):
        subprocess.run(["node", ROOT / "tests/counter.cjs", SITE / "guide.js"], check=True)

    def test_chat_prompts(self):
        source = (SITE / "guide.js").read_text()
        prompts = re.findall(r'^`([^`]+)`,', source, re.M)
        self.assertEqual(len(prompts), 6)
        readme = (ROOT / "README.md").read_text()
        for command in ("codex plugin marketplace add discordchatuser/axe",
                        "codex plugin add axe@axe",
                        "/plugin marketplace add discordchatuser/axe",
                        "/plugin install axe@axe",
                        "gemini extensions install https://github.com/discordchatuser/axe"):
            self.assertIn(command, readme)
            self.assertIn(command, source)
        self.assertTrue(prompts[0].startswith("$axe:axe "))
        self.assertEqual([p.split()[0] for p in prompts[1:]],
                         ["$axe:axe-new", "$axe:axe-plan",
                          "$axe:axe-build", "I", "$axe:axe-status"])
        self.assertNotRegex(source, r"axe\.py|mkdir |unzip |h (check|init|review) |Copy commands")

    def test_walkthrough(self):
        run = self.run_helper
        run("init", "--idea", "Greet Ada or use friend for an empty name")
        run("approve")
        run("phase", "Greet everyone", "Both greetings work together")
        run("task", "Write greet", "Greet Ada and use friend for an empty name")
        code = self.project / "hello.py"
        code.write_text('def greet(name): return f"Hello, {name}!"\n')

        def check_and_test(assertion):
            result = run("check", "--", sys.executable, "-B", "-c",
                         "from hello import greet; " + assertion)
            ticket = result.split("Ticket ")[1].split()[0]
            proof = Path(".axe/proof") / ticket / "greetings.txt"
            output = subprocess.check_output(
                [sys.executable, "-B", "-c", 'from hello import greet; print(greet("Ada")); print(greet(""))'],
                cwd=self.project, text=True)
            (self.project / proof).write_text(output)
            named, empty = output.splitlines()
            self.assertEqual(named, "Hello, Ada!")
            if empty != "Hello, friend!":
                self.assertEqual(empty, "Hello, !")
                report = run("test", ticket, "--fail", f"Empty input returned {empty} See {proof}")
                self.assertIn("Empty input returned Hello, !", report)
            else:
                run("test", ticket, "--evidence", "Greet Ada", named, proof.name,
                    "--evidence", "Greet a friend for empty input", empty, proof.name)
            return ticket

        named_check = 'assert greet("Ada") == "Hello, Ada!"'
        first = check_and_test(named_check)
        code.write_text("""def greet(name): return f"Hello, {name or 'friend'}!"\n""")
        repaired = check_and_test(named_check + '; assert greet("") == "Hello, friend!"')
        self.assertNotEqual(first, repaired)
        self.assertIn("Integration", run("review", repaired, "accept", "Both greetings match",
                                         "--via", "fresh"))
        combined = check_and_test('assert list(map(greet, ["Ada", ""])) == ["Hello, Ada!", "Hello, friend!"]')
        self.assertIn("human approval", run("review", combined, "accept", "Both outputs together",
                                            "--via", "fresh", "--evidence", "Both in order",
                                            "Hello, Ada! then Hello, friend!", "List assertion"))
        run("approve", "--ticket", combined)
        self.assertIn("All phases passed integration review.", run("status"))
        full = run("status", "--all")
        self.assertIn("Hello, !", (self.project / ".axe/proof" / first / "greetings.txt").read_text())
        for ticket in (repaired, combined):
            self.assertIn(str(Path(".axe/proof") / ticket / "greetings.txt"), full)
        self.assertIn("List assertion", full)
        state = json.loads((self.project / ".axe/state.json").read_text())
        self.assertEqual([e["result"] for e in state["work"][0]["history"]],
                         ["pass", "fix", "pass", "accept", "approved"])
