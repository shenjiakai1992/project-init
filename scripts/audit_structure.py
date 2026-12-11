#!/usr/bin/env python3
"""Read-only workspace & GitHub hygiene auditor (supports two-layer workspace & single repo)."""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

CRITICAL_GITIGNORE_RULES = [".tmp/", "openspec/changes/", ".DS_Store", ".env"]

GOVERNANCE_DIRS = {".git", ".github", ".tmp", "openspec"}
WORKSPACE_EXPECTED_DIRS = {"01-docs", "02-tasks", "03-repo", "04-worktrees"}
CODE_DIRS = {
    "src", "Sources", "app", "apps", "packages", "lib", "pkg", "cmd",
    "internal", "client", "server", "backend", "frontend", "web", "mobile",
    "skills", "components", "modules",
}
TEST_DIRS = {"tests", "Tests", "test", "__tests__", "e2e", "spec"}
SUPPORT_DIRS = {
    "scripts", "assets", "public", "static", "resources", "config",
    "configs", "docs", "examples", "tools", "bin", "migrations", "fixtures",
}
BUILD_OR_DEP_DIRS = {
    "node_modules", "dist", "build", "out", ".next", ".nuxt", "coverage",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".venv", "venv",
    ".build", ".swiftpm", ".gradle", "target", ".cache", ".idea",
}
SUSPECT_ARCHIVE_PATTERNS = (
    "old", "old_*", "*_old", "backup", "backup*", "*_backup", "bak", "bak_*",
    "*_bak", "temp", "tmp", "trash", "recycle*", "copy", "*_copy", "archive",
    "v1", "v2", "v3", "legacy_backup*",
)

STANDARD_ROOT_FILES = {
    "AGENTS.md", "CLAUDE.md", "README.md", "README.en.md", "LICENSE",
    "LICENSE.md", "LICENSE.txt", "CHANGELOG.md", "CONTRIBUTING.md",
    "SKILL.md", ".gitignore", ".gitattributes", ".editorconfig",
    ".env.example", ".env.sample", ".env.template", ".nvmrc",
    ".python-version", ".tool-versions", "Makefile", "justfile",
    "Dockerfile", "docker-compose.yml", "docker-compose.yaml", "Procfile",
    "package.json", "package-lock.json", "pnpm-lock.yaml", "yarn.lock",
    "bun.lockb", "bun.lock", "tsconfig.json", "jsconfig.json",
    "pyproject.toml", "setup.py", "setup.cfg", "requirements.txt",
    "Pipfile", "Pipfile.lock", "poetry.lock", "uv.lock",
    "Cargo.toml", "Cargo.lock", "go.mod", "go.sum", "Package.swift",
    "Gemfile", "Gemfile.lock", "composer.json", "composer.lock",
    "pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle",
    "settings.gradle.kts", "CMakeLists.txt", "biome.json", "vercel.json",
    "netlify.toml", "fly.toml", "wrangler.toml", "wrangler.jsonc",
}
STANDARD_ROOT_GLOBS = (
    "vite.config.*", "next.config.*", "nuxt.config.*", "tailwind.config.*",
    "postcss.config.*", "eslint.config.*", ".eslintrc*", ".prettierrc*",
    "jest.config.*", "vitest.config.*", "webpack.config.*", "rollup.config.*",
    "tsconfig.*.json", "requirements-*.txt", "Dockerfile.*",
)

SECRET_FILE_GLOBS = (
    ".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx",
    "id_rsa", "id_rsa.*", "id_ed25519", "id_ed25519.*",
    "*credentials*.json", "*service-account*.json",
)
SECRET_SAFE_NAMES = {".env.example", ".env.sample", ".env.template"}

