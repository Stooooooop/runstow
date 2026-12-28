#!/usr/bin/env python3
"""RunStow 1.0 • Local artifact snapshots for Git worktrees. Python 3.9+, POSIX."""

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unicodedata
import uuid
from contextlib import contextmanager
from pathlib import Path

VERSION = 1
LIMIT = 80000
MAX_MANIFEST = 96 * 1024 * 1024
CHUNK = 1024 * 1024
DIRECTORY = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
REGULAR = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | os.O_NONBLOCK
PRIORITY = ("weight", "data", "result", "draft")
CATEGORIES = PRIORITY + ("other", "cache", "manual")
WEIGHTS = set(
    "pt pth ckpt onnx safetensors gguf mlmodel mlpackage tflite mar pkl joblib npz h5 hdf5 weights keras pb params msgpack tensor".split()
)
DATA = set(
    "csv tsv parquet arrow feather npy mat avro ndjson jsonl xlsx xls rds fasta tif tiff".split()
)
RESULT = set(
    "png jpg jpeg gif svg webp heic mov mp4 wav m4a webm pdf html ipynb rtf doc docx pptx tex".split()
)
DRAFT = set(
    "md txt py js ts go rs c cc h swift jsx tsx r toml yml yaml sql sh jl scala java kt cpp".split()
)
CACHE_DIRS = set(
    "node_modules .venv venv __pycache__ .mypy_cache .pytest_cache .ruff_cache .next deriveddata .build .gradle .tox .cache .turbo dist build target .parcel-cache vendor .pnpm-store .swiftpm .svelte-kit .yarn site-packages".split()
)
SECRET_DIRS = set(
    ".ssh .gnupg .aws .azure .kube .config .docker .gcloud .credentials secrets .secrets .npm .pki .vault .keychain .codex .claude".split()
)
SECRET_NAMES = re.compile(
    r"(^|[._-])(env(rc)?|secrets?|credentials?|id_(rsa|dsa|ecdsa|ed25519)|keychain|api[_-]?keys?|auth|tokens?|passwords?|oauth|service[_-]?account|kubeconfig|private[_-]?key|netrc|npmrc|pypirc|pgpass|keystore)([._-]|$)",
    re.I,
)
BAD = re.compile(r"[\x00-\x1f\x7f\\\ud800-\udfff\u202a-\u202e\u2066-\u2069]")


class Problem(ValueError):
    pass


def need(ok, msg):
    if not ok:
        raise Problem(msg)


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8") + b"\n"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def valid_path(path):
    return (
        isinstance(path, str)
        and path
        and not BAD.search(path)
        and all(p.casefold() not in {"", ".", "..", ".git"} for p in path.split("/"))
    )


def classify(path):
    parts = path.casefold().split("/")
    name, dirs = parts[-1], set(parts[:-1])
    ext = name.rsplit(".", 1)[-1] if "." in name else ""
    if name == ".runstow-in-progress":
        return "manual", "writing"
    if (
        SECRET_DIRS & dirs
        or any(SECRET_NAMES.search(p) for p in parts)
        or ext
        in {
            "pem",
            "key",
            "p12",
            "pfx",
            "jks",
            "mobileprovision",
            "kdbx",
            "gpg",
            "ovpn",
            "kdb",
            "ppk",
        }
    ):
        return "manual", "sensitive"
    if re.search(
        r"\.(sqlite3?|db|mdb|db3|duckdb)([-.](wal|shm|journal|lock))?$", name
    ) or name.endswith(("-wal", "-shm", "-journal")):
        return "manual", "database"
    if name.endswith((".partial", ".part", ".crdownload", ".download", ".incomplete", ".tmp")):
        return "manual", "writing"
    # Do not let an ignored build directory hide an expensive checkpoint.
    if (
        ext in WEIGHTS
        or name.startswith(("pytorch_model", "model-", "adapter_model"))
        and ext == "bin"
    ):
        if ext == "pth" and "site-packages" in dirs:
            return "cache", "cache"
        return "weight", "model"
    if ext in DATA or name.startswith("events.out.tfevents"):
        return "data", "dataset"
    # Local notes inside build/, dist/ or target/ can be the only copy.
    if dirs & {"build", "target", "dist", ".build", "deriveddata"} and not dirs & {
        "node_modules",
        "site-packages",
        ".venv",
        "vendor",
    }:
        if ext in {"md", "txt", "py", "sh", "sql", "yaml", "toml", "yml"}:
            return "draft", "text"
        if ext in {"pdf", "ipynb", "json", "docx", "pptx", "tex"}:
            return "result", "output"
    if (
        dirs & CACHE_DIRS
        or name in {".ds_store", "thumbs.db"}
        or ext in {"pyc", "pyo", "o", "obj", "dylib", "so", "class"}
    ):
        return "cache", "cache"
    if (
        ext in RESULT
        or ext == "json"
        and (
            dirs & {"outputs", "out", "runs", "results", "checkpoints", "eval", "metrics", "logs"}
            or any(s in name for s in ("result", "metric", "score", "eval"))
        )
    ):
        return "result", "output"
    if ext in DRAFT:
        return "draft", "text"
    return "other", "unknown"


