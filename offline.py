"""Bundle the current Court Lab snapshot and local assets for offline review."""
from pathlib import Path
import base64
import json
import re

root = Path("site")


def read(name):
    return (root / name).read_text(encoding="utf-8")


def uri(path, mime):
    return f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode()


payload = {p.name: json.loads(read(p.name)) for p in root.glob("*.json")}
logos = {p.stem: uri(p, "image/png") for p in (root / "logos").glob("*.png")}
css = read("style.css")
for font in (root / "fonts").glob("*.ttf"):
    css = css.replace("fonts/" + font.name, uri(font, "font/ttf"))
js = (
    "const snapshot="
    + json.dumps(payload).replace("<", r"\u003c")
    + ";window.offlineLogos="
    + json.dumps(logos)
    + ";function localSnapshot(key){return {json:()=>snapshot[key]}}\n"
    + read("app.js").replace("fetch(", "localSnapshot(")
)
page = read("index.html").replace("logo.svg", uri(root / "logo.svg", "image/svg+xml"))
page = re.sub('<link [^>]*style.css[^>]*>', lambda _: "<style>" + css + "</style>", page)
page = page.replace('<script src="app.js"></script>', "<script>" + js + "</script>")
assert "const snapshot=" in page and "<style>" in page
Path("Court-Lab.html").write_text(page, encoding="utf-8")