ARTIFACT_FILE_GLOBS = (
    ".DS_Store", "Thumbs.db", "*.log", "*.tmp", "*.bak", "*.orig",
    "*.swp", "*.swo", "*.pyc", "*.pyo", "*.pid",
)
TEMP_ROOT_GLOBS = ("*.tmp", "*.log", "*.bak", "*.orig", "*.swp", "*.swo", "*copy*", "*backup*")
DOC_EXTS = {".md", ".txt", ".pdf", ".doc", ".docx", ".rtf"}


def format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.2f} MB"


def matches_any(name: str, patterns: Sequence[str]) -> bool:
    lower = name.lower()
    return any(fnmatch.fnmatch(name, pat) or fnmatch.fnmatch(lower, pat.lower()) for pat in patterns)


def is_secret_path(rel_path: str) -> bool:
    name = Path(rel_path).name
    if name in SECRET_SAFE_NAMES or name.endswith((".example", ".sample", ".template")):
        return False
    return matches_any(name, SECRET_FILE_GLOBS)


def is_artifact_path(rel_path: str) -> bool:
    parts = Path(rel_path).parts
    if any(part in BUILD_OR_DEP_DIRS or part == ".tmp" for part in parts[:-1]):
        return True
    name = parts[-1] if parts else rel_path
    return matches_any(name, ARTIFACT_FILE_GLOBS)


def is_standard_root_file(name: str) -> bool:
    return name in STANDARD_ROOT_FILES or matches_any(name, STANDARD_ROOT_GLOBS)


def classify_top_dir(name: str) -> str:
    if name in GOVERNANCE_DIRS:
        return "governance"
    if name in BUILD_OR_DEP_DIRS:
        return "build_or_dep"
    if name in CODE_DIRS:
        return "code"
    if name in TEST_DIRS:
        return "tests"
    if name in SUPPORT_DIRS:
        return "support"
    if matches_any(name, SUSPECT_ARCHIVE_PATTERNS):
        return "suspect_archive"
    return "other"


def count_files_bounded(directory: Path, limit: int = 500) -> Tuple[int, bool]:
    count = 0
    for root, dirs, files in os.walk(directory):
        dirs[:] = [d for d in dirs if d != ".git"]
        count += len(files)
        if count >= limit:
            return limit, True
    return count, False


def run_git_bytes(target: Path, args: List[str]) -> Tuple[int, bytes]:
    git_bin = shutil.which("git")
    if not git_bin:
        return 127, b""
    proc = subprocess.run([git_bin, "-C", str(target), *args], capture_output=True, check=False)
    return proc.returncode, proc.stdout


def git_tracked_files(target: Path) -> List[str]:
    rc, out = run_git_bytes(target, ["ls-files", "-z"])
    if rc != 0 or not out:
        return []
    return [chunk.decode("utf-8", errors="replace") for chunk in out.split(b"\x00") if chunk]


def git_untracked_unignored_files(target: Path) -> List[str]:
    rc, out = run_git_bytes(target, ["ls-files", "--others", "--exclude-standard", "-z"])
    if rc != 0 or not out:
        return []
    return [chunk.decode("utf-8", errors="replace") for chunk in out.split(b"\x00") if chunk]


def walk_non_git_files(target: Path, max_files: int = 2000) -> List[str]:
    collected: List[str] = []
    for root, dirs, files in os.walk(target):
        rel_root = Path(root).relative_to(target)
        dirs[:] = [d for d in sorted(dirs) if d != ".git" and d not in BUILD_OR_DEP_DIRS]
        for fname in sorted(files):
            rel = str((rel_root / fname) if str(rel_root) != "." else Path(fname))
            collected.append(rel.replace("\\", "/"))
            if len(collected) >= max_files:
                return collected
    return collected


