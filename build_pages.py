"""Build the static GitHub Pages app using the same Python core as FastAPI."""

from pathlib import Path
from shutil import copyfile

root = Path(__file__).resolve().parent
target = root / "docs/live"
target.mkdir(exist_ok=True)
for file in [
    *root.glob("static/*"),
    *root.glob("web/*.js"),
    root / "inputs.py",
    root / "agents.py",
    root / "network.py",
    root / "controller.py",
]:
    if file.is_file():
        copyfile(file, target / file.name)
index = target / "index.html"
html = (
    index.read_text(encoding="utf8")
    .replace('href="/', 'href="./')
    .replace('src="/', 'src="./')
)
html = html.replace(
    '<script defer src="./main.js">',
    '<script defer src="./browser.js"></script><script defer src="./main.js">',
)
html = html.replace(
    "<body>",
    """<body>
<div id="boot" style="position:fixed;inset:0;background:#11172f;color:white;z-index:20;display:grid;place-items:center;text-align:center;padding:22px">
  <div><h1>TrustMesh</h1>
    <p id="loadMessage" role="status" style="color:#c0caff;margin:20px 0">Starting Python in your browser…</p>
    <p style="color:#bdc8e5">Your session runs in this tab. The first visit downloads the runtime.</p>
    <p style="margin-top:24px"><a id="retry" hidden href="./" style="color:white;margin-right:20px">Retry</a><a href="../" style="color:#b6bcff">Watch the two-minute demo</a></p>
  </div>
</div>""",
)
index.write_text(html, encoding="utf8")
