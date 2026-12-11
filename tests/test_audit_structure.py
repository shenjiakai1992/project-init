#!/usr/bin/env python3
"""Regression tests for scripts/audit_structure.py (two-layer workspace & single repo)."""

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
    def test_freshly_initialized_two_layer_workspace_passes_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "clean-workspace"
            init_proc = run_script(
                INIT_SCRIPT,
                str(target),
                "--mode", "new",
                "--layout", "single",
                "--name", "CleanApp",
                "--skip-openspec-cli",
                "--json",
            )
            self.assertEqual(init_proc.returncode, 0, init_proc.stderr or init_proc.stdout)

            # Add Chinese docs/tasks in side directories: must NOT trigger any audit warning
            chinese_task = target / "02-tasks" / "设计-20261215-宣传参考图" / "03-图片素材"
            chinese_task.mkdir(parents=True)
            (chinese_task / "参考图1.png").write_bytes(b"\x89PNG" + b"0" * (200 * 1024))

            audit_proc = run_script(AUDIT_SCRIPT, str(target), "--max-file-mb", "0.1", "--json")
            self.assertEqual(audit_proc.returncode, 0, audit_proc.stderr or audit_proc.stdout)
            payload = json.loads(audit_proc.stdout)
            self.assertEqual(payload["status"], "OK")
            self.assertEqual(payload["structure"], "workspace")
            self.assertEqual(payload["summary"], {"high": 0, "medium": 0, "low": 0})
            self.assertEqual(payload["findings"], [])

    def test_workspace_audit_detects_missing_outer_items_and_repo_risks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "partial-ws"
            run_script(
                INIT_SCRIPT, str(target), "--mode", "new", "--name", "Partial",
                "--skip-openspec-cli", "--json",
            )
            (target / "02-tasks" / "01-任务看板.md").unlink()
            (target / "random-junk.txt").write_text("junk\n", encoding="utf-8")
            (target / "03-repo" / ".env").write_text("SECRET=1\n", encoding="utf-8")

            proc = run_script(AUDIT_SCRIPT, str(target), "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            payload = json.loads(proc.stdout)
            codes = {item["code"] for item in payload["findings"]}
            self.assertIn("MISSING_WORKSPACE_ITEMS", codes)
            self.assertIn("UNEXPECTED_OUTER_ENTRIES", codes)

    def test_messy_single_git_repo_detects_secrets_artifacts_clutter_and_large_files(self) -> None:
        if not shutil.which("git"):
            self.skipTest("git not installed")

        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "messy-repo"
            target.mkdir()
            subprocess.run(["git", "-C", str(target), "init", "-b", "main"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(target), "config", "user.name", "Tester"], check=True)
            subprocess.run(["git", "-C", str(target), "config", "user.email", "t@example.com"], check=True)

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

            subprocess.run(
                ["git", "-C", str(target), "add", "-f", ".env", ".env.example", "dist/bundle.js", "assets/big.bin"],
                check=True,
            )
            before_files = sorted(str(p.relative_to(target)) for p in target.rglob("*") if ".git" not in p.parts)

            proc = run_script(AUDIT_SCRIPT, str(target), "--max-file-mb", "0.1", "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            payload = json.loads(proc.stdout)

            codes = {item["code"] for item in payload["findings"]}
            for expected in (
                "TRACKED_SECRETS",
                "TRACKED_ARTIFACTS",
                "TRACKED_LARGE_FILES",
                "SUSPECT_ARCHIVE_DIRS",
                "ROOT_TEMP_FILES",
                "ROOT_LOOSE_DOCS",
                "MISSING_GITIGNORE_RULES",
                "AGENTS_MD_OVER_LIMIT",
                "MISSING_GOVERNANCE",
            ):
                self.assertIn(expected, codes)

            tracked_secrets = payload["github_hygiene"]["tracked"]["secrets"]
            self.assertIn(".env", tracked_secrets)
            self.assertNotIn(".env.example", tracked_secrets)

            after_files = sorted(str(p.relative_to(target)) for p in target.rglob("*") if ".git" not in p.parts)
            self.assertEqual(before_files, after_files)

    def test_non_ascii_main_path_flagged_in_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "中文工程目录"
            target.mkdir()
            (target / "src").mkdir()
            proc = run_script(AUDIT_SCRIPT, str(target), "--json")
            self.assertEqual(proc.returncode, 0)
            codes = {item["code"] for item in json.loads(proc.stdout)["findings"]}
            self.assertIn("NON_ASCII_MAIN_PATH", codes)

    def test_validation_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "nope"
            self.assertEqual(run_script(AUDIT_SCRIPT, str(missing), "--json").returncode, 1)
            existing = Path(tmp) / "ok"
            existing.mkdir()
            self.assertEqual(run_script(AUDIT_SCRIPT, str(existing), "--max-file-mb", "0", "--json").returncode, 1)


if __name__ == "__main__":
    unittest.main()
