"""Show local imports and reverse dependencies for one project file."""
import argparse
import ast
from collections import defaultdict, deque
import os
from pathlib import Path
import re

JS = (".ts", ".tsx", ".js", ".jsx", ".mts", ".cts", ".mjs", ".cjs")
SKIP = {"node_modules", "vendor", "venv", "__pycache__", "dist", "build", "coverage"}
LIMIT = 40
# shortcut: literal relative imports only. Use a language server for aliases or dynamic dispatch.
IMPORT = re.compile(r"""\b(?:from\s*|import\s*\(?\s*|require\s*\(\s*)['"](\.\.?/[^'"\n]+)['"]""")


def is_test(path):
    return (path.stem.startswith("test_") or path.stem.endswith(("_test", ".test", ".spec"))
            or any(part in ("test", "tests", "__tests__") for part in path.parts[:-1]))


def sources(extensions):
    for base, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(".")]
        for name in files:
            path = Path(base) / name
            if (path.suffix in extensions and not name.startswith(".")
                    and not path.is_symlink() and path.is_file()):
                yield path


def python_imports(path, source, files):
    for node in ast.walk(ast.parse(source, filename=str(path))):
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        base = Path()
        if isinstance(node, ast.ImportFrom):
            if node.level:
                if node.level > len(path.parents):
                    continue
                base = path.parents[node.level - 1]
            base /= (node.module or "").replace(".", "/")
        for alias in node.names:
            module = base / alias.name.replace(".", "/")
            candidates = [module]
            if isinstance(node, ast.ImportFrom):
                candidates.append(base)
            if not getattr(node, "level", 0):
                candidates += [Path("src") / p for p in candidates]
            for candidate in candidates:
                if candidate.name and candidate.with_suffix(".py") in files:
                    yield node.lineno, candidate.with_suffix(".py")
                    break
                if candidate / "__init__.py" in files:
                    yield node.lineno, candidate / "__init__.py"
                    break


def js_imports(path, source, files):
    for number, line in enumerate(source.splitlines(), 1):
        if line.lstrip().startswith(("//", "/*", "*")):
            continue
        for match in IMPORT.finditer(line):
            base = Path(os.path.normpath(path.parent / match[1]))
            if base in files:
                yield number, base
                continue
            if base.suffix in (".js", ".jsx", ".mjs", ".cjs"):
                base = base.with_suffix("")
            candidates = (Path(str(p) + ext) for p in (base, base / "index") for ext in JS)
            target = next((p for p in candidates if p in files), None)
            if target:
                yield number, target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    target = parser.parse_args().file
    python = target.suffix == ".py"
    files = set(sources((".py",) if python else JS))
    if target not in files:
        parser.error("Use a project-relative Python, JavaScript or TypeScript source path.")
    imports = python_imports if python else js_imports
    incoming = defaultdict(dict)
    outgoing = {}
    skipped = set()
    for path in sorted(files):
        try:
            if path.stat().st_size > 1_000_000:
                skipped.add(path)
                continue
            for line, dependency in imports(path, path.read_text(encoding="utf-8-sig"), files):
                if dependency != path:
                    incoming[dependency].setdefault(path, line)
                    if path == target:
                        outgoing.setdefault(dependency, line)
        except (OSError, UnicodeError, SyntaxError, RecursionError):
            skipped.add(path)

    print(f"Import hints for {target} ({len(skipped)} files skipped). Verify references in source.")
    if target in skipped:
        print("Target skipped. Its own imports are unknown. Check size, encoding and syntax.")
    edges = []
    queue = deque([target])
    seen = {target}
    while queue and len(edges) <= LIMIT:
        dependency = queue.popleft()
        importers = incoming[dependency]
        for path in sorted(importers, key=is_test, reverse=True):
            if path not in seen:
                seen.add(path)
                queue.append(path)
                edges.append(f"{path}:{importers[path]} -> {dependency}")
        if dependency == target:
            edges.extend(f"{target}:{line} -> {dep}" for dep, line in outgoing.items())
    for edge in edges[:LIMIT]:
        print(edge)
    if len(edges) > LIMIT:
        print("Map truncated. Search references for additional links.")


if __name__ == "__main__":
    main()
