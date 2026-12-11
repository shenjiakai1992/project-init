#!/usr/bin/env python3
"""Deterministic, idempotent two-layer workspace & repo initializer (Git + OpenSpec)."""

from __future__ import annotations

import argparse
import datetime
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
ASSETS_DIR = SKILL_ROOT / "assets"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from workspace_templates import (  # noqa: E402
    repo_initial_spec_files,
    workspace_sample_dirs,
    workspace_sample_files,
)

IGNORABLE_EMPTY_ENTRIES = {".DS_Store", "Thumbs.db", ".git"}
MANAGED_GITIGNORE_HEADER = "# project-init managed"
REQUIRED_GITIGNORE_LINES = [".tmp/", "openspec/changes/", ".DS_Store"]

WORKSPACE_RESERVED_NAMES = {"01-docs", "02-tasks", "03-repo", "04-worktrees"}

KNOWN_CODE_DIRS = [
    ("apps", "多端独立应用源码"),
    ("packages", "多端共享模块"),
    ("server", "云端后端服务"),
    ("src", "核心源码"),
    ("Sources", "核心源码"),
    ("app", "应用源码"),
    ("lib", "库源码"),
    ("tests", "自动化测试"),
    ("Tests", "自动化测试"),
    ("scripts", "辅助与构建脚本"),
    ("archive", "历史停更代码（只读归档）"),
]


def write_utf8_lf(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)


def read_template(name: str) -> str:
    tmpl_path = ASSETS_DIR / name
    if not tmpl_path.is_file():
        raise FileNotFoundError(f"缺少模板文件：{tmpl_path}")
    return tmpl_path.read_text(encoding="utf-8")


def render_template(content: str, values: Dict[str, str]) -> str:
    rendered = content
    for key, val in values.items():
        rendered = rendered.replace("{{" + key + "}}", val)
    return rendered


def format_inline_code(value: Optional[str], fallback: str) -> str:
    if not value or not value.strip():
        return f"`{fallback}`"
    text = value.strip()
    return text if "`" in text else f"`{text}`"


def is_ascii_path(path: Path) -> bool:
    return str(path).isascii()


def detect_existing_entries(target: Path, include_git: bool = False) -> List[str]:
    if not target.exists():
        return []
    skip = {".DS_Store", "Thumbs.db"} if include_git else IGNORABLE_EMPTY_ENTRIES
    entries = []
    for item in sorted(target.iterdir(), key=lambda p: p.name):
        if item.name in skip:
            continue
        entries.append(item.name + ("/" if item.is_dir() else ""))
    return entries


def detect_repo_code_dirs(repo_dir: Path, is_new: bool, layout: str) -> List[Tuple[str, str]]:
    if not is_new and repo_dir.exists():
        found = [(d, desc) for d, desc in KNOWN_CODE_DIRS if (repo_dir / d).is_dir()]
        if found:
            return found
        return [("现有源码目录", "沿用当前仓库既有源码布局")]
    if layout == "monorepo":
        return [
            ("apps", "各独立端应用源码（如手机端、Web 端）"),
            ("server", "云端接口服务（按需启用）"),
        ]
    return [("src", "核心源码（若使用框架脚手架，沿用其原生目录）"), ("tests", "自动化测试")]


def build_repo_directory_map(repo_dir: Path, is_new: bool, layout: str) -> str:
    lines: List[str] = []
    for dirname, desc in detect_repo_code_dirs(repo_dir, is_new, layout):
        label = dirname if dirname == "现有源码目录" else f"`{dirname}/`"
        lines.append(f"- {label}：{desc}")
    lines.append("- `openspec/specs/`：当前有效系统规格与定稿 UI 设计规范（进 Git）")
    lines.append("- `openspec/changes/`：大需求开发期变更单（不进 Git，归档至本地 `changes/archive/`）")
    lines.append("- `.tmp/`：临时调试脚本、截图与日志（不进 Git，用完即清）")
    return "\n".join(lines)


