"""Bundle the exact site snapshot for offline review."""

from pathlib import Path
import json, base64

root = Path("site")


def read(name):
    return (root / name).read_text(encoding="utf-8")


payload = {p.name: json.loads(read(p.name)) for p in root.glob("*.json")}
svg = (
    "data:image/svg+xml;base64,"
    + base64.b64encode((root / "court.svg").read_bytes()).decode()
)
css = read("style.css").replace("court.svg", svg)
js = read("app.js").replace("fetch(", "localSnapshot(")
js = (
    "const snapshot="
    + json.dumps(payload).replace("<", r"\u003c")
    + ";function localSnapshot(key){return {json:()=>snapshot[key]}}\n"
    + js
)
import re

page = re.sub(
    "<link [^>]*style.css[^>]*>",
    lambda m: "<style>" + css + "</style>",
    read("index.html"),
)
page = page.replace('<script src="app.js"></script>', "<script>" + js + "</script>")
assert "const snapshot=" in page and "<style>" in page
Path("Court-Lab.html").write_text(page, encoding="utf-8")