def audit_workspace_outer(workspace: Path) -> Dict[str, object]:
    required_files = [
        "README.md",
        "AGENTS.md",
        "01-docs/00-目录说明与协作手册.md",
        "01-docs/01-项目待办.md",
        "02-tasks/00-任务使用说明.md",
        "02-tasks/01-任务看板.md",
    ]
    required_dirs = ["01-docs", "02-tasks", "03-repo", "04-worktrees"]
    missing: List[str] = []
    for d in required_dirs:
        if not (workspace / d).is_dir():
            missing.append(d + "/")
    for f in required_files:
        if not (workspace / f).is_file():
            missing.append(f)

    outer_agents = workspace / "AGENTS.md"
    outer_lines = len(outer_agents.read_text(encoding="utf-8", errors="replace").splitlines()) if outer_agents.is_file() else None
    unexpected_entries: List[str] = []
    for item in sorted(workspace.iterdir(), key=lambda p: p.name.lower()):
        if item.name in {".DS_Store", "Thumbs.db", "README.md", "AGENTS.md"} or item.name in WORKSPACE_EXPECTED_DIRS:
            continue
        unexpected_entries.append(item.name + ("/" if item.is_dir() else ""))

    return {
        "missing_workspace_items": missing,
        "outer_agents_lines": outer_lines,
        "outer_agents_over_limit": bool(outer_lines is not None and outer_lines > 80),
        "unexpected_outer_entries": unexpected_entries,
    }


def audit_governance(repo_dir: Path) -> Dict[str, object]:
    agents_path = repo_dir / "AGENTS.md"
    readme_path = repo_dir / "README.md"
    gitignore_path = repo_dir / ".gitignore"
    openspec_cfg = repo_dir / "openspec" / "config.yaml"
    openspec_specs = repo_dir / "openspec" / "specs"
    tmp_dir = repo_dir / ".tmp"
    has_git = (repo_dir / ".git").exists()

    agents_lines: Optional[int] = None
    if agents_path.is_file():
        agents_lines = len(agents_path.read_text(encoding="utf-8", errors="replace").splitlines())

    missing_gitignore: List[str] = []
    if gitignore_path.is_file():
        lines = {line.strip() for line in gitignore_path.read_text(encoding="utf-8", errors="replace").splitlines()}
        for rule in CRITICAL_GITIGNORE_RULES:
            alt = rule.rstrip("/")
            if rule not in lines and alt not in lines:
                missing_gitignore.append(rule)
    else:
        missing_gitignore = list(CRITICAL_GITIGNORE_RULES)

    missing_items: List[str] = []
    if not has_git:
        missing_items.append(".git/")
    if not agents_path.is_file():
        missing_items.append("AGENTS.md")
    if not readme_path.is_file():
        missing_items.append("README.md")
    if not gitignore_path.is_file():
        missing_items.append(".gitignore")
    if not (openspec_cfg.is_file() and openspec_specs.is_dir()):
        missing_items.append("openspec/")
    if not tmp_dir.is_dir():
        missing_items.append(".tmp/")

    return {
        "has_git": has_git,
        "has_agents_md": agents_path.is_file(),
        "agents_md_lines": agents_lines,
        "agents_md_over_limit": bool(agents_lines is not None and agents_lines > 80),
        "has_readme_md": readme_path.is_file(),
        "has_gitignore": gitignore_path.is_file(),
        "missing_gitignore_rules": missing_gitignore,
        "has_openspec": openspec_cfg.is_file() and openspec_specs.is_dir(),
        "has_tmp_dir": tmp_dir.is_dir(),
        "missing_items": missing_items,
    }