def git(where, *args, accept=(0,), data=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(LC_ALL="C", GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1")
    try:
        proc = subprocess.run(
            [
                "git",
                "--no-optional-locks",
                "-c",
                "core.fsmonitor=false",
                "-c",
                "core.untrackedCache=false",
                "-c",
                "core.hooksPath=/dev/null",
                "-c",
                "core.precomposeUnicode=false",
                "-C",
                str(where),
                *args,
            ],
            input=data,
            capture_output=True,
            timeout=120,
            env=env,
        )
    except FileNotFoundError as exc:
        raise Problem("Git is required. Install Git or the Xcode Command Line Tools.") from exc
    if proc.returncode not in accept or proc.stderr:
        raise Problem(
            proc.stderr.decode("utf8", "replace").strip()[:600]
            or "Cannot inspect this Git worktree."
        )
    return proc.stdout


def repo_root(path):
    base = Path(path).expanduser().resolve(strict=True)
    need(base.is_dir(), "Choose an existing worktree folder.")
    raw = git(base, "rev-parse", "--show-toplevel")
    root = Path(raw.removesuffix(b"\n").decode()).resolve(strict=True)
    need(not BAD.search(str(root)) and root != root.parent, "Unsupported repository path.")
    return root


def worktrees(root):
    trees = []
    for entry in git(root, "worktree", "list", "--porcelain", "-z").split(b"\0\0"):
        items = entry.split(b"\0")
        if not items[0].startswith(b"worktree ") or b"bare" in items:
            continue
        raw = items[0][9:].decode("utf8", "replace")
        if BAD.search(raw):
            continue
        path = Path(raw)
        branch = next(
            (
                v[7:].decode("utf8", "replace").removeprefix("refs/heads/")
                for v in items
                if v.startswith(b"branch ")
            ),
            None,
        )
        trees.append(
            dict(
                path=str(path),
                branch=branch or "HEAD",
                current=str(root) == str(path),
                locked=any(v.startswith(b"locked") for v in items),
            )
        )
    return trees


def identity(st):
    return [st.st_dev, st.st_ino]


def stamp(st):
    return identity(st) + [st.st_size, st.st_mtime_ns, st.st_ctime_ns]


def fingerprint(st, kind, source):
    return digest(encode([stamp(st), kind, source]))


def meta(root):
    head = git(root, "rev-parse", "--verify", "--quiet", "HEAD", accept=(0, 1)).strip().decode()
    branch = (
        git(root, "symbolic-ref", "--short", "-q", "HEAD", accept=(0, 1)).decode().rstrip("\n")
        or "HEAD"
    )
    index = git(root, "ls-files", "--stage", "-z")
    tag = digest(encode([str(root), identity(root.stat()), head, branch, digest(index)]))
    return head, branch, index, tag


@contextmanager
def opened_dir(path):
    fd = os.open(path, DIRECTORY)
    try:
        yield fd
    finally:
        os.close(fd)


def scan(path, include_cache=False):
    """Only enumerate names/stat and ask Git which local paths it ignores."""
    need(
        os.name == "posix" and os.scandir in os.supports_fd and hasattr(os, "O_NOFOLLOW"),
        "Use macOS or Linux with Python 3.9+.",
    )
    root = repo_root(path)
    head, branch, idx, tag = meta(root)
    tracked = set()
    rows = []
    counts = {k: dict(n=0, size=0) for k in CATEGORIES}
    pending = {}

    def note(rel, reason):
        need(len(rows) < LIMIT, "Too many review items. Split this project before scanning.")
        counts["manual"]["n"] += 1
        rows.append(dict(path=rel, kind="manual", reason=reason, source="skip", size=0, token=""))

    def key(s):
        return unicodedata.normalize("NFC", s) if sys.platform == "darwin" else s

    for line in idx.split(b"\0"):
        if not line:
            continue
        mode, p = line.split(b"\t", 1)
        name = p.decode("utf8")
        tracked.add(key(name))
        if mode.startswith(b"160000 "):
            note(name, "nested")
        elif not mode.endswith(b" 0"):
            note(name, "conflict")

    def flush():
        if not pending:
            return
        names = [s.encode() for s in pending]
        payload = b"\0".join(names) + b"\0"
        ignored = set(
            git(
                root, "check-ignore", "--stdin", "--no-index", "-z", accept=(0, 1), data=payload
            ).split(b"\0")
        )
        for rel, raw in zip(pending, names):
            st = pending[rel]
            kind, reason = classify(rel)
            if kind == "cache" and include_cache:
                kind = "other"
            source = "ignored" if raw in ignored else "untracked"
            size = st.st_size
            counts[kind]["n"] += 1
            counts[kind]["size"] += size
            if kind == "cache":
                continue
            need(
                len(rows) < LIMIT,
                "More than 80,000 review items. Narrow this worktree before scanning.",
            )
            rows.append(
                dict(
                    path=rel,
                    kind=kind,
                    reason=reason,
                    source=source,
                    size=size,
                    token="" if kind == "manual" else fingerprint(st, kind, source),
                )
            )
        pending.clear()

    def walk(fd, prefix, dev):
        with os.scandir(fd) as stream:
            entries = list(stream)
        if prefix:
            names = {p.name.casefold() for p in entries}
            if ".git" in names or {"head", "objects", "refs"}.issubset(names):
                note(prefix, "nested")
                return
        for item in entries:
            name = item.name
            if name == ".git":
                continue
            rel = prefix + "/" + name if prefix else name
            if key(rel) in tracked:
                continue
            if not valid_path(rel):
                note(ascii(rel), "name")
                continue
            st = item.stat(follow_symlinks=False)
            if stat.S_ISLNK(st.st_mode):
                note(rel, "link")
            elif st.st_dev != dev:
                note(rel, "mount")
            elif stat.S_ISDIR(st.st_mode):
                if len(rel.split("/")) >= 120 or name.casefold() in SECRET_DIRS - {
                    ".claude",
                    ".codex",
                }:
                    note(rel, "sensitive" if name.casefold() in SECRET_DIRS else "deep")
                    continue
                sub = os.open(name, DIRECTORY, dir_fd=fd)
                try:
                    need(identity(os.fstat(sub)) == identity(st), "Directory changed. Scan again.")
                    walk(sub, rel, dev)
                finally:
                    os.close(sub)
            elif stat.S_ISREG(st.st_mode):
                pending[rel] = st
                if len(pending) >= 4096:
                    flush()
            else:
                note(rel, "special")

    with opened_dir(root) as fd:
        walk(fd, "", os.fstat(fd).st_dev)
    flush()
    need(meta(root)[-1] == tag, "Git state changed. Pause the agent and scan again.")
    rows.sort(key=lambda a: (CATEGORIES.index(a["kind"]), -a["size"], a["path"]))
    # Include the whole review list, not just the checked boxes. New artifacts
    # appearing while a plan is open require another decision.
    inventory = hashlib.sha256()
    for item in rows:
        inventory.update(
            encode([item["path"], item["kind"], item["token"], item["source"], item["size"]])
        )
    return dict(
        format="runstow-scan-1",
        inventory=inventory.hexdigest(),
        root=str(root),
        name=root.name,
        branch=branch,
        head=head,
        tag=tag,
        created=now(),
        includeCache=include_cache,
        trees=worktrees(root),
        counts=counts,
        rows=rows,
    )


def plan(report, selected=None):
    return dict(
        format="runstow-plan-1",
        tag=report["tag"],
        inventory=report["inventory"],
        includeCache=report.get("includeCache", False),
        files=[
            dict(path=x["path"], token=x["token"])
            for x in report["rows"]
            if (x["kind"] in PRIORITY if selected is None else x["path"] in selected)
        ],
    )


def safe_folder(destination, avoid=(), size=0):
    path = Path(destination).expanduser()
    need(
        path.name not in {"", ".", ".."}
        and not BAD.search(path.name)
        and path.name.lower() != ".git",
        "Use a fresh output directory.",
    )
    parent = path.parent.resolve(strict=True)
    need(parent.is_dir(), "Choose an existing destination parent.")
    for p in (parent, *parent.parents):
        need(
            not os.path.lexists(p / ".git")
            and not ((p / "HEAD").is_file() and (p / "objects").is_dir() and (p / "refs").is_dir()),
            "Choose a destination outside every Git repository.",
        )
        need(
            not os.path.lexists(p / ".runstow-in-progress")
            and not ((p / "manifest.sha256").exists() and (p / "files").exists()),
            "Choose a destination outside any existing snapshot.",
        )
    for item in avoid:
        p = Path(item).resolve()
        need(parent != p and p not in parent.parents, "Destination must be outside the source.")
    need(not os.path.lexists(parent / path.name), "Destination exists. Use a new folder name.")
    need(
        shutil.disk_usage(parent).free >= size + 1024 * 1024,
        "Not enough free space. Choose another volume.",
    )
    path = parent / path.name
    path.mkdir(mode=0o700)
    write_new(path / ".runstow-in-progress", b"Not verified. Do not rely on this directory.\n")
    return path


def write_new(path, data):
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(fd)


@contextmanager
def at(parent, rel, create=False):
    need(valid_path(rel), "Invalid relative path.")
    parts = rel.split("/")
    fd = os.dup(parent)
    try:
        for part in parts[:-1]:
            if create:
                try:
                    os.mkdir(part, mode=0o700, dir_fd=fd)
                except FileExistsError:
                    pass
            sub = os.open(part, DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = sub
        yield fd, parts[-1]
    finally:
        os.close(fd)


def transfer(src, rel, expected, dst=None, token=None):
    """Stream from a pinned, regular file to an optional exclusive destination."""
    with at(src, rel) as (parent, name):
        with os.fdopen(os.open(name, REGULAR, dir_fd=parent), "rb") as handle:
            st = os.fstat(handle.fileno())
            need(
                stat.S_ISREG(st.st_mode) and st.st_size == expected["size"],
                "Not a matching regular file: " + rel,
            )
            if token:
                need(
                    fingerprint(st, expected["kind"], expected["source"]) == token,
                    "File changed: " + rel,
                )
            sha = hashlib.sha256()
            total = 0

            def stream(out):
                nonlocal total
                while True:
                    chunk = handle.read(CHUNK)
                    if not chunk:
                        break
                    total += len(chunk)
                    need(total <= st.st_size, "File grew while copying: " + rel)
                    sha.update(chunk)
                    if out:
                        out.write(chunk)
                if out:
                    out.flush()
                    os.fsync(out.fileno())

            if dst is not None:
                with at(dst, rel, True) as (target, leaf):
                    fd = os.open(
                        leaf,
                        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                        0o600,
                        dir_fd=target,
                    )
                    with os.fdopen(fd, "wb") as out:
                        stream(out)
            else:
                stream(None)
            need(
                total == st.st_size
                and stamp(st)
                == stamp(os.fstat(handle.fileno()))
                == stamp(os.stat(name, dir_fd=parent, follow_symlinks=False)),
                "File changed while reading: " + rel,
            )
            checksum = sha.hexdigest()
            if "sha256" in expected:
                need(checksum == expected["sha256"], "SHA-256 mismatch: " + rel)
            return checksum


def read_small(path, limit):
    with os.fdopen(os.open(path, REGULAR), "rb") as f:
        st = os.fstat(f.fileno())
        need(stat.S_ISREG(st.st_mode) and st.st_size <= limit, "Invalid document: " + path.name)
        data = f.read(limit + 1)
        need(len(data) == st.st_size, "Document changed: " + path.name)
        return data


def folder(path):
    p = Path(path).expanduser()
    need(not p.is_symlink() and p.is_dir(), "Choose a snapshot folder, not a link.")
    return p.resolve(strict=True)


def read_manifest(base):
    data = read_small(base / "manifest.json", MAX_MANIFEST)
    expected = read_small(base / "manifest.sha256", 128)
    need(expected == (digest(data) + "\n").encode(), "Manifest checksum mismatch.")
    manifest = json.loads(data)
    need(
        isinstance(manifest, dict) and manifest.get("format") == "runstow-snapshot-1",
        "Unsupported snapshot.",
    )
    files = manifest.get("files")
    need(isinstance(files, list) and 0 < len(files) <= LIMIT, "Invalid file list.")
    seen = set()
    for item in files:
        need(isinstance(item, dict) and valid_path(item.get("path")), "Invalid snapshot path.")
        rel = item["path"]
        need(rel not in seen and classify(rel)[0] != "manual", "Duplicate or excluded path: " + rel)
        need(
            type(item.get("size")) is int
            and item["size"] >= 0
            and isinstance(item.get("sha256"), str)
            and re.fullmatch("[a-f0-9]{64}", item["sha256"]),
            "Invalid snapshot entry.",
        )
        need(
            item.get("kind") in CATEGORIES and item.get("source") in ("ignored", "untracked"),
            "Invalid item scope.",
        )
        seen.add(rel)
    need(
        all(
            isinstance(manifest.get(k), str)
            for k in ("created", "name", "branch", "head", "rootID")
        ),
        "Missing snapshot metadata.",
    )
    return manifest, digest(data)


def compare_files(path, entries):
    with opened_dir(path) as src:
        for item in entries:
            transfer(src, item["path"], item)
    # Refuse added files or replaced parents. No traversal through symlinks.
    wanted = {f["path"] for f in entries}

    def walk(fd, prefix):
        with os.scandir(fd) as files:
            for entry in files:
                rel = prefix + entry.name
                if entry.is_dir(follow_symlinks=False):
                    need(rel.count("/") < 120, "Directory depth exceeded.")
                    sub = os.open(entry.name, DIRECTORY, dir_fd=fd)
                    try:
                        walk(sub, rel + "/")
                    finally:
                        os.close(sub)
                elif entry.is_file(follow_symlinks=False) and rel in wanted:
                    wanted.remove(rel)
                elif entry.name not in {".DS_Store", "Thumbs.db"} or not entry.is_file(
                    follow_symlinks=False
                ):
                    raise Problem("Unexpected entry in snapshot: " + ascii(rel))

    with opened_dir(path) as fd:
        walk(fd, "")
    need(not wanted, "Incomplete snapshot.")


def verify(path, *, creating=False):
    base = folder(path)
    need(
        creating or not os.path.lexists(base / ".runstow-in-progress"),
        "Incomplete operation. Keep the originals.",
    )
    m, sha = read_manifest(base)
    compare_files(base / "files", m["files"])
    need(sha == read_manifest(base)[1], "Manifest changed. Recheck.")
    return dict(snapshot=str(base), digest=sha, size=sum(x["size"] for x in m["files"]), **m)


def pack(report, selection, destination):
    need(
        selection.get("includeCache", False) == report.get("includeCache", False),
        "Different scan scope.",
    )
    need(
        selection.get("format") == "runstow-plan-1" and selection.get("tag") == report["tag"],
        "Different worktree or index. Scan again.",
    )
    need(selection.get("inventory") == report["inventory"], "The review list changed. Scan again.")
    picks = selection.get("files")
    need(isinstance(picks, list) and 0 < len(picks) <= LIMIT, "Select at least one eligible file.")
    lookup = {x["path"]: x for x in report["rows"]}
    chosen = {}
    for spec in picks:
        need(isinstance(spec, dict) and valid_path(spec.get("path")), "Invalid selection.")
        rel = spec["path"]
        row = lookup.get(rel)
        need(
            row and row["token"] and spec.get("token") == row["token"] and rel not in chosen,
            "Selection is excluded, duplicated or changed. Scan again: " + rel,
        )
        chosen[rel] = row
    root = Path(report["root"])
    total = sum(row["size"] for row in chosen.values())
    base = safe_folder(destination, [root], total)
    (base / "files").mkdir(mode=0o700)
    entries = []
    with opened_dir(root) as src, opened_dir(base / "files") as dst:
        for rel, row in chosen.items():
            sha = transfer(src, rel, row, dst, token=row["token"])
            entries.append(
                dict(path=rel, size=row["size"], sha256=sha, kind=row["kind"], source=row["source"])
            )
    manifest = dict(
        format="runstow-snapshot-1",
        created=now(),
        head=report["head"],
        branch=report["branch"],
        name=report["name"],
        rootID=digest(str(root).encode()),
        files=entries,
        unselected=len(report["rows"]) - len(chosen),
        cacheCount=report["counts"]["cache"]["n"],
    )
    data = encode(manifest)
    need(len(data) <= MAX_MANIFEST, "Manifest too large.")
    write_new(base / "manifest.json", data)
    write_new(base / "manifest.sha256", (digest(data) + "\n").encode())
    result = verify(base, creating=True)
    # Check that source files are still the reviewed versions after reading the copy.
    after = scan(root, report["includeCache"])
    need(
        result["digest"] == digest(data)
        and after["tag"] == report["tag"]
        and after["inventory"] == report["inventory"],
        "State changed during snapshot. Keep the originals and scan again.",
    )
    with opened_dir(root) as src:
        for rel, row in chosen.items():
            with at(src, rel) as (f, n):
                st = os.stat(n, dir_fd=f, follow_symlinks=False)
                need(
                    fingerprint(st, row["kind"], row["source"]) == row["token"],
                    "Source changed: " + rel,
                )
    (base / ".runstow-in-progress").unlink()
    return result


def restore(path, destination, expected_digest=None):
    v = verify(path)
    if expected_digest is not None:
        need(expected_digest == v["digest"], "The selected snapshot changed. Verify it again.")
    base = Path(v["snapshot"])
    out = safe_folder(destination, [base], v["size"])
    with opened_dir(base / "files") as src, opened_dir(out) as dst:
        for item in v["files"]:
            transfer(src, item["path"], item, dst)
    with opened_dir(out) as dst:
        for item in v["files"]:
            transfer(dst, item["path"], item)
    (out / ".runstow-in-progress").unlink()
    return dict(restored=str(out), size=v["size"], count=len(v["files"]), digest=v["digest"])


def check(report, snapshot=None):
    """Check reviewed artifacts only. This never authorizes worktree removal."""
    saved = {}
    if snapshot:
        v = verify(snapshot)
        need(
            v["rootID"] == digest(report["root"].encode()), "Snapshot belongs to another worktree."
        )
        saved = {a["path"]: a for a in v["files"]}
    pending = []
    covered = 0
    with opened_dir(report["root"]) as src:
        for row in report["rows"]:
            rel = row["path"]
            hit = saved.get(rel)
            if not row["token"]:
                reason = row["reason"]
            elif not hit:
                reason = "missing"
            elif (
                hit["size"] != row["size"]
                or transfer(src, rel, row, token=row["token"]) != hit["sha256"]
            ):
                reason = "changed"
            else:
                covered += 1
                continue
            pending.append(dict(path=rel, reason=reason))
    return dict(
        scope="Local artifact scope only. Never an authorization to delete a worktree.",
        covered=covered,
        pending=pending,
        cache=report["counts"]["cache"]["n"],
    )


def demo(parent):
    """Create a small real worktree without reading the user's repositories."""
    parent = Path(parent).resolve(strict=True)
    need(
        not any(os.path.lexists(p / ".git") for p in (parent, *parent.parents)),
        "Use a temporary folder outside Git.",
    )
    folder_path = Path(tempfile.mkdtemp(prefix="runstow-", dir=str(parent)))
    main = folder_path / "example"
    wt = folder_path / "atlas-eval"
    main.mkdir()

    def run(*args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, LC_ALL="C")
        subprocess.run(
            [
                "git",
                "-C",
                str(main),
                "-c",
                "user.name=RunStow Demo",
                "-c",
                "user.email=demo@example.invalid",
                "-c",
                "commit.gpgsign=false",
                "-c",
                "core.hooksPath=/dev/null",
                *args,
            ],
            env=env,
            capture_output=True,
            check=True,
            timeout=20,
        )

    run("init", "--template=", "-q", "-b", "main")
    (main / ".gitignore").write_text("runs/\n.env*\nnode_modules/\ncache/\n.venv/\n")
    run("add", ".gitignore")
    run("commit", "-qm", "Synthetic fixture")
    run("worktree", "add", "-q", "-b", "agent/eval-42", str(wt))
    example = {
        "runs/42/best.safetensors": b"RunStow demo. Not model weights.\n" * 32768,
        "runs/42/last.ckpt": b"Synthetic checkpoint\n" * 16384,
        "runs/42/predictions.parquet": b"Test bytes only\n" * 8192,
        "runs/42/metrics.json": b'{"recall":0.84,"demo":true}\n',
        "review/samples.csv": b"id,prediction\n001,cat\n002,dog\n",
        "notes/ablation.md": b"# Example only\nKeep run 42 for comparison.\n",
        ".env.local": b"DEMO=not-a-real-key\n",
        "runs/42/session.sqlite": b"Not a database, example only.\n",
        "cache/traces.bin": b"Needs manual review\n" * 40,
        "node_modules/example/bundle.js": b"// disposable example\n" * 32768,
    }
    for name, data in example.items():
        dest = wt / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    return scan(wt)


def summary(report):
    """Shareable counts. Never include names, paths, branches, or fingerprints."""
    counts = report["counts"]
    return {
        "format": "runstow-audit-1",
        "recommended": sum(counts[k]["n"] for k in PRIORITY),
        "recommended_bytes": sum(counts[k]["size"] for k in PRIORITY),
        "ignored": sum(row["source"] == "ignored" for row in report["rows"]),
        "untracked": sum(row["source"] == "untracked" for row in report["rows"]),
        "skipped": sum(row["source"] == "skip" for row in report["rows"]),
        "manual": counts["manual"]["n"],
        "other": counts["other"]["n"],
        "cache": counts["cache"]["n"],
        "categories": {k: counts[k]["n"] for k in PRIORITY},
    }


def readable_size(size):
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if size < 1024 or unit == "TiB":
            return f"{size:g} B" if unit == "B" else f"{size:.2f} {unit}"
        size /= 1024


def audit_text(report, paths=False):
    info = summary(report)
    size = readable_size(info["recommended_bytes"])
    lines = [
        f"RunStow   {info['recommended']} suggested for backup ({size})",
        f"          {info['ignored']} ignored   {info['untracked']} untracked   {info['skipped']} skipped",
        f"          {info['other']} other     {info['manual']} manual      {info['cache']} cache",
    ]
    if paths:
        lines.append("")
        for row in report["rows"]:
            # Keep control characters out of the terminal, even for a skipped name.
            label = json.dumps(row["path"], ensure_ascii=True)
            reason = row["reason"] if row["kind"] == "manual" else row["kind"]
            lines.append(f"  {row['source']:<10} {reason:<12} {label}")
    elif report["rows"]:
        lines.append("Review names locally with audit --paths.")
    lines.append("Tracked changes are outside this check. Never infer permission to delete.")
    return "\n".join(lines)


def drill():
    """Run the actual pack, verify, restore and check code in disposable folders."""
    with tempfile.TemporaryDirectory(prefix="runstow-demo-") as tmp:
        report = demo(tmp)
        snap = Path(tmp) / "copy"
        restored = Path(tmp) / "restored"
        saved = pack(report, plan(report), snap)
        checked = check(scan(report["root"]), snap)
        recovered = restore(snap, restored, saved["digest"])
        need(recovered["count"] == checked["covered"], "Incomplete demo restore.")
        return "\n".join(
            [
                "RunStow demo  /  temporary Git worktree",
                audit_text(report, paths=True),
                "",
                f"Restored {recovered['count']} files and verified every SHA-256.",
                f"{len(checked['pending'])} items still need review. The demo leaves your projects alone.",
            ]
        )


def generated_destination(parent, prefix):
    return Path(parent) / (
        prefix + "-" + dt.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:5]
    )


def bridge(req):
    action = req["action"]
    if action == "scan":
        return scan(req["root"], req.get("includeCache") is True)
    if action == "demo":
        return demo(req["parent"])
    if action == "pack":
        return pack(
            scan(req["root"], req["plan"].get("includeCache") is True),
            req["plan"],
            generated_destination(req["parent"], "RunStow"),
        )
    if action == "verify":
        return verify(req["snapshot"])
    if action == "restore":
        return restore(
            req["snapshot"], generated_destination(req["parent"], "Recovered"), req["digest"]
        )
    if action == "check":
        return check(scan(req["root"]), req.get("snapshot"))
    raise Problem("Unsupported action.")


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version="RunStow 1.0.0")
    subs = p.add_subparsers(dest="cmd", required=True)
    a = subs.add_parser(
        "audit", help="Review local files without copying or reading their contents"
    )
    a.add_argument("tree", nargs="?", default=".")
    mode = a.add_mutually_exclusive_group()
    mode.add_argument("--json", action="store_true", help="Counts only, suitable for agents")
    mode.add_argument(
        "--paths", action="store_true", help="Show local relative names and classifications"
    )
    a.add_argument("--include-cache", action="store_true", help="Include cache paths as Other")
    a = subs.add_parser("scan", help="Inventory one trusted Git worktree")
    a.add_argument("tree")
    a.add_argument("--out", help="Write a new JSON inventory")
    a.add_argument(
        "--include-cache",
        action="store_true",
        help="List cache candidates as selectable Other items",
    )
    a = subs.add_parser("pack", help="Copy selected files and verify")
    a.add_argument("tree")
    a.add_argument("destination")
    one = a.add_mutually_exclusive_group(required=True)
    one.add_argument("--recommended", action="store_true")
    one.add_argument("--plan", metavar="PLAN.json")
    one.add_argument("--file", action="append", metavar="RELATIVE_PATH")
    a = subs.add_parser("verify", help="Re-read and verify a snapshot")
    a.add_argument("snapshot")
    a = subs.add_parser("restore", help="Restore into a NEW directory")
    a.add_argument("snapshot")
    a.add_argument("destination")
    a = subs.add_parser("check", help="Exit 3 if non-cache local items remain unaccounted for")
    a.add_argument("tree")
    a.add_argument("--against", metavar="SNAPSHOT")
    a.add_argument("--include-cache", action="store_true")
    a = subs.add_parser("demo", help="Create an isolated test worktree")
    a.add_argument(
        "parent",
        nargs="?",
        help="Keep the demo worktree under this folder and return its inventory",
    )
    subs.add_parser("bridge", help="Read one local macOS app request from stdin")
    args = p.parse_args()
    status = 0
    try:
        if args.cmd == "audit":
            report = scan(args.tree, args.include_cache)
            if not args.json:
                print(audit_text(report, args.paths))
                return 0
            obj = summary(report)
        elif args.cmd == "demo" and args.parent is None:
            print(drill())
            return 0
        elif args.cmd == "scan":
            obj = scan(args.tree, args.include_cache)
            if args.out:
                out = Path(args.out).expanduser()
                parent = out.parent.resolve(strict=True)
                need(
                    not any(os.path.lexists(d / ".git") for d in (parent, *parent.parents)),
                    "Save reports outside repositories.",
                )
                write_new(out, encode(obj))
                obj = dict(report=str(out), counts=obj["counts"])
        elif args.cmd == "demo":
            obj = demo(args.parent)
        elif args.cmd == "pack":
            if args.plan:
                spec = json.loads(read_small(Path(args.plan), MAX_MANIFEST))
                need(isinstance(spec, dict), "Invalid plan.")
                fresh = scan(args.tree, spec.get("includeCache") is True)
            else:
                fresh = scan(args.tree, bool(args.file))
                spec = plan(fresh, args.file)
                if args.file:
                    need(
                        set(args.file) == {x["path"] for x in spec["files"]},
                        "Missing or invalid requested file.",
                    )
            obj = pack(fresh, spec, args.destination)
        elif args.cmd == "verify":
            obj = verify(args.snapshot)
        elif args.cmd == "restore":
            obj = restore(args.snapshot, args.destination)
        elif args.cmd == "bridge":
            obj = bridge(json.load(sys.stdin))
        elif args.cmd == "check":
            obj = check(scan(args.tree, args.include_cache), args.against)
            if obj["pending"]:
                status = 3
        sys.stdout.buffer.write(encode(obj))
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        subprocess.SubprocessError,
        RecursionError,
    ) as exc:
        message = str(exc)[:800]
        if args.cmd == "audit" and args.json:
            print("RunStow: audit failed. Inspect the worktree locally.", file=sys.stderr)
        elif args.cmd == "bridge":
            sys.stdout.buffer.write(encode(dict(error=message)))
        else:
            print("RunStow:", message, file=sys.stderr)
        status = 1
    return status


if __name__ == "__main__":
    sys.exit(main())
