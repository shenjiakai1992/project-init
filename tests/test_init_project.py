#!/usr/bin/env python3
"""Regression tests for scripts/init_project.py."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = SKILL_ROOT / "scripts" / "init_project.py"


def run_init(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class InitProjectTests(unittest.TestCase):
    def test_new_single_project_with_fallback_and_git(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "demo-app"
            proc = run_init(
                str(target),
                "--mode",
                "new",
                "--layout",
                "single",
                "--name",
                "示例应用",
                "--summary",
                "验证单端初始化骨架。",
                "--guardrail",
                "只读源文件，禁止修改原图",
                "--quick-test",
                "pytest tests/ -q",
                "--merge-gate",
                "pytest && npm run build",
                "--high-risk",
                "src/storage/**",
                "--skip-openspec-cli",
                "--json",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["status"], "OK")
            self.assertEqual(payload["openspec_mode"], "fallback")
            self.assertTrue((target / "AGENTS.md").is_file())
            self.assertTrue((target / "README.md").is_file())
            self.assertTrue((target / ".gitignore").is_file())
            self.assertTrue((target / ".tmp").is_dir())
            self.assertFalse((target / ".tmp" / ".gitkeep").exists())
            self.assertTrue((target / "src" / ".gitkeep").is_file())
            self.assertTrue((target / "tests" / ".gitkeep").is_file())
            self.assertTrue((target / "openspec" / "config.yaml").is_file())
            self.assertTrue((target / "openspec" / "specs" / ".gitkeep").is_file())
            self.assertTrue((target / "openspec" / "changes" / "archive" / ".gitkeep").is_file())
            if shutil.which("git"):
                self.assertTrue((target / ".git").is_dir())

            agents_text = (target / "AGENTS.md").read_text(encoding="utf-8")
            self.assertLessEqual(len(agents_text.splitlines()), 80)
            self.assertIn("## 研发工作流（OpenSpec 单主线）", agents_text)
            self.assertIn("## 开发约定（oil-dev）", agents_text)
            self.assertIn("`pytest tests/ -q`", agents_text)
            self.assertIn("只读源文件，禁止修改原图", agents_text)
            self.assertNotIn("`oil-explore`", agents_text)
            self.assertNotIn("`oil-plan`", agents_text)

            readme_text = (target / "README.md").read_text(encoding="utf-8")
            self.assertIn("## 目录地图（什么放哪里）", readme_text)
            self.assertIn("是否上传 GitHub", readme_text)
            self.assertIn("## 新手开发 SOP", readme_text)
            self.assertIn("上传 GitHub 前 30 秒自检", readme_text)
            self.assertIn("| `src/` |", readme_text)

            cfg_text = (target / "openspec" / "config.yaml").read_text(encoding="utf-8")
            self.assertIn("Language: zh", cfg_text)
            self.assertIn("我替你做的假设", cfg_text)

    def test_new_monorepo_layout_avoids_empty_packages(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "multi-app"
            proc = run_init(
                str(target),
                "--mode",
                "new",
                "--layout",
                "monorepo",
                "--name",
                "多端工作台",
                "--skip-openspec-cli",
                "--skip-git",
                "--json",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            self.assertTrue((target / "apps" / ".gitkeep").is_file())
            self.assertFalse((target / "packages").exists())
            self.assertFalse((target / "src").exists())

    def test_new_mode_blocks_non_empty_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "existing"
            target.mkdir()
            (target / "main.py").write_text("print('hi')\n", encoding="utf-8")

            proc = run_init(
                str(target),
                "--mode",
                "new",
                "--name",
                "冲突项目",
                "--skip-openspec-cli",
                "--skip-git",
                "--json",
            )
            self.assertEqual(proc.returncode, 2)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["status"], "NEEDS_CONFIRMATION")
            self.assertIn("main.py", payload["existing_entries"])
            self.assertFalse((target / "AGENTS.md").exists())

    def test_adopt_preserves_existing_files_and_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "legacy-swift"
            (target / "Sources").mkdir(parents=True)
            (target / "Sources" / "App.swift").write_text("// swift\n", encoding="utf-8")
            original_readme = "# Keep My Existing README\n"
            (target / "README.md").write_text(original_readme, encoding="utf-8")
            (target / ".gitignore").write_text("*.xcuserdata\n", encoding="utf-8")

            proc1 = run_init(
                str(target),
                "--mode",
                "adopt",
                "--name",
                "Swift 工具",
                "--skip-openspec-cli",
                "--skip-git",
                "--json",
            )
            self.assertEqual(proc1.returncode, 0, proc1.stderr or proc1.stdout)
            p1 = json.loads(proc1.stdout)
            self.assertIn("README.md", p1["skipped_existing"])
            self.assertIn(".gitignore", p1["merged"])
            self.assertEqual((target / "README.md").read_text(encoding="utf-8"), original_readme)
            self.assertFalse((target / "src").exists())

            gi_text = (target / ".gitignore").read_text(encoding="utf-8")
            self.assertIn("*.xcuserdata", gi_text)
            self.assertIn(".tmp/", gi_text)

            agents_text = (target / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("`Sources/`", agents_text)

            # Second run must be completely idempotent
            proc2 = run_init(
                str(target),
                "--mode",
                "adopt",
                "--name",
                "Swift 工具",
                "--skip-openspec-cli",
                "--skip-git",
                "--json",
            )
            self.assertEqual(proc2.returncode, 0, proc2.stderr or proc2.stdout)
            p2 = json.loads(proc2.stdout)
            self.assertEqual(p2["created"], [])
            self.assertEqual(p2["merged"], [])
            self.assertEqual((target / ".gitignore").read_text(encoding="utf-8"), gi_text)

    def test_dry_run_makes_no_filesystem_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "preview-only"
            proc = run_init(
                str(target),
                "--mode",
                "new",
                "--name",
                "仅预览",
                "--skip-openspec-cli",
                "--dry-run",
                "--json",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            payload = json.loads(proc.stdout)
            self.assertTrue(payload["dry_run"])
            self.assertFalse(target.exists())

    def test_real_openspec_cli_project_local_mode(self) -> None:
        if not shutil.which("openspec"):
            self.skipTest("openspec CLI not installed in test environment")
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "cli-check"
            proc = run_init(
                str(target),
                "--mode",
                "new",
                "--name",
                "CLI 联动测试",
                "--openspec-tools",
                "none",
                "--skip-git",
                "--json",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["openspec_mode"], "cli")
            self.assertTrue((target / "openspec" / "config.yaml").is_file())
            self.assertIn("我替你做的假设", (target / "openspec" / "config.yaml").read_text(encoding="utf-8"))

    def test_validation_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does-not-exist"
            proc = run_init(str(missing), "--mode", "adopt", "--name", "不存在", "--json")
            self.assertEqual(proc.returncode, 1)
            self.assertEqual(json.loads(proc.stdout)["status"], "ERROR")

            proc2 = run_init(str(missing), "--mode", "new", "--name", "   ", "--json")
            self.assertEqual(proc2.returncode, 1)
            self.assertEqual(json.loads(proc2.stdout)["status"], "ERROR")


if __name__ == "__main__":
    unittest.main()
