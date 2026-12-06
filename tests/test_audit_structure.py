#!/usr/bin/env python3
"""Regression tests for scripts/audit_structure.py."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
INIT_SCRIPT = SKILL_ROOT / "scripts" / "init_project.py"
AUDIT_SCRIPT = SKILL_ROOT / "scripts" / "audit_structure.py"


def run_script(script: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class AuditStructureTests(unittest.TestCase):
    def test_freshly_initialized_project_passes_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "clean-app"
            init_proc = run_script(
                INIT_SCRIPT,
                str(target),
                "--mode",
                "new",
                "--layout",
                "single",
                "--name",
                "干净项目",
                "--skip-openspec-cli",
                "--json",
            )
            self.assertEqual(init_proc.returncode, 0, init_proc.stderr or init_proc.stdout)

            audit_proc = run_script(AUDIT_SCRIPT, str(target), "--json")
            self.assertEqual(audit_proc.returncode, 0, audit_proc.stderr or audit_proc.stdout)
            payload = json.loads(audit_proc.stdout)
            self.assertEqual(payload["status"], "OK")
            self.assertEqual(payload["summary"], {"high": 0, "medium": 0, "low": 0})
            self.assertEqual(payload["findings"], [])

    def test_messy_git_repo_detects_secrets_artifacts_clutter_and_large_files(self) -> None:
        if not shutil.which("git"):
            self.skipTest("git not installed")

        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "messy-repo"
            target.mkdir()
            subprocess.run(["git", "-C", str(target), "init", "-b", "main"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(target), "config", "user.name", "Tester"], check=True)
            subprocess.run(["git", "-C", str(target), "config", "user.email", "t@example.com"], check=True)

            # Create intentional clutter & risks
            (target / ".gitignore").write_text("*.pyc\n", encoding="utf-8")
            (target / "AGENTS.md").write_text("\n".join(f"line {i}" for i in range(90)) + "\n", encoding="utf-8")
            (target / ".env").write_text("API_KEY=secret\n", encoding="utf-8")
            (target / ".env.example").write_text("API_KEY=\n", encoding="utf-8")
            (target / "notes.md").write_text("# draft\n", encoding="utf-8")
            (target / "scratch.tmp").write_text("temp\n", encoding="utf-8")
            (target / "old_backup").mkdir()
            (target / "old_backup" / "a.txt").write_text("old\n", encoding="utf-8")
            (target / "dist").mkdir()
            (target / "dist" / "bundle.js").write_text("console.log(1)\n", encoding="utf-8")
            (target / "assets").mkdir()
            (target / "assets" / "big.bin").write_bytes(b"0" * (160 * 1024))

            subprocess.run(["git", "-C", str(target), "add", "-f", ".env", ".env.example", "dist/bundle.js", "assets/big.bin"], check=True)
            before_files = sorted(str(p.relative_to(target)) for p in target.rglob("*") if ".git" not in p.parts)

            proc = run_script(AUDIT_SCRIPT, str(target), "--max-file-mb", "0.1", "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            payload = json.loads(proc.stdout)

            codes = {item["code"] for item in payload["findings"]}
            self.assertIn("TRACKED_SECRETS", codes)
            self.assertIn("TRACKED_ARTIFACTS", codes)
            self.assertIn("TRACKED_LARGE_FILES", codes)
            self.assertIn("SUSPECT_ARCHIVE_DIRS", codes)
            self.assertIn("ROOT_TEMP_FILES", codes)
            self.assertIn("ROOT_LOOSE_DOCS", codes)
            self.assertIn("MISSING_GITIGNORE_RULES", codes)
            self.assertIn("AGENTS_MD_OVER_LIMIT", codes)
            self.assertIn("MISSING_GOVERNANCE", codes)

            # .env.example must NOT be flagged as a secret
            tracked_secrets = payload["github_hygiene"]["tracked"]["secrets"]
            self.assertIn(".env", tracked_secrets)
            self.assertNotIn(".env.example", tracked_secrets)

            # Audit must remain strictly read-only
            after_files = sorted(str(p.relative_to(target)) for p in target.rglob("*") if ".git" not in p.parts)
            self.assertEqual(before_files, after_files)

    def test_non_git_directory_walk_and_human_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "plain-dir"
            target.mkdir()
            (target / ".env").write_text("SECRET=1\n", encoding="utf-8")
            (target / ".DS_Store").write_bytes(b"\x00\x01")
            (target / "src").mkdir()
            (target / "src" / "app.py").write_text("print(1)\n", encoding="utf-8")

            proc_json = run_script(AUDIT_SCRIPT, str(target), "--json")
            self.assertEqual(proc_json.returncode, 0, proc_json.stderr or proc_json.stdout)
            payload = json.loads(proc_json.stdout)
            self.assertEqual(payload["github_hygiene"]["git_mode"], "non-git-walk")
            codes = {item["code"] for item in payload["findings"]}
            self.assertIn("UNIGNORED_SECRETS", codes)
            self.assertIn("UNIGNORED_ARTIFACTS", codes)

            proc_human = run_script(AUDIT_SCRIPT, str(target))
            self.assertEqual(proc_human.returncode, 0)
            self.assertIn("只读，未修改任何文件", proc_human.stdout)
            self.assertIn("[高风险]", proc_human.stdout)

    def test_validation_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "nope"
            proc = run_script(AUDIT_SCRIPT, str(missing), "--json")
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(json.loads(proc.stdout)["status"], "ERROR")

            existing = Path(tmp) / "ok"
            existing.mkdir()
            proc2 = run_script(AUDIT_SCRIPT, str(existing), "--max-file-mb", "0", "--json")
            self.assertEqual(proc2.returncode, 1)
            self.assertEqual(json.loads(proc2.stdout)["status"], "ERROR")


if __name__ == "__main__":
    unittest.main()
