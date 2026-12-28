"""Build the single-file viewer from trusted source and an isolated fixture."""

import json
import tempfile
from pathlib import Path

import runstow as rs

here = Path(__file__).resolve().parent
ui = here / "ui"
with tempfile.TemporaryDirectory() as td:
    x = rs.demo(td)
x.update(
    root="example/atlas-eval",
    trees=[],
    head="a71c9d5",
    tag="example",
    inventory="example",
    created="example",
)
for i, r in enumerate(x["rows"]):
    if r["token"]:
        r["token"] = rs.digest(str(i).encode())
s = (ui / "template.html").read_text()
s = (
    s.replace("/*STYLE*/", (ui / "style.css").read_text())
    .replace("/*SAMPLE*/", json.dumps(x).replace("<", r"\u003c"))
    .replace("/*SCRIPT*/", (ui / "app.js").read_text())
)
(here / "RunStow.html").write_text(s, encoding="utf-8")
(here / "docs").mkdir(exist_ok=True)
(here / "docs" / "index.html").write_text(s, encoding="utf-8")
(here / "skills" / "runstow" / "scripts" / "runstow.py").write_bytes(
    (here / "runstow.py").read_bytes()
)