def build_readme_directory_table(repo_dir: Path, is_new: bool, layout: str) -> str:
    rows: List[str] = []
    for dirname, desc in detect_repo_code_dirs(repo_dir, is_new, layout):
        label = dirname if dirname == "现有源码目录" else f"`{dirname}/`"
        rows.append(f"| {label} | {desc} | 是 |")
    return "\n".join(rows)


def build_workspace_repo_table(repo_dir: Path, is_new: bool, layout: str) -> str:
    rows = [
        "| 目录 | 一句话说明 |",
        "| --- | --- |",
    ]
    for dirname, desc in detect_repo_code_dirs(repo_dir, is_new, layout):
        label = dirname if dirname == "现有源码目录" else f"`03-repo/{dirname}/`"
        rows.append(f"| {label} | {desc} |")
    rows.append("| `03-repo/openspec/specs/` | 当前已生效的系统规格与定稿 UI 设计规范（推 GitHub） |")
    rows.append("| `03-repo/openspec/changes/` | 进行中的 OpenSpec 变更单（仅本地，验收后移入 `archive/`） |")
    return "\n".join(rows)


def format_guardrails(guardrails: List[str]) -> str:
    cleaned = [item.strip() for item in guardrails if item and item.strip()]
    if not cleaned:
        return "- 保护用户原始输入数据，破坏性操作前先确认；异常提示面向使用者说清原因与下一步。"
    return "\n".join(f"- {item}" for item in cleaned)


def merge_gitignore_content(existing: str) -> Tuple[str, bool]:
    existing_lines = {line.strip() for line in existing.splitlines()}
    missing = [
        line
        for line in REQUIRED_GITIGNORE_LINES
        if line not in existing_lines and line.rstrip("/") not in existing_lines
    ]
    if not missing:
        return existing, False
    suffix = "\n" if existing and not existing.endswith("\n") else ""
    block_lines = missing if MANAGED_GITIGNORE_HEADER in existing_lines else [MANAGED_GITIGNORE_HEADER] + missing
    separator = "\n" if existing.strip() else ""
    updated = existing + suffix + separator + "\n".join(block_lines) + "\n"
    return updated, True


