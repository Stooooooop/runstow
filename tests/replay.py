"""Two independent, disposable Git drills. No pre-existing checkout is removed."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import runstow as rs


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as src:
        for chunk in iter(lambda: src.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def exercise():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, LC_ALL="C")

    def git(base, *cmd):
        return (
            subprocess.check_output(
                [
                    "git",
                    "-c",
                    "core.hooksPath=/dev/null",
                    "-c",
                    "commit.gpgsign=false",
                    "-C",
                    str(base),
                    *cmd,
                ],
                env=env,
            )
            .decode()
            .strip()
        )

    with tempfile.TemporaryDirectory(prefix="runstow-benchmark-") as name:
        tmp = Path(name).resolve()
        root = tmp / "main"
        root.mkdir()
        git(root, "init", "-q", "--template=", "-b", "main")
        (root / ".gitignore").write_text("runs/\nbuild/\nnode_modules/\n")
        git(root, "add", ".gitignore")
        git(
            root,
            "-c",
            "user.name=Fixture",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "-qm",
            "fixture",
        )
        data = {"git": git(root, "--version"), "python": sys.version.split()[0], "synthetic": True}
        for case in ["plain", "protected"]:
            wt = tmp / case
            git(root, "worktree", "add", "-q", "-b", case, str(wt))
            for directory in ("runs", "build", "node_modules"):
                (wt / directory).mkdir()
            with (wt / "runs/last.ckpt").open("wb") as handle:
                for i in range(50):
                    handle.write(bytes([i]) * 1048576)
            (wt / "runs/metrics.json").write_bytes(b'{"score":0.85}\n')
            (wt / "build/local-only.txt").write_bytes(b"only local copy")
            (wt / "node_modules/temp.js").write_bytes(b"generated")
            keep = ["runs/last.ckpt", "runs/metrics.json", "build/local-only.txt"]
            original = {p: sha(wt / p) for p in keep}
            sizes = {p: (wt / p).stat().st_size for p in keep}
            log = dict(
                status=git(wt, "status", "--porcelain"),
                ignored=git(wt, "status", "--porcelain", "--ignored").splitlines(),
            )
            assert log["status"] == ""
            if case == "protected":
                start = time.perf_counter()
                report = rs.scan(wt)
                v = rs.pack(report, rs.plan(report), tmp / "snap")
                log.update(
                    count=len(v["files"]),
                    bytes=v["size"],
                    sha256=original,
                    sizes=sizes,
                    cache=v["cacheCount"],
                    copy_and_verify_s=round(time.perf_counter() - start, 3),
                )
                assert log["count"] == 3 and log["cache"] == 1
            assert wt.parent == tmp and wt.name == case
            git(root, "worktree", "remove", str(wt))
            log["original_worktree_exists"] = wt.exists()
            assert not wt.exists()
            if case == "protected":
                start = time.perf_counter()
                rs.restore(tmp / "snap", tmp / "restored")
                restored = {p: sha(tmp / "restored" / p) for p in keep}
                log.update(
                    restored_sha256=restored,
                    restore_s=round(time.perf_counter() - start, 3),
                    identical=sum(
                        restored[p] == value for p, value in original.items()
                    ),
                )
                assert log["identical"] == 3
            data[case] = log
        return data


def web_record(data):
    """Expose synthetic observations, excluding timing and host-specific values."""
    clean = {}
    for case in ("plain", "protected"):
        clean[case] = {
            key: value for key, value in data[case].items() if not key.endswith("_s")
        }
    return "const experiment = " + json.dumps(clean, sort_keys=True, indent=2) + ";\n"


if __name__ == "__main__":
    result = exercise()
    if sys.argv[1:] == ["--web"]:
        sys.stdout.write(web_record(result))
    else:
        print(json.dumps(result, indent=2))
