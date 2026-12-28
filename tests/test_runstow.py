"""Regression tests. Only generated, temporary Git repositories are used."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import runstow as rs


def git(repo, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, LC_ALL="C")
    return subprocess.run(
        [
            "git",
            "-c",
            "core.hooksPath=/dev/null",
            "-c",
            "commit.gpgsign=false",
            "-C",
            str(repo),
            *args,
        ],
        env=env,
        check=True,
        capture_output=True,
    ).stdout


def cli(*args, code=0, stdin=None):
    p = subprocess.run(
        [sys.executable, "-I", "-B", rs.__file__, *map(str, args)],
        input=stdin,
        capture_output=True,
        timeout=45,
    )
    assert p.returncode == code, (p.returncode, p.stderr, p.stdout[:350])
    return json.loads(p.stdout) if p.stdout else p.stderr


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name).resolve()
        self.r = self.d / "source"
        self.r.mkdir()
        git(self.r, "init", "-q", "--template=", "-b", "main")
        (self.r / ".gitignore").write_text(
            "runs/\n*.tmp\n.env*\n.venv/\ntarget/\n*.db\n!important.md\n"
        )
        (self.r / "app.py").write_text("example")
        git(self.r, "add", ".")
        git(
            self.r,
            "-c",
            "user.name=Test",
            "-c",
            "user.email=user@example.invalid",
            "commit",
            "-qm",
            "fixture",
        )
        self.w = self.d / "experiment"
        git(self.r, "worktree", "add", "--quiet", "-b", "experiment", str(self.w))
        self.f = self.w / "runs/best.ckpt"
        self.f.parent.mkdir()
        self.f.write_bytes(b"synthetic checkpoint")
        self.snap = self.d / "snapshot"
        self.out = self.d / "out"

    def backup(self):
        report = rs.scan(self.w)
        return rs.pack(report, rs.plan(report), self.snap)

    def test_git_clean_loses_ignored_and_restore(self):
        self.assertEqual(git(self.w, "status", "--porcelain"), b"")
        self.assertIn(b"runs/", git(self.w, "status", "--porcelain", "--ignored"))
        before = self.f.read_bytes()
        v = self.backup()
        self.assertEqual(v["files"][0]["source"], "ignored")
        self.assertEqual(git(self.w, "status", "--porcelain"), b"")
        git(self.r, "worktree", "remove", str(self.w))
        self.assertFalse(self.f.exists())
        rs.restore(self.snap, self.out)
        self.assertEqual((self.out / "runs/best.ckpt").read_bytes(), before)
        self.assertFalse(self.w.exists())

    def test_hidden_untracked_and_tracked(self):
        git(self.w, "config", "status.showUntrackedFiles", "no")
        (self.w / "draft.py").write_text("hello")
        (self.w / "app.py").write_text("tracked unsaved")
        report = rs.scan(self.f.parent)
        self.assertEqual(
            [(a["path"], a["source"]) for a in report["rows"]],
            [("runs/best.ckpt", "ignored"), ("draft.py", "untracked")],
        )
        self.assertEqual(len(report["trees"]), 2)
        self.assertEqual(report["branch"], "experiment")

    def test_sensitive_and_cache(self):
        for path in [
            ".env.local",
            "runs/client.pem",
            "credentials.json",
            "runs/job.db",
            "runs/job.db-wal",
            "target/retrained.pt",
            "target/rebuild.o",
            "runs/bad.tmp",
            "other.xyz",
        ]:
            p = self.w / path
            p.parent.mkdir(exist_ok=True)
            p.write_bytes(b"dummy")
        v = self.backup()
        self.assertEqual(v["cacheCount"], 1)
        self.assertEqual(v["unselected"], 7)
        self.assertEqual({x["path"] for x in v["files"]}, {"runs/best.ckpt", "target/retrained.pt"})
        self.assertNotIn(".env", str(v))

    def test_unread_secret_and_link(self):
        (self.w / ".env").write_text("fakesecret")
        (self.w / "alias.pt").symlink_to(self.w / ".env")
        (self.w / "outside").symlink_to(self.r, target_is_directory=True)
        x = rs.scan(self.w)
        self.assertEqual(x["counts"]["manual"]["n"], 3)
        self.assertNotIn("fakesecret", str(x))
        for path in [".env", "alias.pt", "outside"]:
            with self.assertRaises(rs.Problem):
                rs.pack(x, rs.plan(x, [path]), self.snap)
        self.assertFalse(self.snap.exists())

    def test_nested_repository_and_fifo(self):
        nested = self.w / "runs/nested"
        nested.mkdir()
        git(nested, "init", "-q", "--template=")
        (nested / "other.pt").write_text("nested")
        os.mkfifo(self.w / "fifo")
        x = rs.scan(self.w)
        self.assertEqual({a["reason"] for a in x["rows"]}, {"nested", "model", "special"})

    def test_newline_cannot_masquerade_as_two_paths(self):
        (self.w / "a\nb.pt").write_text("x")
        x = rs.scan(self.w)
        self.assertEqual(x["counts"]["manual"]["n"], 1)
        self.assertEqual(len(rs.plan(x)["files"]), 1)

    def test_unicode_spaces_and_globs(self):
        p = self.w / "runs/实验 # 2 [best] @.pt"
        p.write_bytes(b"abc\0def")
        v = self.backup()
        self.assertEqual(len(v["files"]), 2)
        rs.restore(self.snap, self.out)
        self.assertEqual((self.out / p.relative_to(self.w)).read_bytes(), p.read_bytes())

    def test_stale_plan(self):
        x = rs.scan(self.w)
        self.f.write_bytes(b"new")
        with self.assertRaises(rs.Problem):
            rs.pack(rs.scan(self.w), rs.plan(x), self.snap)
        self.assertFalse(self.snap.exists())

    def test_new_ignored_file_after_review(self):
        x = rs.scan(self.w)
        (self.w / "runs/new.ckpt").write_text("new training result")
        with self.assertRaisesRegex(rs.Problem, "review list changed"):
            rs.pack(rs.scan(self.w), rs.plan(x), self.snap)
        self.assertFalse(self.snap.exists())

    def test_new_file_mid_copy_keeps_incomplete_marker(self):
        old = rs.transfer

        def mutate(*args, **kwargs):
            value = old(*args, **kwargs)
            if kwargs.get("token"):
                (self.w / "runs/new.pt").write_text("late file")
            return value

        with patch.object(rs, "transfer", side_effect=mutate):
            with self.assertRaisesRegex(rs.Problem, "changed during snapshot"):
                self.backup()
        self.assertTrue((self.snap / ".runstow-in-progress").exists())

    def test_new_index_rejects_plan(self):
        x = rs.scan(self.w)
        (self.w / "file").write_text("changed")
        git(self.w, "add", "file")
        with self.assertRaises(rs.Problem):
            rs.pack(rs.scan(self.w), rs.plan(x), self.snap)

    def test_detect_changed_during_copy(self):
        old = rs.transfer

        def mutate(*args, **kwargs):
            value = old(*args, **kwargs)
            if kwargs.get("token"):
                self.f.write_bytes(b"changed")
            return value

        with patch.object(rs, "transfer", side_effect=mutate):
            with self.assertRaises(rs.Problem):
                self.backup()
        self.assertTrue((self.snap / ".runstow-in-progress").exists())
        with self.assertRaises(rs.Problem):
            rs.verify(self.snap)

    def test_byte_corruption(self):
        v = self.backup()
        p = self.snap / "files/runs/best.ckpt"
        p.write_bytes(b"X" * v["size"])
        with self.assertRaisesRegex(rs.Problem, "SHA-256"):
            rs.restore(self.snap, self.out)
        self.assertFalse(self.out.exists())

    def test_manifest_corruption(self):
        self.backup()
        (self.snap / "manifest.json").write_text("{}")
        with self.assertRaisesRegex(rs.Problem, "checksum"):
            rs.verify(self.snap)

    def test_even_rehashed_manifest_rejects_traversal(self):
        self.backup()
        p = self.snap / "manifest.json"
        v = json.loads(p.read_bytes())
        for name in [
            "../outside",
            "/tmp/outside",
            "a/../../x",
            ".git/config",
            "b\\c",
            "../.env",
            ".env",
        ]:
            v["files"][0]["path"] = name
            p.write_bytes(rs.encode(v))
            (self.snap / "manifest.sha256").write_text(rs.digest(p.read_bytes()) + "\n")
            with self.assertRaises(rs.Problem):
                rs.restore(self.snap, self.out)
        self.assertFalse(self.out.exists())

    def test_snapshot_symlink(self):
        self.backup()
        p = self.snap / "files/runs"
        p.rename(self.snap / "old")
        p.symlink_to(self.w / "runs", target_is_directory=True)
        with self.assertRaises(OSError):
            rs.verify(self.snap)

    def test_extra_file(self):
        self.backup()
        (self.snap / "files/extra").write_bytes(b"abc")
        with self.assertRaises(rs.Problem):
            rs.verify(self.snap)

    def test_exclusive_output(self):
        self.snap.mkdir()
        (self.snap / "existing").write_text("safe")
        with self.assertRaises(rs.Problem):
            self.backup()
        self.assertEqual((self.snap / "existing").read_text(), "safe")

    def test_worktree_output_refused(self):
        x = rs.scan(self.w)
        alias = self.d / "alias"
        alias.symlink_to(self.w, target_is_directory=True)
        for path in [self.w / "copy", self.r / "copy", alias / "copy", self.w / "runs/copy"]:
            with self.assertRaises(rs.Problem):
                rs.pack(x, rs.plan(x), path)
            self.assertFalse(path.exists())

    def test_disk_full(self):
        with patch.object(rs.shutil, "disk_usage") as du:
            du.return_value.free = 1
            with self.assertRaises(rs.Problem):
                self.backup()
            self.assertFalse(self.snap.exists())

    def test_incremental_check_and_same_size_change(self):
        self.backup()
        self.assertEqual(rs.check(rs.scan(self.w), self.snap)["pending"], [])
        self.f.write_bytes(b"x" * self.f.stat().st_size)
        (self.w / "runs/new.pt").write_text("new")
        rows = rs.check(rs.scan(self.w), self.snap)["pending"]
        self.assertEqual({r["reason"] for r in rows}, {"changed", "missing"})
        with self.assertRaises(rs.Problem):
            rs.check(rs.scan(self.r), self.snap)

    def test_cli_drill(self):
        inv = self.d / "inventory.json"
        cli("scan", self.w, "--out", inv)
        obj = json.loads(inv.read_text())
        plan = self.d / "plan.json"
        plan.write_bytes(rs.encode(rs.plan(obj)))
        self.assertEqual(len(cli("check", self.w, code=3)["pending"]), 1)
        v = cli("pack", self.w, self.snap, "--plan", plan)
        self.assertEqual(cli("verify", self.snap)["digest"], v["digest"])
        self.assertEqual(cli("check", self.w, "--against", self.snap)["covered"], 1)
        self.assertEqual(cli("restore", self.snap, self.out)["count"], 1)
        cli("restore", self.snap, self.out, code=1)
        cli("scan", self.w, "--out", inv, code=1)
        cli("pack", self.w, self.d / "other", "--file", "not.present", code=1)

    def test_native_protocol(self):
        def bridge(**kwargs):
            return cli("bridge", stdin=rs.encode(kwargs))

        demo = bridge(action="demo", parent=str(self.d))
        self.assertEqual(demo["counts"]["manual"]["n"], 2)
        v = bridge(action="pack", root=demo["root"], plan=rs.plan(demo), parent=str(self.d))
        self.assertEqual(v["size"], 1556581)
        self.assertEqual(len(v["files"]), 6)
        ver = bridge(action="verify", snapshot=v["snapshot"])
        res = bridge(
            action="restore", snapshot=ver["snapshot"], parent=str(self.d), digest=ver["digest"]
        )
        self.assertEqual(res["count"], 6)

    def test_build_note_survives_default_filter(self):
        (self.w / "target").mkdir()
        (self.w / "target/local-only.txt").write_bytes(b"irreplaceable")
        (self.w / "target/demo.o").write_bytes(b"object")
        v = self.backup()
        self.assertEqual(v["cacheCount"], 1)
        self.assertIn("target/local-only.txt", [x["path"] for x in v["files"]])

    def test_cache_override_via_review_plan(self):
        (self.w / "node_modules").mkdir()
        f = self.w / "node_modules/output.bin"
        f.write_text("precious")
        ordinary = rs.scan(self.w)
        self.assertEqual(ordinary["counts"]["cache"]["n"], 1)
        x = cli("scan", self.w, "--include-cache")
        self.assertEqual(x["counts"]["cache"]["n"], 0)
        self.assertEqual(x["counts"]["other"]["n"], 1)
        plan = self.d / "plan.json"
        plan.write_bytes(rs.encode(rs.plan(x, {"node_modules/output.bin"})))
        cli("pack", self.w, self.snap, "--plan", plan)
        cli("restore", self.snap, self.out)
        self.assertEqual((self.out / "node_modules/output.bin").read_bytes(), b"precious")
        self.assertFalse((self.out / "runs/best.ckpt").exists())

    def test_empty_and_missing(self):
        with self.assertRaises(rs.Problem):
            rs.scan(self.d)
        git(self.r, "worktree", "add", "--quiet", "--detach", str(self.d / "detached"))
        x = rs.scan(self.d / "detached")
        self.assertEqual(x["branch"], "HEAD")
        with self.assertRaises(rs.Problem):
            rs.pack(x, rs.plan(x), self.snap)


if __name__ == "__main__":
    unittest.main()
