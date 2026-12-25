from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

MAP = Path(__file__).resolve().parents[1] / "skills/axe/code_map.py"


class CodeMap(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def write(self, name, source):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source)

    def query(self, target):
        return subprocess.check_output([sys.executable, "-I", "-B", MAP, "--", target],
                                       cwd=self.root, text=True)

    def test_large_module_keeps_its_direct_test_visible(self):
        for i in range(45):
            self.write(f"part{i}.ts", "")
        self.write("main.ts", "".join(f"import './part{i}'\n" for i in range(45)))
        self.write("main.test.ts", "import './main'")
        result = self.query("main.ts")
        self.assertIn("main.test.ts:1 -> main.ts", result)
        self.assertIn("truncated", result)
        self.assertEqual(result.count(" -> "), 40)

    def test_direct_tests_come_before_many_importers(self):
        self.write("main.ts", "")
        for i in range(43):
            self.write(f"app{i}.ts", "import './main'")
        self.write("tests/main.ts", "import '../main'")
        self.write("z.spec.tsx", "import './main'")
        self.write("z.test.js", "require('./main')")
        result = self.query("main.ts")
        for name in ("tests/main.ts", "z.spec.tsx", "z.test.js"):
            self.assertIn(f"{name}:1 -> main.ts", result)
        self.assertEqual(result.count(" -> "), 40)
        self.assertIn("truncated", result)

    def test_skipped_target_is_explicit_and_keeps_known_importers(self):
        self.write("app.py", "import main")
        for source in ("def broken(", " " * 1_000_001):
            self.write("main.py", source)
            result = self.query("main.py")
            self.assertIn("Target skipped", result)
            self.assertIn("app.py:1 -> main.py", result)

    def test_python_map_reads_current_files_without_running_them(self):
        self.write("pkg/greet.py", "from .text import clean\nraise RuntimeError()")
        self.write("pkg/text.py", "def clean(s): return s.strip()")
        self.write("app.py", "from pkg import greet")
        self.write("tests/test_app.py", "import app")
        self.write(".axe/ignored.py", "import pkg.greet")
        (self.root / "link.py").symlink_to("app.py")
        before = set(self.root.rglob("*"))
        result = self.query("pkg/greet.py")
        self.assertIn("pkg/greet.py:1 -> pkg/text.py", result)
        self.assertIn("app.py:1 -> pkg/greet.py", result)
        self.assertIn("tests/test_app.py:1 -> app.py", result)
        self.assertNotIn("ignored.py", result)
        self.assertNotIn("link.py", result)
        self.assertEqual(before, set(self.root.rglob("*")))
        self.write("app.py", "")
        self.assertNotIn("app.py", self.query("pkg/greet.py"))

    def test_typescript_barrel_cycle_and_tests(self):
        self.write("lib/greet.ts", "import '../ui'")
        self.write("lib/index.ts", "export { greet } from './greet.js'")
        self.write("ui.tsx", "import {\n greet\n} from './lib'")
        self.write("ui.test.cjs", "const ui = require('./ui')")
        self.write("node_modules/vendor/index.js", "import '../../lib/greet'")
        result = self.query("lib/greet.ts")
        self.assertEqual(result.count("lib/index.ts:1 -> lib/greet.ts"), 1)
        self.assertIn("ui.tsx:3 -> lib/index.ts", result)
        self.assertIn("ui.test.cjs:1 -> ui.tsx", result)
        self.assertNotIn("vendor", result)
