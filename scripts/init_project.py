#!/usr/bin/env python3
"""Deterministic, idempotent project governance initializer (Git + OpenSpec + oil-dev)."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
ASSETS_DIR = SKILL_ROOT / "assets"

IGNORABLE_EMPTY_ENTRIES = {".DS_Store", "Thumbs.db", ".git"}
MANAGED_GITIGNORE_HEADER = "# project-init managed"
REQUIRED_GITIGNORE_LINES = [".tmp/", ".DS_Store"]

KNOWN_CODE_DIRS = [
    ("apps", "多端独立应用源码"),
    ("packages", "多端共享模块"),
    ("src", "核心源码"),
    ("Sources", "核心源码"),
    ("app", "应用源码"),
    ("lib", "库源码"),
    ("tests", "自动化测试"),
    ("Tests", "自动化测试"),
    ("scripts", "辅助与构建脚本"),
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
    if "`" in text:
        return text
    return f"`{text}`"


def detect_existing_entries(target: Path) -> List[str]:
    if not target.exists():
        return []
    entries = []
    for item in sorted(target.iterdir(), key=lambda p: p.name):
        if item.name in IGNORABLE_EMPTY_ENTRIES:
            continue
        entries.append(item.name + ("/" if item.is_dir() else ""))
    return entries


def build_directory_map(target: Path, mode: str, layout: str) -> str:
    lines: List[str] = []
    if mode == "adopt" and target.exists():
        found_code = False
        for dirname, desc in KNOWN_CODE_DIRS:
            if (target / dirname).is_dir():
                lines.append(f"- `{dirname}/`：{desc}")
                found_code = True
        if not found_code:
            lines.append("- 代码目录：沿用当前仓库既有源码布局")
    elif layout == "monorepo":
        lines.append("- `apps/`：各独立端应用源码（如 `web/`、`api/`、`mobile/`）")
        lines.append("- `packages/`：多端共享模块（有实际复用需求时再新建）")
    else:
        lines.append("- `src/`：核心源码（若使用框架脚手架，沿用其原生目录）")
        lines.append("- `tests/`：自动化测试")

    lines.append("- `openspec/specs/`：当前有效系统规格（全局说明书）")
    lines.append("- `openspec/changes/`：进行中任务的隔离盒（归档后清空）")
    lines.append("- `.tmp/`：临时调试脚本、截图与日志隔离区（不进 Git，任务完即删）")
    return "\n".join(lines)


def build_readme_directory_table(target: Path, mode: str, layout: str) -> str:
    rows: List[str] = []
    if mode == "adopt" and target.exists():
        for dirname, desc in KNOWN_CODE_DIRS:
            if (target / dirname).is_dir():
                rows.append(f"| `{dirname}/` | {desc} | 是 |")
        if not rows:
            rows.append("| 现有源码目录 | 沿用当前仓库既有源码布局 | 是 |")
    elif layout == "monorepo":
        rows.append("| `apps/` | 各独立端应用源码（如 `web/`、`api/`、`mobile/`） | 是 |")
        rows.append("| `packages/` | 多端共享模块（有实际复用需求时再新建） | 是 |")
    else:
        rows.append("| `src/` | 核心源码（若使用框架脚手架，沿用其原生目录） | 是 |")
        rows.append("| `tests/` | 自动化测试 | 是 |")
    return "\n".join(rows)


def format_guardrails(guardrails: List[str]) -> str:
    cleaned = [item.strip() for item in guardrails if item and item.strip()]
    if not cleaned:
        return "- 保护用户原始输入数据，破坏性操作前先确认；异常提示面向使用者说清原因与下一步。"
    return "\n".join(f"- {item}" for item in cleaned)


def merge_gitignore_content(existing: str) -> Tuple[str, bool]:
    existing_lines = {line.strip() for line in existing.splitlines()}
    missing = [line for line in REQUIRED_GITIGNORE_LINES if line not in existing_lines]
    if not missing:
        return existing, False
    suffix = "\n" if existing and not existing.endswith("\n") else ""
    block_lines = [MANAGED_GITIGNORE_HEADER] + missing
    if MANAGED_GITIGNORE_HEADER in existing_lines:
        block_lines = missing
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


def validate_args(args: argparse.Namespace) -> Optional[str]:
    if not args.name or not args.name.strip():
        return "项目名称 --name 不能为空。"
    if args.file_limit <= 0:
        return "--file-limit 必须是正整数。"
    if args.openspec_tools and any(c in args.openspec_tools for c in " \t\n;"):
        return "--openspec-tools 只允许 none、all 或逗号分隔的工具名。"
    return None


def plan_and_execute(args: argparse.Namespace) -> Tuple[int, Dict[str, object]]:
    target = Path(args.target).expanduser().resolve()
    result: Dict[str, object] = {
        "status": "OK",
        "mode": args.mode,
        "layout": args.layout,
        "target": str(target),
        "dry_run": args.dry_run,
        "created": [],
        "merged": [],
        "skipped_existing": [],
        "openspec_mode": "unchanged",
        "git_initialized": False,
        "warnings": [],
        "next_steps": [],
    }

    created: List[str] = result["created"]  # type: ignore[assignment]
    merged: List[str] = result["merged"]  # type: ignore[assignment]
    skipped: List[str] = result["skipped_existing"]  # type: ignore[assignment]
    warnings: List[str] = result["warnings"]  # type: ignore[assignment]
    next_steps: List[str] = result["next_steps"]  # type: ignore[assignment]

    if args.mode == "adopt" and not target.exists():
        result["status"] = "ERROR"
        result["error"] = f"接入模式的目标目录不存在：{target}"
        return 1, result

    if target.exists() and not target.is_dir():
        result["status"] = "ERROR"
        result["error"] = f"目标路径不是目录：{target}"
        return 1, result

    existing_entries = detect_existing_entries(target)
    if args.mode == "new" and existing_entries and not args.force:
        result["status"] = "NEEDS_CONFIRMATION"
        result["existing_entries"] = existing_entries[:20]
        result["message"] = (
            "目标目录非空，已停止以防混入旧文件。若要为已有代码库补齐规范治理壳，"
            "请改用 --mode adopt；若确需覆盖治理文件，请在确认后显式传 --force。"
        )
        return 2, result

    layout_desc = (
        "monorepo（多端应用在 apps/，共享模块按需放 packages/）"
        if args.layout == "monorepo"
        else "single（单端应用，默认 src/ 与 tests/ 或沿用框架原生目录）"
    )
    directory_map = build_directory_map(target, args.mode, args.layout)
    readme_directory_table = build_readme_directory_table(target, args.mode, args.layout)

    values = {
        "PROJECT_NAME": args.name.strip(),
        "PROJECT_SUMMARY": (args.summary or "待补充一句话项目目标。").strip(),
        "DIRECTORY_MAP": directory_map,
        "README_DIRECTORY_TABLE": readme_directory_table,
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

    agents_content = render_template(read_template("AGENTS.md.tmpl"), values)
    readme_content = render_template(read_template("README.md.tmpl"), values)
    openspec_cfg_content = render_template(read_template("openspec-config.yaml.tmpl"), values)
    gitignore_template = read_template("gitignore.tmpl")

    if not target.exists():
        created.append("./")
        if not args.dry_run:
            target.mkdir(parents=True, exist_ok=True)

    # 1. Code skeleton dirs (new mode only; adopt mode preserves existing code layout)
    if args.mode == "new":
        code_gitkeeps = ["apps/.gitkeep"] if args.layout == "monorepo" else ["src/.gitkeep", "tests/.gitkeep"]
        for rel in code_gitkeeps:
            p = target / rel
            if not p.exists():
                created.append(rel)
                if not args.dry_run:
                    write_utf8_lf(p, "")
            else:
                skipped.append(rel)

    # 2. Local temp isolation directory (.tmp/ is gitignored; no .gitkeep inside)
    tmp_dir = target / ".tmp"
    if not tmp_dir.exists():
        created.append(".tmp/")
        if not args.dry_run:
            tmp_dir.mkdir(parents=True, exist_ok=True)
    else:
        skipped.append(".tmp/")

    # 3. .gitignore (create or safe-merge)
    gitignore_path = target / ".gitignore"
    if not gitignore_path.exists():
        created.append(".gitignore")
        if not args.dry_run:
            write_utf8_lf(gitignore_path, gitignore_template)
    else:
        old_gi = gitignore_path.read_text(encoding="utf-8")
        new_gi, changed = merge_gitignore_content(old_gi)
        if changed:
            merged.append(".gitignore")
            if not args.dry_run:
                write_utf8_lf(gitignore_path, new_gi)
        else:
            skipped.append(".gitignore")

    # 4. OpenSpec structure (CLI preferred, deterministic fallback when absent)
    openspec_dir = target / "openspec"
    openspec_cfg = openspec_dir / "config.yaml"
    openspec_existed = openspec_dir.exists()
    openspec_cfg_existed = openspec_cfg.exists()
    openspec_bin = None if args.skip_openspec_cli else shutil.which("openspec")

    if openspec_existed and openspec_cfg_existed and not args.force:
        result["openspec_mode"] = "existing"
        skipped.append("openspec/config.yaml")
        for keep_rel in ("openspec/specs/.gitkeep", "openspec/changes/archive/.gitkeep"):
            kp = target / keep_rel
            if not kp.exists():
                created.append(keep_rel)
                if not args.dry_run:
                    write_utf8_lf(kp, "")
    elif openspec_bin:
        result["openspec_mode"] = "cli"
        if not openspec_existed:
            created.extend(["openspec/specs/.gitkeep", "openspec/changes/archive/.gitkeep"])
        if not openspec_cfg_existed or args.force:
            created.append("openspec/config.yaml")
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
                    str(target),
                ]
            )
            if rc != 0:
                result["openspec_mode"] = "fallback"
                warnings.append(
                    f"openspec init 执行失败（退出码 {rc}），已自动降级为内置骨架：{err or out}"
                )
                for keep_rel in ("openspec/specs/.gitkeep", "openspec/changes/archive/.gitkeep"):
                    kp = target / keep_rel
                    if not kp.exists():
                        write_utf8_lf(kp, "")
            if not openspec_cfg_existed or args.force:
                write_utf8_lf(openspec_cfg, openspec_cfg_content)
    else:
        result["openspec_mode"] = "fallback"
        if not args.skip_openspec_cli:
            warnings.append("未检测到 openspec CLI，已自动创建等价的 openspec/ 标准骨架与中文配置。")
        for keep_rel in ("openspec/specs/.gitkeep", "openspec/changes/archive/.gitkeep"):
            kp = target / keep_rel
            if not kp.exists():
                created.append(keep_rel)
                if not args.dry_run:
                    write_utf8_lf(kp, "")
            else:
                skipped.append(keep_rel)
        if not openspec_cfg_existed or args.force:
            created.append("openspec/config.yaml")
            if not args.dry_run:
                write_utf8_lf(openspec_cfg, openspec_cfg_content)
        else:
            skipped.append("openspec/config.yaml")

    # 5. AGENTS.md and README.md
    for rel, content in (("AGENTS.md", agents_content), ("README.md", readme_content)):
        file_path = target / rel
        if not file_path.exists() or args.force:
            created.append(rel)
            if not args.dry_run:
                write_utf8_lf(file_path, content)
        else:
            skipped.append(rel)

    # 6. Optional alias entry file (e.g. single-line @AGENTS.md for secondary rule loaders)
    if args.alias_file:
        alias_name = Path(args.alias_file).name
        if alias_name != args.alias_file or alias_name in {"AGENTS.md", "README.md", ".gitignore"}:
            warnings.append(f"已忽略非法别名文件名：{args.alias_file}")
        else:
            alias_path = target / alias_name
            if not alias_path.exists() or args.force:
                created.append(alias_name)
                if not args.dry_run:
                    write_utf8_lf(alias_path, "@AGENTS.md\n")
            else:
                skipped.append(alias_name)

    # 7. Git init (when absent and not skipped)
    git_dir = target / ".git"
    if not args.skip_git and not git_dir.exists():
        git_bin = shutil.which("git")
        if not git_bin:
            warnings.append("未检测到 git，已跳过仓库初始化。")
        else:
            result["git_initialized"] = True
            if not args.dry_run:
                rc, out, err = run_cmd([git_bin, "init"], cwd=target)
                if rc != 0:
                    result["git_initialized"] = False
                    warnings.append(f"git init 失败：{err or out}")

    # 8. Suggested next steps
    if "<待补充" in agents_content:
        next_steps.append("补充 AGENTS.md 中「开发约定（oil-dev）」的实际快测、门禁命令与高风险目录。")
    if result["git_initialized"]:
        next_steps.append("确认初始化文件无误后，创建首个 Git 提交。")
    next_steps.append("开始第一个正式需求时，使用 OpenSpec 提案并在 openspec/changes/ 中确认假设。")

    return 0, result


def format_human(result: Dict[str, object]) -> str:
    status = result.get("status")
    if status == "ERROR":
        return f"错误：{result.get('error', '未知错误')}"
    if status == "NEEDS_CONFIRMATION":
        entries = ", ".join(result.get("existing_entries", []))  # type: ignore[arg-type]
        return f"需确认：{result.get('message')}\n现有条目：{entries}"

    prefix = "【预览模式，未写入磁盘】" if result.get("dry_run") else "初始化完成"
    lines = [
        f"{prefix}：{result['target']}",
        f"- 模式：{result['mode']} / 布局：{result['layout']} / OpenSpec：{result['openspec_mode']}",
    ]
    created = result.get("created") or []
    merged = result.get("merged") or []
    skipped = result.get("skipped_existing") or []
    if created:
        lines.append(f"- 新建/写入：{', '.join(created)}")  # type: ignore[arg-type]
    if merged:
        lines.append(f"- 安全合并：{', '.join(merged)}")  # type: ignore[arg-type]
    if skipped:
        lines.append(f"- 已存在跳过：{', '.join(skipped)}")  # type: ignore[arg-type]
    if result.get("git_initialized"):
        lines.append("- Git：已执行 git init（未自动提交）")
    for warn in result.get("warnings") or []:  # type: ignore[union-attr]
        lines.append(f"- 提示：{warn}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="初始化新项目骨架或为已有代码库无损补齐 OpenSpec + oil-dev 治理壳。"
    )
    parser.add_argument("target", help="目标项目目录路径")
    parser.add_argument(
        "--mode",
        choices=["new", "adopt"],
        default="new",
        help="new=新建项目（非空目录默认拦截）；adopt=已有代码库无损接入",
    )
    parser.add_argument(
        "--layout",
        choices=["single", "monorepo"],
        default="single",
        help="single=单端结构（src/tests）；monorepo=多端结构（apps/）",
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
    parser.add_argument(
        "--guardrail",
        action="append",
        default=[],
        help="项目业务红线，可多次传入",
    )
    parser.add_argument(
        "--alias-file",
        default="",
        help="可选：在根目录创建一个单行 @AGENTS.md 引用文件（如其他入口文件名）",
    )
    parser.add_argument(
        "--openspec-tools",
        default="none",
        help="传给 openspec init --tools 的值（默认 none，保持严格项目内初始化）",
    )
    parser.add_argument("--skip-openspec-cli", action="store_true", help="跳过 openspec CLI，直接用内置模板")
    parser.add_argument("--skip-git", action="store_true", help="跳过 git init")
    parser.add_argument("--force", action="store_true", help="允许覆盖已存在的治理文件")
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
