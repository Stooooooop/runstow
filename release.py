"""Package explicit public files into a fresh release directory. Run build.py first."""

import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
VERSION = json.loads((ROOT / "plugin.json").read_text())["version"]
SKILL = ("SKILL.md", "agents/openai.yaml", "scripts/runstow.py", "assets/icon.png")


def archive(path, files):
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as z:
        for source, name in files:
            z.write(ROOT / source, name)
    with ZipFile(path) as z:
        if z.testzip() is not None:
            raise RuntimeError(f"Failed ZIP integrity check for {path.name}")


def package(directory):
    output = directory.resolve()
    output.mkdir(mode=0o700)
    for name in ("runstow.py", "RunStow.html"):
        (output / name).write_bytes((ROOT / name).read_bytes())
    archive(
        output / f"runstow-skill-{VERSION}.zip",
        [(f"skills/runstow/{p}", f"runstow/{p}") for p in SKILL] + [("LICENSE", "runstow/LICENSE")],
    )
    plugin = [
        "LICENSE",
        "README.md",
        "README.zh-CN.md",
        "SECURITY.md",
        "plugin.json",
        ".claude-plugin/plugin.json",
        ".claude-plugin/icon.png",
    ] + [f"skills/runstow/{p}" for p in SKILL]
    archive(output / f"runstow-plugin-{VERSION}.zip", [(p, p) for p in plugin])
    subprocess.run(
        [sys.executable, "-m", "pip", "wheel", "--no-deps", "--wheel-dir", str(output), "."],
        cwd=ROOT,
        check=True,
    )
    wheel = output / f"runstow-{VERSION}-py3-none-any.whl"
    with ZipFile(wheel) as z:
        if z.read("runstow.py") != (ROOT / "runstow.py").read_bytes():
            raise RuntimeError("The wheel does not contain the expected CLI")
    files = sorted(output.iterdir())
    if len(files) != 5:
        raise RuntimeError("Unexpected release files")
    (output / "SHA256SUMS.txt").write_text(
        "".join(f"{sha256(f.read_bytes()).hexdigest()}  {f.name}\n" for f in files)
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python3 release.py NEW_DIRECTORY")
    package(Path(sys.argv[1]))
