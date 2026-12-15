import base64
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site/dist"


class Guide(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.skills = Path(temp.name) / "installed skills"
        self.project = Path(temp.name) / "new project"
        self.project.mkdir()
        with ZipFile(SITE / "axe.zip") as package:
            package.extractall(self.skills)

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

    def test_bundle(self):
        guide = (ROOT / "AXE.html").read_text()
        archive = SITE / "axe.zip"
        downloads = re.findall(r'href="data:application/zip;base64,([^"]+)"', guide)
        self.assertEqual(downloads, [base64.b64encode(archive.read_bytes()).decode()] * 2)
        mark = base64.b64encode((SITE / "axe-logo.svg").read_bytes()).decode()
        self.assertEqual(guide.count("data:image/svg+xml;base64," + mark), 2)
        self.assertIn("axeMascot.draw(", guide)
        for name in ("style.css", "mascot.js", "world.js", "guide.js"):
            self.assertIn((SITE / name).read_text(), guide)
        skills = {"axe", "axe-status", "axe-quick", "axe-review",
                  "axe-new", "axe-plan", "axe-build"}
        for text in (guide, (ROOT / "README.md").read_text()):
            self.assertEqual(set(re.findall(r"\$(axe[\w-]*)", text)), skills)
        with ZipFile(archive) as package:
            paths = ["axe/axe.py", "README.md"] + [f"{s}/SKILL.md" for s in skills]
            self.assertCountEqual(package.namelist(), paths)
            for path in paths:
                self.assertEqual(package.read(path), (ROOT / path).read_bytes())
            for skill in skills:
                manifest = package.read(f"{skill}/SKILL.md").decode()
                self.assertTrue(manifest.startswith(f"---\nname: {skill}\ndescription: "))
                if skill != "axe":
                    self.assertIn("../axe/SKILL.md", manifest)

    def test_chat_prompts(self):
        source = (SITE / "guide.js").read_text()
        prompts = re.findall(r'^`([^`]+)`,', source, re.M)
        self.assertEqual(len(prompts), 6)
        self.assertIn("Install AXE", prompts[0])
        self.assertIn("site/dist/axe.zip", prompts[0])
        self.assertIn("discordchatuser/axe", prompts[0])
        self.assertIn(prompts[0], (ROOT / "README.md").read_text())
        self.assertEqual([p.split()[0] for p in prompts[1:]],
                         ["$axe-new", "$axe-plan",
                          "$axe-build", "I", "$axe-status"])
        self.assertNotRegex(source, r"axe\.py|mkdir |unzip |h (check|init|review) |Copy commands")

    def test_walkthrough(self):
        run = self.run_helper
        run("init", "--idea", "Greet Ada or use friend for an empty name")
        run("approve")
        run("phase", "Greet everyone", "Both greetings work together")
        run("task", "Write greet", "Greet Ada")
        code = self.project / "hello.py"
        code.write_text('def greet(name): return f"Hello, {name}!"\n')

        def check(assertion):
            result = run("check", "--", sys.executable, "-B", "-c",
                         "from hello import greet; " + assertion)
            return result.split("Ticket ")[1].split()[0]

        named = 'assert greet("Ada") == "Hello, Ada!"'
        first = check(named)
        self.assertIn("fix Empty input", run("review", first, "fix", "Empty input lacks a fallback"))
        code.write_text("""def greet(name): return f"Hello, {name or 'friend'}!"\n""")
        repaired = check(named + '; assert greet("") == "Hello, friend!"')
        self.assertNotEqual(first, repaired)
        self.assertIn("Integration", run("review", repaired, "accept", "Both greetings match"))
        combined = check('assert list(map(greet, ["Ada", ""])) == ["Hello, Ada!", "Hello, friend!"]')
        self.assertIn("human approval", run("review", combined, "accept", "Both outputs together"))
        run("approve")
        self.assertIn("All phases passed integration review.", run("status"))
        state = json.loads((self.project / ".axe/state.json").read_text())
        self.assertEqual([e["result"] for e in state["work"][0]["history"]],
                         ["pass", "fix", "pass", "accept", "approved"])
