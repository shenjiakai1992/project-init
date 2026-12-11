#!/usr/bin/env python3
"""Regression tests for scripts/init_project.py (two-layer workspace, wrap, adopt)."""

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
    def test_new_two_layer_single_workspace_complete_and_clean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "demo-app"
            proc = run_init(
                str(target),
                "--mode", "new",
                "--layout", "single",
                "--name", "DemoApp",
                "--summary", "验证单端两层工作区初始化。",
                "--guardrail", "只读源文件，禁止修改原图",
                "--quick-test", "pytest tests/ -q",
                "--merge-gate", "pytest && npm run build",
                "--high-risk", "src/storage/**",
                "--skip-openspec-cli",
                "--json",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["status"], "OK")
            self.assertEqual(payload["structure"], "workspace")
            self.assertEqual(payload["openspec_mode"], "fallback")
            self.assertIsNone(payload["github_remote"])
            self.assertTrue(any("GitHub" in s for s in payload["next_steps"]))

            # Outer workspace files & dirs
            self.assertTrue((target / "AGENTS.md").is_file())
            self.assertTrue((target / "README.md").is_file())
            self.assertTrue((target / "01-docs" / "00-目录说明与协作手册.md").is_file())
            self.assertTrue((target / "01-docs" / "01-项目待办.md").is_file())
            self.assertTrue((target / "01-docs" / "_示例-业务资料.md").is_file())
            self.assertTrue((target / "02-tasks" / "00-任务使用说明.md").is_file())
            self.assertTrue((target / "02-tasks" / "01-任务看板.md").is_file())
            self.assertTrue((target / "02-tasks" / "_archive").is_dir())
            self.assertTrue((target / "04-worktrees").is_dir())

            # All 4 sample task templates present
            for tpl in ("1-开发示例", "2-设计示例", "3-运营示例", "4-思考示例"):
                self.assertTrue((target / "02-tasks" / "_示例模板" / tpl).is_dir())
            self.assertTrue((target / "02-tasks" / "_示例模板" / "1-开发示例" / "03-原型相关" / "README.md").is_file())
            self.assertTrue((target / "02-tasks" / "_示例模板" / "2-设计示例" / "03-图片素材" / "A类-参考图").is_dir())
            self.assertTrue((target / "02-tasks" / "_示例模板" / "2-设计示例" / "03-图片素材" / "C类-选定成品").is_dir())

            # Inner 03-repo structure
            repo = target / "03-repo"
            self.assertTrue((repo / "AGENTS.md").is_file())
            self.assertTrue((repo / "README.md").is_file())
            self.assertTrue((repo / ".gitignore").is_file())
            self.assertTrue((repo / ".tmp").is_dir())
            self.assertTrue((repo / "src" / ".gitkeep").is_file())
            self.assertTrue((repo / "tests" / ".gitkeep").is_file())
            self.assertTrue((repo / "openspec" / "config.yaml").is_file())
            self.assertTrue((repo / "openspec" / "specs" / "roadmap.md").is_file())
            self.assertTrue((repo / "openspec" / "specs" / "design" / "README.md").is_file())
            self.assertTrue((repo / "openspec" / "changes" / "archive").is_dir())
            if shutil.which("git"):
                self.assertTrue((repo / ".git").is_dir())
                self.assertFalse((target / ".git").exists())

            # Line limits & key constraints in both AGENTS.md + openspec/config.yaml
            outer_agents = (target / "AGENTS.md").read_text(encoding="utf-8")
            repo_agents = (repo / "AGENTS.md").read_text(encoding="utf-8")
            cfg_text = (repo / "openspec" / "config.yaml").read_text(encoding="utf-8")
            gi_text = (repo / ".gitignore").read_text(encoding="utf-8")

            self.assertLessEqual(len(outer_agents.splitlines()), 80)
            self.assertLessEqual(len(repo_agents.splitlines()), 80)
            self.assertIn("主干路径全英文", outer_agents)
            self.assertIn("严禁跳过任意产物", outer_agents)
            self.assertIn("严禁跳过任意产物", repo_agents)
            self.assertIn("严禁跳过任意产物", cfg_text)
            self.assertIn("04-worktrees", outer_agents)
            self.assertIn("openspec/changes/", gi_text)
            self.assertIn("`pytest tests/ -q`", repo_agents)
            self.assertIn("只读源文件，禁止修改原图", repo_agents)

    def test_new_monorepo_layout_creates_apps_and_server(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "multi-app"
            proc = run_init(
                str(target),
                "--mode", "new",
                "--layout", "monorepo",
                "--name", "MultiApp",
                "--skip-openspec-cli",
                "--skip-git",
                "--json",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            self.assertTrue((target / "03-repo" / "apps" / ".gitkeep").is_file())
            self.assertTrue((target / "03-repo" / "server" / ".gitkeep").is_file())
            self.assertFalse((target / "03-repo" / "src").exists())

    def test_non_ascii_main_path_blocked_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "中文项目名"
            proc = run_init(
                str(target),
                "--mode", "new",
                "--name", "Test",
                "--skip-openspec-cli",
                "--skip-git",
                "--json",
            )
            self.assertEqual(proc.returncode, 1)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["status"], "ERROR")
            self.assertIn("非 ASCII", payload["error"])
            self.assertFalse(target.exists())

    def test_wrap_migrates_existing_git_repo_losslessly_and_guards_dirty_tree(self) -> None:
        if not shutil.which("git"):
            self.skipTest("git not installed")
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "legacy-project"
            (target / "apps" / "mobile").mkdir(parents=True)
            (target / "apps" / "mobile" / "main.kt").write_text("fun main() {}\n", encoding="utf-8")
            (target / "README.md").write_text("# Original Repo README\n", encoding="utf-8")
            (target / ".gitignore").write_text("*.apk\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(target), "init", "-b", "main"], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(target), "config", "user.name", "Tester"], check=True)
            subprocess.run(["git", "-C", str(target), "config", "user.email", "t@example.com"], check=True)
            subprocess.run(["git", "-C", str(target), "add", "."], check=True)
            subprocess.run(["git", "-C", str(target), "commit", "-m", "initial"], check=True, capture_output=True)

            # Dirty file should trigger NEEDS_CONFIRMATION
            (target / "uncommitted.txt").write_text("wip\n", encoding="utf-8")
            dirty_proc = run_init(
                str(target), "--mode", "wrap", "--layout", "monorepo",
                "--name", "LegacyProject", "--skip-openspec-cli", "--json",
            )
            self.assertEqual(dirty_proc.returncode, 2)
            self.assertEqual(json.loads(dirty_proc.stdout)["status"], "NEEDS_CONFIRMATION")

            # Clean dirty file, dry-run must not modify filesystem
            (target / "uncommitted.txt").unlink()
            dry_proc = run_init(
                str(target), "--mode", "wrap", "--layout", "monorepo",
                "--name", "LegacyProject", "--skip-openspec-cli", "--dry-run", "--json",
            )
            self.assertEqual(dry_proc.returncode, 0, dry_proc.stderr or dry_proc.stdout)
            dry_payload = json.loads(dry_proc.stdout)
            self.assertIn("apps/", dry_payload["moved_to_repo"])
            self.assertFalse((target / "03-repo").exists())

            # Real wrap execution
            wrap_proc = run_init(
                str(target), "--mode", "wrap", "--layout", "monorepo",
                "--name", "LegacyProject", "--skip-openspec-cli", "--json",
            )
            self.assertEqual(wrap_proc.returncode, 0, wrap_proc.stderr or wrap_proc.stdout)
            repo = target / "03-repo"
            self.assertTrue((repo / ".git").is_dir())
            self.assertTrue((repo / "apps" / "mobile" / "main.kt").is_file())
            self.assertEqual((repo / "README.md").read_text(encoding="utf-8"), "# Original Repo README\n")
            self.assertTrue((target / "01-docs" / "00-目录说明与协作手册.md").is_file())
            self.assertTrue((target / "02-tasks" / "01-任务看板.md").is_file())
            self.assertTrue((target / "04-worktrees").is_dir())
            self.assertIn("03-repo/apps/", (target / "README.md").read_text(encoding="utf-8"))

            # Git history preserved inside 03-repo
            log = subprocess.run(
                ["git", "-C", str(repo), "log", "--oneline"], capture_output=True, text=True, check=True
            )
            self.assertIn("initial", log.stdout)

            # Merged .gitignore keeps old rule + adds openspec/changes/
            gi = (repo / ".gitignore").read_text(encoding="utf-8")
            self.assertIn("*.apk", gi)
            self.assertIn("openspec/changes/", gi)

            # Re-running adopt on wrapped workspace is completely idempotent
            adopt_proc = run_init(
                str(target), "--mode", "adopt", "--layout", "monorepo",
                "--name", "LegacyProject", "--skip-openspec-cli", "--json",
            )
            self.assertEqual(adopt_proc.returncode, 0, adopt_proc.stderr or adopt_proc.stdout)
            adopt_payload = json.loads(adopt_proc.stdout)
            self.assertEqual(adopt_payload["structure"], "workspace")
            self.assertEqual(adopt_payload["created"], [])
            self.assertEqual(adopt_payload["merged"], [])

    def test_adopt_single_repo_remains_backward_compatible(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "legacy-swift"
            (target / "Sources").mkdir(parents=True)
            (target / "Sources" / "App.swift").write_text("// swift\n", encoding="utf-8")
            (target / "README.md").write_text("# Keep Me\n", encoding="utf-8")

            proc = run_init(
                str(target), "--mode", "adopt", "--name", "SwiftTool",
                "--skip-openspec-cli", "--skip-git", "--json",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["structure"], "single-repo")
            self.assertEqual((target / "README.md").read_text(encoding="utf-8"), "# Keep Me\n")
            self.assertTrue((target / "AGENTS.md").is_file())
            self.assertIn("`Sources/`", (target / "AGENTS.md").read_text(encoding="utf-8"))

    def test_dry_run_makes_no_filesystem_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "preview-only"
            proc = run_init(
                str(target), "--mode", "new", "--name", "PreviewOnly",
                "--skip-openspec-cli", "--dry-run", "--json",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            self.assertFalse(target.exists())

    def test_real_openspec_cli_in_two_layer_workspace(self) -> None:
        if not shutil.which("openspec"):
            self.skipTest("openspec CLI not installed in test environment")
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "cli-check"
            proc = run_init(
                str(target), "--mode", "new", "--name", "CLICheck",
                "--openspec-tools", "none", "--skip-git", "--json",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["openspec_mode"], "cli")
            cfg = (target / "03-repo" / "openspec" / "config.yaml").read_text(encoding="utf-8")
            self.assertIn("严禁跳过任意产物", cfg)

    def test_validation_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "does-not-exist"
            self.assertEqual(run_init(str(missing), "--mode", "adopt", "--name", "X", "--json").returncode, 1)
            self.assertEqual(run_init(str(missing), "--mode", "wrap", "--name", "X", "--json").returncode, 1)
            self.assertEqual(run_init(str(missing), "--mode", "new", "--name", "   ", "--json").returncode, 1)


if __name__ == "__main__":
    unittest.main()