def run_cmd(args: List[str], cwd: Optional[Path] = None) -> Tuple[int, str, str]:
    proc = subprocess.run(
        args,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def git_dirty_files(repo_dir: Path) -> List[str]:
    if not (repo_dir / ".git").exists():
        return []
    git_bin = shutil.which("git")
    if not git_bin:
        return []
    rc, out, _ = run_cmd([git_bin, "-C", str(repo_dir), "status", "--porcelain"])
    if rc != 0 or not out:
        return []
    return [line for line in out.splitlines() if line.strip()]


def detect_git_remote(repo_dir: Path) -> Optional[str]:
    if not (repo_dir / ".git").exists():
        return None
    git_bin = shutil.which("git")
    if not git_bin:
        return None
    rc, out, _ = run_cmd([git_bin, "-C", str(repo_dir), "remote", "get-url", "origin"])
    return out if rc == 0 and out else None


def validate_args(args: argparse.Namespace) -> Optional[str]:
    if not args.name or not args.name.strip():
        return "项目名称 --name 不能为空。"
    if args.file_limit <= 0:
        return "--file-limit 必须是正整数。"
    if args.openspec_tools and any(c in args.openspec_tools for c in " \t\n;"):
        return "--openspec-tools 只允许 none、all 或逗号分隔的工具名。"
    return None


def ensure_file(
    path: Path,
    rel_label: str,
    content: str,
    dry_run: bool,
    force: bool,
    created: List[str],
    skipped: List[str],
) -> None:
    if not path.exists() or force:
        created.append(rel_label)
        if not dry_run:
            write_utf8_lf(path, content)
    else:
        skipped.append(rel_label)


def ensure_dir(
    path: Path,
    rel_label: str,
    dry_run: bool,
    created: List[str],
    skipped: List[str],
) -> None:
    if not path.exists():
        created.append(rel_label)
        if not dry_run:
            path.mkdir(parents=True, exist_ok=True)
    else:
        skipped.append(rel_label)


def init_repo_layer(
    repo_dir: Path,
    rel_prefix: str,
    is_new_repo: bool,
    args: argparse.Namespace,
    values: Dict[str, str],
    result: Dict[str, object],
) -> None:
    created: List[str] = result["created"]  # type: ignore[assignment]
    merged: List[str] = result["merged"]  # type: ignore[assignment]
    skipped: List[str] = result["skipped_existing"]  # type: ignore[assignment]
    warnings: List[str] = result["warnings"]  # type: ignore[assignment]

    def pref(rel: str) -> str:
        return f"{rel_prefix}{rel}"

    if not repo_dir.exists():
        created.append(pref("./") if rel_prefix else "./")
        if not args.dry_run:
            repo_dir.mkdir(parents=True, exist_ok=True)

    # 1. Code skeleton dirs (new mode only)
    if is_new_repo:
        code_gitkeeps = (
            ["apps/.gitkeep", "server/.gitkeep"]
            if args.layout == "monorepo"
            else ["src/.gitkeep", "tests/.gitkeep"]
        )
        for rel in code_gitkeeps:
            ensure_file(repo_dir / rel, pref(rel), "", args.dry_run, False, created, skipped)

    # 2. Local .tmp directory
    ensure_dir(repo_dir / ".tmp", pref(".tmp/"), args.dry_run, created, skipped)

    # 3. .gitignore (create or safe-merge)
    gitignore_path = repo_dir / ".gitignore"
    gitignore_template = read_template("gitignore.tmpl")
    if not gitignore_path.exists():
        created.append(pref(".gitignore"))
        if not args.dry_run:
            write_utf8_lf(gitignore_path, gitignore_template)
    else:
        old_gi = gitignore_path.read_text(encoding="utf-8")
        new_gi, changed = merge_gitignore_content(old_gi)
        if changed:
            merged.append(pref(".gitignore"))
            if not args.dry_run:
                write_utf8_lf(gitignore_path, new_gi)
        else:
            skipped.append(pref(".gitignore"))

    # 4. OpenSpec structure (CLI preferred, deterministic fallback when absent)
    openspec_cfg_content = render_template(read_template("openspec-config.yaml.tmpl"), values)
    openspec_dir = repo_dir / "openspec"
    openspec_cfg = openspec_dir / "config.yaml"
    openspec_cfg_existed = openspec_cfg.exists()
    openspec_bin = None if args.skip_openspec_cli else shutil.which("openspec")

    if openspec_dir.exists() and openspec_cfg_existed and not args.force:
        result["openspec_mode"] = "existing"
        skipped.append(pref("openspec/config.yaml"))
    elif openspec_bin:
        result["openspec_mode"] = "cli"
        if not openspec_cfg_existed or args.force:
            created.append(pref("openspec/config.yaml"))
        if not args.dry_run:
            rc, out, err = run_cmd(
                [
                    openspec_bin,
                    "init",
                    "--tools",
                    args.openspec_tools,
                    "--language",
                    "zh",
                    "--no-animation",
                    str(repo_dir),
                ]
            )
            if rc != 0:
                result["openspec_mode"] = "fallback"
                warnings.append(
                    f"openspec init 执行失败（退出码 {rc}），已自动降级为内置骨架：{err or out}"
                )
            if not openspec_cfg_existed or args.force:
                write_utf8_lf(openspec_cfg, openspec_cfg_content)
    else:
        result["openspec_mode"] = "fallback"
        if not args.skip_openspec_cli:
            warnings.append("未检测到 openspec CLI，已自动创建等价的 openspec/ 标准骨架与中文配置。")
        ensure_file(
            openspec_cfg,
            pref("openspec/config.yaml"),
            openspec_cfg_content,
            args.dry_run,
            args.force,
            created,
            skipped,
        )

    # Ensure local changes/archive directory & starter specs files
    ensure_dir(
        repo_dir / "openspec" / "changes" / "archive",
        pref("openspec/changes/archive/"),
        args.dry_run,
        created,
        skipped,
    )
    for rel, content in repo_initial_spec_files(
        values["PROJECT_NAME"], values["PROJECT_SUMMARY"], values["TODAY"]
    ).items():
        ensure_file(repo_dir / rel, pref(rel), content, args.dry_run, False, created, skipped)

    # 5. Repo AGENTS.md and README.md
    agents_content = render_template(read_template("AGENTS.md.tmpl"), values)
    readme_content = render_template(read_template("README.md.tmpl"), values)
    ensure_file(repo_dir / "AGENTS.md", pref("AGENTS.md"), agents_content, args.dry_run, args.force, created, skipped)
    ensure_file(repo_dir / "README.md", pref("README.md"), readme_content, args.dry_run, args.force, created, skipped)

    # 6. Optional alias entry file
    if args.alias_file:
        alias_name = Path(args.alias_file).name
        if alias_name != args.alias_file or alias_name in {"AGENTS.md", "README.md", ".gitignore"}:
            warnings.append(f"已忽略非法别名文件名：{args.alias_file}")
        else:
            ensure_file(repo_dir / alias_name, pref(alias_name), "@AGENTS.md\n", args.dry_run, args.force, created, skipped)

    # 7. Git init (when absent and not skipped)
    if not args.skip_git and not (repo_dir / ".git").exists():
        git_bin = shutil.which("git")
        if not git_bin:
            warnings.append("未检测到 git，已跳过仓库初始化。")
        else:
            result["git_initialized"] = True
            if not args.dry_run:
                rc, out, err = run_cmd([git_bin, "init"], cwd=repo_dir)
                if rc != 0:
                    result["git_initialized"] = False
                    warnings.append(f"git init 失败：{err or out}")

    if not args.dry_run:
        result["github_remote"] = detect_git_remote(repo_dir)


def init_workspace_outer(
    target: Path,
    args: argparse.Namespace,
    values: Dict[str, str],
    result: Dict[str, object],
) -> None:
    created: List[str] = result["created"]  # type: ignore[assignment]
    skipped: List[str] = result["skipped_existing"]  # type: ignore[assignment]

    outer_templates = [
        ("AGENTS.md", "workspace-AGENTS.md.tmpl", args.force),
        ("README.md", "workspace-README.md.tmpl", args.force),
        ("01-docs/00-目录说明与协作手册.md", "docs-handbook.md.tmpl", args.force),
        ("01-docs/01-项目待办.md", "docs-todo.md.tmpl", False),
        ("02-tasks/00-任务使用说明.md", "tasks-guide.md.tmpl", args.force),
        ("02-tasks/01-任务看板.md", "tasks-board.md.tmpl", False),
    ]
    for rel, tmpl_name, allow_force in outer_templates:
        rendered = render_template(read_template(tmpl_name), values)
        ensure_file(target / rel, rel, rendered, args.dry_run, allow_force, created, skipped)

    for rel, content in workspace_sample_files(values["PROJECT_NAME"], values["TODAY"]).items():
        ensure_file(target / rel, rel, content, args.dry_run, False, created, skipped)

    for rel_dir in workspace_sample_dirs():
        ensure_dir(target / rel_dir, rel_dir + "/", args.dry_run, created, skipped)


def plan_and_execute(args: argparse.Namespace) -> Tuple[int, Dict[str, object]]:
    target = Path(args.target).expanduser().resolve()
    today = datetime.date.today().isoformat()
    result: Dict[str, object] = {
        "status": "OK",
        "mode": args.mode,
        "structure": "workspace",
        "layout": args.layout,
        "target": str(target),
        "repo_dir": str(target / "03-repo"),
        "dry_run": args.dry_run,
        "moved_to_repo": [],
        "created": [],
        "merged": [],
        "skipped_existing": [],
        "openspec_mode": "unchanged",
        "git_initialized": False,
        "github_remote": None,
        "warnings": [],
        "next_steps": [],
    }

    moved_to_repo: List[str] = result["moved_to_repo"]  # type: ignore[assignment]
    warnings: List[str] = result["warnings"]  # type: ignore[assignment]
    next_steps: List[str] = result["next_steps"]  # type: ignore[assignment]

    if target.exists() and not target.is_dir():
        result["status"] = "ERROR"
        result["error"] = f"目标路径不是目录：{target}"
        return 1, result

    if args.mode in {"adopt", "wrap"} and not target.exists():
        result["status"] = "ERROR"
        result["error"] = f"{args.mode} 模式的目标目录不存在：{target}"
        return 1, result

    # Hard check: main path chain must be ASCII unless explicitly overridden
    if not is_ascii_path(target) and not args.allow_non_ascii_path:
        result["status"] = "ERROR"
        result["error"] = (
            f"主干路径包含非 ASCII（如中文）字符：{target}。"
            "为避免构建工具链、Git 与 OpenSpec 路径异常，请将项目外层目录放在纯英文路径下"
            "（旁支目录 01-docs/ 与 02-tasks/ 内部可自由使用中文）；如确认仅纯文档用途可传 --allow-non-ascii-path。"
        )
        return 1, result

    if args.mode == "new":
        existing_entries = detect_existing_entries(target)
        if existing_entries and not args.force:
            result["status"] = "NEEDS_CONFIRMATION"
            result["existing_entries"] = existing_entries[:20]
            result["message"] = (
                "目标目录非空，已停止以防混入旧文件。若要将已有单层代码仓库无损升级为两层工作区，"
                "请改用 --mode wrap；若已是工作区或仅需补齐治理壳，请改用 --mode adopt。"
            )
            return 2, result
        is_two_layer = True
        repo_dir = target / "03-repo"
        rel_prefix = "03-repo/"
        is_new_repo = True
    elif args.mode == "wrap":
        if (target / "03-repo").exists():
            result["status"] = "ERROR"
            result["error"] = "目标目录已存在 03-repo/，无需重复 wrap；请改用 --mode adopt 补齐缺口。"
            return 1, result
        dirty = git_dirty_files(target)
        if dirty and not args.allow_dirty:
            result["status"] = "NEEDS_CONFIRMATION"
            result["dirty_files"] = dirty[:20]
            result["message"] = (
                "检测到 Git 工作区存在未提交改动，已暂停 wrap 迁移以防影响进行中的开发任务。"
                "建议先提交/清理改动后再迁；如已确认安全，可显式传 --allow-dirty。"
            )
            return 2, result
        entries_to_move = sorted(
            [p for p in target.iterdir() if p.name not in {".DS_Store", "Thumbs.db"}],
            key=lambda p: p.name,
        )
        if not entries_to_move:
            result["status"] = "ERROR"
            result["error"] = "目标目录为空，没有可包裹的已有项目；请改用 --mode new。"
            return 1, result
        for item in entries_to_move:
            moved_to_repo.append(item.name + ("/" if item.is_dir() else ""))
        is_two_layer = True
        repo_dir = target / "03-repo"
        rel_prefix = "03-repo/"
        is_new_repo = False
    else:
        # adopt mode: auto-detect existing two-layer workspace vs legacy single-layer repo
        is_two_layer = (target / "03-repo").is_dir()
        if is_two_layer:
            repo_dir = target / "03-repo"
            rel_prefix = "03-repo/"
        else:
            result["structure"] = "single-repo"
            result["repo_dir"] = str(target)
            repo_dir = target
            rel_prefix = ""
        is_new_repo = False

    # Inspect repo layout BEFORE moving in wrap dry-run (so tables reflect actual dirs)
    inspect_dir = target if (args.mode == "wrap" and args.dry_run) else repo_dir
    if args.mode == "wrap" and not args.dry_run:
        repo_dir.mkdir(parents=True, exist_ok=True)
        for item in list(target.iterdir()):
            if item.name in {"03-repo", ".DS_Store", "Thumbs.db"}:
                continue
            shutil.move(str(item), str(repo_dir / item.name))
        inspect_dir = repo_dir

    layout_desc = (
        "monorepo（多端应用在 apps/，云端服务在 server/）"
        if args.layout == "monorepo"
        else "single（单端应用，默认 src/ 与 tests/ 或沿用框架原生目录）"
    )
    values = {
        "PROJECT_NAME": args.name.strip(),
        "WORKSPACE_DIR_NAME": target.name,
        "PROJECT_SUMMARY": (args.summary or "待补充一句话项目目标。").strip(),
        "TODAY": today,
        "DIRECTORY_MAP": build_repo_directory_map(inspect_dir, is_new_repo, args.layout),
        "README_DIRECTORY_TABLE": build_readme_directory_table(inspect_dir, is_new_repo, args.layout),
        "REPO_TOP_DIR_TABLE": build_workspace_repo_table(inspect_dir, is_new_repo, args.layout),
        "BUSINESS_GUARDRAILS": format_guardrails(args.guardrail or []),
        "RUN_CMD": (args.run_cmd or "<待补充运行命令>").strip(),
        "QUICK_TEST": format_inline_code(args.quick_test, "<待补充秒级局部快测命令>"),
        "FULL_TEST": format_inline_code(args.full_test, "<待补充全量或端到端重测命令，无则写无>"),
        "MERGE_GATE": format_inline_code(args.merge_gate, "<待补充合并前完整检查与构建命令>"),
        "HIGH_RISK": format_inline_code(args.high_risk, "<待补充高风险目录，如存储/鉴权/打包脚本>"),
        "DO_NOT_EDIT": format_inline_code(args.do_not_edit, "无（生成代码或第三方目录写在这里）"),
        "FILE_LIMIT": str(args.file_limit),
        "LAYOUT_DESC": layout_desc,
    }

    if not target.exists():
        result["created"].append("./")  # type: ignore[attr-defined]
        if not args.dry_run:
            target.mkdir(parents=True, exist_ok=True)

    # In wrap --dry-run, inspect against existing target for skipped/merged preview without writing
    if args.mode == "wrap" and args.dry_run:
        result["openspec_mode"] = "existing" if (target / "openspec" / "config.yaml").is_file() else (
            "cli" if (not args.skip_openspec_cli and shutil.which("openspec")) else "fallback"
        )
        result["github_remote"] = detect_git_remote(target)
        # Preview outer workspace creation
        init_workspace_outer(target, args, values, result)
        # Preview key repo governance checks
        gi_path = target / ".gitignore"
        if not gi_path.exists():
            result["created"].append("03-repo/.gitignore")  # type: ignore[attr-defined]
        else:
            _, changed = merge_gitignore_content(gi_path.read_text(encoding="utf-8"))
            if changed:
                result["merged"].append("03-repo/.gitignore")  # type: ignore[attr-defined]
            else:
                result["skipped_existing"].append("03-repo/.gitignore")  # type: ignore[attr-defined]
        for fname in ("AGENTS.md", "README.md"):
            if (target / fname).exists() and not args.force:
                result["skipped_existing"].append(f"03-repo/{fname}")  # type: ignore[attr-defined]
            else:
                result["created"].append(f"03-repo/{fname}")  # type: ignore[attr-defined]
    else:
        init_repo_layer(repo_dir, rel_prefix, is_new_repo, args, values, result)
        if is_two_layer:
            init_workspace_outer(target, args, values, result)

    # Suggested next steps
    if not result.get("github_remote"):
        next_steps.append(
            f"提醒关联 GitHub：在 {rel_prefix or './'} 创建首个提交并绑定 GitHub 远端仓库后推送。"
        )
    if args.mode == "adopt" and not is_two_layer:
        next_steps.append("当前为传统单层仓库；如需升级为 01-docs/02-tasks/03-repo/04-worktrees 两层工作区，可先提交改动后运行 --mode wrap。")
    next_steps.append("新需求或想法先记入 01-docs/01-项目待办.md，正式开工时在 02-tasks/ 照 _示例模板/ 建任务目录并登记到 01-任务看板.md。")
    if not result.get("warnings"):
        pass

    return 0, result


def format_human(result: Dict[str, object]) -> str:
    status = result.get("status")
    if status == "ERROR":
        return f"错误：{result.get('error', '未知错误')}"
    if status == "NEEDS_CONFIRMATION":
        items = result.get("dirty_files") or result.get("existing_entries") or []
        return f"需确认：{result.get('message')}\n涉及条目：{', '.join(items)}"  # type: ignore[arg-type]

    prefix = "【预览模式，未写入磁盘】" if result.get("dry_run") else "初始化完成"
    lines = [
        f"{prefix}：{result['target']}",
        f"- 模式：{result['mode']} / 结构：{result['structure']} / 布局：{result['layout']} / OpenSpec：{result['openspec_mode']}",
    ]
    moved = result.get("moved_to_repo") or []
    created = result.get("created") or []
    merged = result.get("merged") or []
    skipped = result.get("skipped_existing") or []
    if moved:
        lines.append(f"- 迁入 03-repo/：{', '.join(moved)}")  # type: ignore[arg-type]
    if created:
        lines.append(f"- 新建/写入（共 {len(created)} 项）：{', '.join(created[:12])}" + (" ..." if len(created) > 12 else ""))  # type: ignore[arg-type]
    if merged:
        lines.append(f"- 安全合并：{', '.join(merged)}")  # type: ignore[arg-type]
    if skipped:
        lines.append(f"- 已存在跳过（共 {len(skipped)} 项）：{', '.join(skipped[:8])}" + (" ..." if len(skipped) > 8 else ""))  # type: ignore[arg-type]
    if result.get("git_initialized"):
        lines.append("- Git：已在代码仓执行 git init（未自动提交）")
    remote = result.get("github_remote")
    lines.append(f"- GitHub 远端：{remote or '未配置（建议初始化后尽快关联并推送）'}")
    for warn in result.get("warnings") or []:  # type: ignore[union-attr]
        lines.append(f"- 提示：{warn}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="初始化标准两层项目工作区（01-docs/02-tasks/03-repo/04-worktrees），或将已有代码仓无损迁入/补齐。"
    )
    parser.add_argument("target", help="目标项目目录路径（主干路径需纯英文）")
    parser.add_argument(
        "--mode",
        choices=["new", "adopt", "wrap"],
        default="new",
        help="new=空目录新建两层工作区；wrap=将已有单层仓库无损包入 03-repo/；adopt=已有工作区或单层仓无损补齐",
    )
    parser.add_argument(
        "--layout",
        choices=["single", "monorepo"],
        default="single",
        help="single=单端结构（src/tests）；monorepo=多端结构（apps/server）",
    )
    parser.add_argument("--name", required=True, help="项目名称")
    parser.add_argument("--summary", default="", help="一句话项目简介")
    parser.add_argument("--run-cmd", default="", help="本地运行命令")
    parser.add_argument("--quick-test", default="", help="秒级局部快测命令")
    parser.add_argument("--full-test", default="", help="全量或端到端重测命令")
    parser.add_argument("--merge-gate", default="", help="合并前门禁或构建命令")
    parser.add_argument("--high-risk", default="", help="高风险目录或路径模式")
    parser.add_argument("--do-not-edit", default="", help="禁止手改目录")
    parser.add_argument("--file-limit", type=int, default=500, help="单文件代码行数上限（默认 500）")
    parser.add_argument("--guardrail", action="append", default=[], help="项目业务红线，可多次传入")
    parser.add_argument("--alias-file", default="", help="可选：在代码仓根目录创建单行 @AGENTS.md 引用文件")
    parser.add_argument("--openspec-tools", default="none", help="传给 openspec init --tools 的值（默认 none）")
    parser.add_argument("--skip-openspec-cli", action="store_true", help="跳过 openspec CLI，直接用内置模板")
    parser.add_argument("--skip-git", action="store_true", help="跳过 git init")
    parser.add_argument("--allow-dirty", action="store_true", help="wrap 模式允许在 Git 工作区存在未提交改动时继续")
    parser.add_argument("--allow-non-ascii-path", action="store_true", help="允许主干路径包含非 ASCII 字符（不推荐）")
    parser.add_argument("--force", action="store_true", help="允许覆盖已存在的治理模板文件")
    parser.add_argument("--dry-run", action="store_true", help="仅预览将要执行的动作，不写磁盘")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出结构化结果")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    err = validate_args(args)
    if err:
        payload = {"status": "ERROR", "error": err}
        print(json.dumps(payload, ensure_ascii=False, indent=2) if args.json else f"错误：{err}")
        return 1

    code, result = plan_and_execute(args)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(format_human(result))
    return code


if __name__ == "__main__":
    sys.exit(main())
