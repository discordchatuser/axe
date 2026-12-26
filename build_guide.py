"""Produce an offline copy of the guide."""
import base64
from pathlib import Path

site = Path(__file__).resolve().parent / "site" / "dist"
root = site.parents[1]

html = (site / "index.html").read_text()
for name in ("axe-logo.svg", "axe-loop.svg"):
    image = base64.b64encode((site / name).read_bytes()).decode()
    html = html.replace(f'"{name}"', f'"data:image/svg+xml;base64,{image}"')
css = (site / "style.css").read_text()
html = html.replace('<link rel="stylesheet" href="style.css">', f"<style>{css}</style>")
scripts = []
for name in ("mascot.js", "world.js", "guide.js"):
    html = html.replace(f'<script defer src="{name}"></script>', "")
    scripts.append((site / name).read_text())
html = html.replace("</body>", "<script>\n" + "\n".join(scripts) + "\n</script></body>")
assert '<script defer' not in html
(root / "AXE.html").write_text(html)