def audit_root(repo_dir: Path) -> Dict[str, object]:
    top_dirs: List[Dict[str, object]] = []
    suspect_archive_dirs: List[str] = []
    build_or_dep_dirs: List[str] = []
    loose_files: List[Dict[str, str]] = []

    for item in sorted(repo_dir.iterdir(), key=lambda p: p.name.lower()):
        if item.name == ".git":
            continue
        if item.is_dir():
            cat = classify_top_dir(item.name)
            if cat == "build_or_dep":
                build_or_dep_dirs.append(item.name + "/")
                top_dirs.append({"name": item.name + "/", "category": cat, "file_count": None})
                continue
            fcount, truncated = count_files_bounded(item)
            top_dirs.append({
                "name": item.name + "/",
                "category": cat,
                "file_count": f"{fcount}+" if truncated else fcount,
            })
            if cat == "suspect_archive":
                suspect_archive_dirs.append(item.name + "/")
        elif item.is_file():
            if is_standard_root_file(item.name):
                continue
            if is_secret_path(item.name):
                kind = "secret_risk"
            elif matches_any(item.name, TEMP_ROOT_GLOBS):
                kind = "temp_or_backup"
            elif item.suffix.lower() in DOC_EXTS:
                kind = "loose_doc"
            else:
                kind = "other"
            loose_files.append({"name": item.name, "kind": kind})

    return {
        "top_level_dirs": top_dirs,
        "suspect_archive_dirs": suspect_archive_dirs,
        "build_or_dep_dirs": build_or_dep_dirs,
        "root_loose_files": loose_files,
    }


def inspect_file_list(repo_dir: Path, rel_paths: Sequence[str], max_file_bytes: int) -> Dict[str, object]:
    secrets: List[str] = []
    artifacts: List[str] = []
    large_files: List[Dict[str, object]] = []

    for rel in rel_paths:
        if is_secret_path(rel):
            secrets.append(rel)
        if is_artifact_path(rel):
            artifacts.append(rel)
        full = repo_dir / rel
        try:
            if full.is_file() and not full.is_symlink():
                size = full.stat().st_size
                if size >= max_file_bytes:
                    large_files.append({
                        "path": rel,
                        "size_bytes": size,
                        "size_human": format_size(size),
                    })
        except OSError:
            continue

    large_files.sort(key=lambda item: int(item["size_bytes"]), reverse=True)
    return {
        "secrets": secrets[:50],
        "artifacts": artifacts[:50],
        "large_files": large_files[:30],
    }


