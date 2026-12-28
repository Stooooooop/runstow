"""Acceptance tests for the public CLI, standalone skill and plugin package."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import runstow as rs

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "runstow"


class PublicTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()

    def run_tool(self, *args, script=ROOT / "runstow.py", code=0):
        p = subprocess.run(
            [sys.executable, "-IB", str(script), *map(str, args)],
            cwd=self.base,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(p.returncode, code, p.stderr)
        return p

    def test_demo_drills_and_does_not_leave_a_repo(self):
        p = self.run_tool("demo")
        self.assertIn("Restored 6 files", p.stdout)
        self.assertIn("3 items still need review", p.stdout)
        self.assertEqual(list(self.base.iterdir()), [])

    def test_read_only_audit(self):
        r = rs.demo(self.base)
        wt = Path(r["root"])
        before = rs.scan(wt)
        info = json.loads(self.run_tool("audit", wt, "--json").stdout)
        self.assertEqual(
            [
                info[k]
                for k in (
                    "recommended",
                    "manual",
                    "other",
                    "cache",
                    "ignored",
                    "untracked",
                    "skipped",
                )
            ],
            [6, 2, 1, 1, 7, 2, 0],
        )
        self.assertEqual(info["recommended_bytes"], 1556581)
        self.assertEqual(before["inventory"], rs.scan(wt)["inventory"])
        self.assertEqual(before["tag"], rs.scan(wt)["tag"])
        for mode in ([], ["--json"]):
            output = self.run_tool("audit", wt, *mode).stdout
            for value in (
                str(self.base),
                r["name"],
                r["branch"],
                r["head"],
                ".env.local",
                "best.safetensors",
            ):
                self.assertNotIn(value, output)
        detail = self.run_tool("audit", wt, "--paths").stdout
        self.assertIn("best.safetensors", detail)
        self.assertNotIn("DEMO=not-a-real-key", detail)
        self.assertNotIn("node_modules/", detail)
        expanded = self.run_tool("audit", wt, "--paths", "--include-cache")
        self.assertIn("node_modules/", expanded.stdout)
        self.run_tool("audit", wt, "--paths", "--json", code=2)

    def test_anonymous_error_output(self):
        p = self.run_tool("audit", self.base / "private-name", "--json", code=1)
        self.assertEqual(p.stdout, "")
        self.assertNotIn("private-name", p.stderr)
        self.assertNotIn(str(self.base), p.stderr)

    def test_skill_is_self_contained(self):
        standalone = shutil.copytree(SKILL, self.base / "isolated skill")
        binary = standalone / "scripts" / "runstow.py"
        self.assertEqual(binary.read_bytes(), (ROOT / "runstow.py").read_bytes())
        r = rs.demo(self.base)
        wt = Path(r["root"])
        info = json.loads(self.run_tool("audit", wt, "--json", script=binary).stdout)
        self.assertEqual(info["recommended"], 6)
        dest = self.base / "copy"
        self.run_tool("pack", wt, dest, "--file", "notes/ablation.md", script=binary)
        result = self.run_tool("check", wt, "--against", dest, code=3, script=binary)
        self.assertEqual(json.loads(result.stdout)["covered"], 1)
        self.run_tool("verify", dest, script=binary)
        self.run_tool("restore", dest, self.base / "restored", script=binary)
        self.assertEqual(
            (self.base / "restored/notes/ablation.md").read_bytes(),
            (wt / "notes/ablation.md").read_bytes(),
        )

    def test_release_metadata(self):
        plugin = json.loads((ROOT / "plugin.json").read_text())
        claude = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())
        marketplace = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
        self.assertEqual(marketplace["plugins"][0]["name"], plugin["name"])
        self.assertEqual(plugin["name"], SKILL.name)
        self.assertEqual(claude["version"], plugin["version"])
        self.assertIn(plugin["version"], self.run_tool("--version").stdout)
        self.assertIn(f'version = "{plugin["version"]}"', (ROOT / "pyproject.toml").read_text())
        self.assertTrue((SKILL / "SKILL.md").read_text().startswith("---\nname: runstow\n"))
