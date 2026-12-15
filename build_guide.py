"""Package the chat skills and produce an offline copy of the guide."""
import base64
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

site = Path(__file__).resolve().parent / "site" / "dist"
root = site.parents[1]
archive = site / "axe.zip"
with ZipFile(archive, "w", ZIP_DEFLATED) as package:
    for skill in ("axe", "axe-status", "axe-new", "axe-plan",
                  "axe-build", "axe-quick", "axe-review"):
        package.write(root / skill / "SKILL.md", f"{skill}/SKILL.md")
    for name in ("axe/axe.py", "README.md"):
        package.write(root / name, name)

html = (site / "index.html").read_text()
mark = base64.b64encode((site / "axe-logo.svg").read_bytes()).decode()
html = html.replace('"axe-logo.svg"', f'"data:image/svg+xml;base64,{mark}"')
css = (site / "style.css").read_text()
html = html.replace('<link rel="stylesheet" href="style.css">', f"<style>{css}</style>")
scripts = []
for name in ("mascot.js", "world.js", "guide.js"):
    html = html.replace(f'<script defer src="{name}"></script>', "")
    scripts.append((site / name).read_text())
html = html.replace("</body>", "<script>\n" + "\n".join(scripts) + "\n</script></body>")
data = base64.b64encode(archive.read_bytes()).decode()
html = html.replace('download href="axe.zip"', f'download="axe.zip" href="data:application/zip;base64,{data}"')
assert html.count("data:application/zip;base64,") == 2 and '<script defer' not in html
(root / "AXE.html").write_text(html)