def build_findings(
    repo_dir: Path,
    gov: Dict[str, object],
    root_info: Dict[str, object],
    hygiene: Dict[str, object],
    max_file_mb: float,
    workspace_audit: Optional[Dict[str, object]] = None,
) -> List[Dict[str, object]]:
    findings: List[Dict[str, object]] = []

    def add(severity: str, code: str, title: str, paths: Sequence[str], suggestion: str) -> None:
        if paths:
            findings.append({
                "severity": severity,
                "code": code,
                "title": title,
                "paths": list(paths),
                "suggestion": suggestion,
            })

    if not str(repo_dir).isascii():
        add(
            "medium",
            "NON_ASCII_MAIN_PATH",
            "代码仓主干路径包含非 ASCII（中文等）字符",
            [str(repo_dir)],
            "建议将项目总目录移至纯英文路径下（旁支 01-docs/ 与 02-tasks/ 内部可自由用中文），规避构建链与脚本编码问题。",
        )

    tracked = hygiene["tracked"]  # type: ignore[index]
    unignored = hygiene["unignored"]  # type: ignore[index]
    loose = root_info["root_loose_files"]  # type: ignore[index]
    temp_loose = [f["name"] for f in loose if f["kind"] == "temp_or_backup"]
    loose_docs = [f["name"] for f in loose if f["kind"] == "loose_doc"]
    tracked_big = [f"{f['path']} ({f['size_human']})" for f in tracked["large_files"]]
    unignored_big = [f"{f['path']} ({f['size_human']})" for f in unignored["large_files"]]

    add("high", "TRACKED_SECRETS", "Git 已追踪疑似密钥或本地环境文件", tracked["secrets"],
        "先执行 git rm --cached 移出追踪并补入 .gitignore，再评估是否需要轮换泄露密钥。")
    add("high", "UNIGNORED_SECRETS", "存在未被 .gitignore 忽略的疑似密钥或 .env 文件", unignored["secrets"],
        "在 .gitignore 补齐忽略规则，切勿提交到 GitHub。")
    add("medium", "TRACKED_ARTIFACTS", "Git 已追踪临时文件、系统垃圾或构建/依赖产物", tracked["artifacts"],
        "补齐 .gitignore 后用 git rm --cached 移出仓库追踪，保留本地文件不误删。")
    add("medium", "TRACKED_LARGE_FILES", f"Git 已追踪超过 {max_file_mb:g} MB 的较大文件", tracked_big,
        "确认是否为必须入仓的核心资产；非核心大文件建议移出仓库或改用外部存储/Release 附件。")
    add("medium", "SUSPECT_ARCHIVE_DIRS", "代码仓根目录存在疑似回收站、备份或按版本复制的目录", root_info["suspect_archive_dirs"],  # type: ignore[arg-type]
        "依托 Git 保存历史，确认无未备份资产后清理或移出仓库。")
    add("medium", "ROOT_TEMP_FILES", "代码仓根目录散落临时或备份文件", temp_loose,
        "移入 .tmp/（不进 Git）或在确认无用后删除。")
    add("medium", "MISSING_GITIGNORE_RULES", ".gitignore 缺少关键防误传规则", gov["missing_gitignore_rules"],  # type: ignore[arg-type]
        "通过 project-init --mode adopt 无损合并 .gitignore 或手动补齐。")
    if gov["agents_md_over_limit"]:
        add("medium", "AGENTS_MD_OVER_LIMIT", f"代码仓 AGENTS.md 行数偏长（{gov['agents_md_lines']} 行，建议 ≤ 80 行）", ["AGENTS.md"],
            "把详细操作说明挪到 README.md 或 01-docs/ 手册，保持 AGENTS.md 只留常驻精简规则。")

    if workspace_audit:
        add("low", "MISSING_WORKSPACE_ITEMS", "外层工作区缺少标准目录或手册文件", workspace_audit["missing_workspace_items"],  # type: ignore[arg-type]
            "确认后运行 project-init --mode adopt 无损补齐外层工作区文件。")
        if workspace_audit["outer_agents_over_limit"]:
            add("medium", "OUTER_AGENTS_OVER_LIMIT", f"外层 AGENTS.md 行数偏长（{workspace_audit['outer_agents_lines']} 行，建议 ≤ 80 行）", ["AGENTS.md"],
                "详细说明归入 01-docs/00-目录说明与协作手册.md，保持外层 AGENTS.md 精简。")
        add("low", "UNEXPECTED_OUTER_ENTRIES", "外层工作区根目录存在未归类的杂项条目", workspace_audit["unexpected_outer_entries"],  # type: ignore[arg-type]
            "长期资料移入 01-docs/，过程任务移入 02-tasks/，业务代码移入 03-repo/。")

    add("low", "MISSING_GOVERNANCE", "代码仓尚未补齐标准治理骨架文件", gov["missing_items"],  # type: ignore[arg-type]
        "确认后运行 project-init --mode adopt 无损补齐。")
    add("low", "ROOT_LOOSE_DOCS", "代码仓根目录存在未归类文档文件", loose_docs,
        "长期资料归入 01-docs/，任务过程归入 02-tasks/，有效系统规格归入 openspec/specs/。")
    add("low", "UNIGNORED_ARTIFACTS", "代码仓存在未被忽略的缓存/临时文件", unignored["artifacts"],
        "补齐 .gitignore 防止后续误提交到 GitHub。")
    add("low", "UNIGNORED_LARGE_FILES", f"代码仓存在未被忽略且超过 {max_file_mb:g} MB 的文件", unignored_big,
        "如不需要上传 GitHub，请移入 01-docs/、.tmp/ 或加入 .gitignore。")

    return findings


def audit_project(target: Path, max_file_mb: float) -> Tuple[int, Dict[str, object]]:
    resolved = target.expanduser().resolve()
    if not resolved.exists() or not resolved.is_dir():
        return 1, {"status": "ERROR", "error": f"目标目录不存在或不是目录：{resolved}"}

    is_workspace = (resolved / "03-repo").is_dir()
    repo_dir = (resolved / "03-repo") if is_workspace else resolved
    workspace_audit = audit_workspace_outer(resolved) if is_workspace else None

    max_file_bytes = int(max_file_mb * 1024 * 1024)
    gov = audit_governance(repo_dir)
    root_info = audit_root(repo_dir)

    if gov["has_git"]:
        tracked_list = git_tracked_files(repo_dir)
        unignored_list = git_untracked_unignored_files(repo_dir)
    else:
        tracked_list = []
        unignored_list = walk_non_git_files(repo_dir)

    hygiene = {
        "git_mode": "git" if gov["has_git"] else "non-git-walk",
        "tracked_count": len(tracked_list),
        "tracked": inspect_file_list(repo_dir, tracked_list, max_file_bytes),
        "unignored": inspect_file_list(repo_dir, unignored_list, max_file_bytes),
    }

    findings = build_findings(repo_dir, gov, root_info, hygiene, max_file_mb, workspace_audit)
    counts = {
        "high": sum(1 for f in findings if f["severity"] == "high"),
        "medium": sum(1 for f in findings if f["severity"] == "medium"),
        "low": sum(1 for f in findings if f["severity"] == "low"),
    }

    payload: Dict[str, object] = {
        "status": "OK",
        "structure": "workspace" if is_workspace else "single-repo",
        "target": str(resolved),
        "repo_dir": str(repo_dir),
        "max_file_mb": max_file_mb,
        "summary": counts,
        "governance": gov,
        "root_audit": root_info,
        "github_hygiene": hygiene,
        "findings": findings,
    }
    if workspace_audit is not None:
        payload["workspace_audit"] = workspace_audit
    return 0, payload


def format_human(payload: Dict[str, object]) -> str:
    if payload.get("status") != "OK":
        return f"错误：{payload.get('error', '未知错误')}"

    summary = payload["summary"]  # type: ignore[index]
    lines = [
        f"结构体检完成（只读，未修改任何文件）：{payload['target']}",
        f"- 识别形态：{payload['structure']}（代码仓：{payload['repo_dir']}）",
        f"- 风险统计：高风险 {summary['high']} / 中风险 {summary['medium']} / 低风险建议 {summary['low']}",
    ]

    findings: List[Dict[str, object]] = payload["findings"]  # type: ignore[assignment]
    if not findings:
        lines.append("- 结果：目录结构与 GitHub 仓库卫生良好，未发现明显问题。")
        return "\n".join(lines)

    label_map = {"high": "高风险", "medium": "中风险", "low": "建议项"}
    for item in findings:
        sev = label_map.get(str(item["severity"]), str(item["severity"]))
        paths = ", ".join(str(p) for p in (item["paths"] or [])[:8])  # type: ignore[index]
        extra = len(item["paths"]) - 8  # type: ignore[arg-type]
        if extra > 0:
            paths += f" 等共 {len(item['paths'])} 项"  # type: ignore[arg-type]
        lines.append(f"\n[{sev}] {item['title']}")
        lines.append(f"  涉及：{paths}")
        lines.append(f"  建议：{item['suggestion']}")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="只读扫描项目工作区与 GitHub 仓库卫生，输出客观体检报告。"
    )
    parser.add_argument("target", help="目标项目工作区或代码仓目录路径")
    parser.add_argument("--max-file-mb", type=float, default=1.0, help="大文件提醒阈值（单位 MB，默认 1.0）")
    parser.add_argument("--json", action="store_true", help="输出结构化 JSON")
    args = parser.parse_args(argv)

    if args.max_file_mb <= 0:
        err = {"status": "ERROR", "error": "--max-file-mb 必须大于 0。"}
        print(json.dumps(err, ensure_ascii=False, indent=2) if args.json else f"错误：{err['error']}")
        return 1

    code, payload = audit_project(Path(args.target), args.max_file_mb)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(format_human(payload))
    return code


if __name__ == "__main__":
    sys.exit(main())
