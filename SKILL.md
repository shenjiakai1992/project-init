---
name: project-init
description: 初始化新项目或为已有代码库补齐治理壳，生成精简 AGENTS.md、README.md、.gitignore、OpenSpec 目录与 .tmp 隔离区。当用户新建项目、搭项目骨架或给仓库接入 OpenSpec 规范时使用；不用于功能开发（oil-plan）、存量体检（oil-govern）或业务写作。
license: MIT
compatibility: 脚本仅使用 Python 3.9+ 标准库；支持 Git 与 OpenSpec CLI（未安装 OpenSpec CLI 时自动降级生成等价目录与中文配置）；兼容 macOS、Linux 与 Windows。
metadata:
  version: "2.0.0"
---

# project-init

为新项目立起精简、干净、与 OpenSpec 及 `oil-dev` 开发流程对齐的目录与治理壳，或在不覆盖业务代码的前提下接入已有仓库。

`SKILL_DIR` 指当前 Skill 的绝对目录；`<python>` 指 Python 3.9+ 解释器（macOS/Linux 通常为 `python3`，Windows 通常为 `py -3`）；`INIT` 是 `<python> "$SKILL_DIR"/scripts/init_project.py` 的简写。

## 先选模式

| 模式 | 适用场景 | 执行参数 | 默认停止点 |
| --- | --- | --- | --- |
| **新建项目（`new`）** | 空目录或尚未创建的新项目文件夹 | `--mode new` | 完成骨架生成、校验与首轮引导 |
| **已有接入（`adopt`）** | 已有源码或脚手架代码，要补齐 `AGENTS.md` + OpenSpec + `.tmp/` | `--mode adopt` | 无损补齐治理壳并校准开发约定 |

目标目录若已存在业务文件但用户说是新建，立刻停下来确认是改用 `adopt` 还是换目录，绝不静默混写。

## 核心规则

- **不覆盖已有资产**：脚本默认跳过已存在的 `AGENTS.md`、`README.md` 与 `openspec/config.yaml`，并对 `.gitignore` 做增量合并；未经用户明确确认不加 `--force`。
- **根目录保持绝对干净**：不预摆空业务文件夹，不创建回收站或历史版本目录，不新建根目录 `docs/`；任务中的界面原型与局部调研统一放 `openspec/changes/<任务名>/`，临时过程垃圾一律进 `.tmp/`。
- **不编造真实命令**：`AGENTS.md` 的 `oil-dev` 开发约定里，只有查实或实跑通过的命令才写进正式配置；尚未建测试或构建脚本时保留 `<待补充...>` 占位符。
- **默认只改当前项目目录**：调用 `INIT` 时保持 `--openspec-tools none`，不悄悄修改本机全局配置；仅在用户明确要求为当前工具安装全局 OpenSpec 命令时，先征得同意再执行。

## 工作流

### 1. 静默检查目标与环境

只读检查目标路径是否为空、是否已有 `.git`、已有哪些源码/配置文件（如 `package.json`、`pyproject.toml`、`Package.swift`、`build.gradle.kts`），以及本机是否已装 `git` 和 `openspec`。不要因为这些检测打断用户。

### 2. 一次问清缺失信息

已有明确答案的项直接复用，不重复提问；只针对缺失项集中问一次（不超过 4 个短问题）：

1. **项目名称与一句话目标**：默认用目标文件夹名，确认做什么。
2. **结构形态**：单端项目（默认 `single`）还是多端联合项目（`monorepo`，放 `apps/`）。
3. **业务红线（可选）**：是否有绝对不能碰的底线（例如只读源文件、不上传隐私数据）。
4. **已有项目覆盖确认（仅冲突时）**：若目录非空或已存在 `AGENTS.md`，确认走 `adopt` 跳过原文件还是允许覆盖。

### 3. 预览并执行初始化脚本

先用 `--dry-run --json` 核对将要新建、合并和跳过的条目；确认无意外覆盖后再去掉 `--dry-run` 执行：

```text
INIT "<目标目录>" \
  --mode <new|adopt> \
  --layout <single|monorepo> \
  --name "<项目名>" \
  --summary "<一句话简介>" \
  --guardrail "<业务红线>" \
  --dry-run --json
```

若 `adopt` 模式下仓库已有真实运行、快测、门禁命令或明确的高风险目录，通过 `--run-cmd`、`--quick-test`、`--merge-gate`、`--high-risk`、`--do-not-edit` 一并传入；无法证实的项留空以写入占位符。

### 4. 核验结果并汇报

执行完成后核对三件事：

1. 检查脚本返回 `status: OK`，若出现 `openspec_mode: fallback` 或 `warnings`，如实说明原因。
2. 核对生成的 `AGENTS.md` 体积精简（不超过 80 行），确认 `.tmp/` 已被 `.gitignore` 忽略。
3. 若处于 `adopt` 模式且已识别出真实快测命令，实跑一次确认可用；跑不通时改回占位符并在汇报中说明。

汇报只包含：初始化路径、新建/合并/跳过的核心文件、OpenSpec 与 Git 状态，以及尚未补充的占位项。

## 完成后提示下一步

汇报末尾从下表按当前状态挑选最多 3 条（第一条标「推荐」），等用户选择后再继续：

| 候选动作 | 适用条件 | 说明与代价 |
| --- | --- | --- |
| 创建首个 Git 提交 | `git_initialized` 为真或工作区有新增文件 | 把初始化骨架纳入版本记录，几秒完成 |
| 发起第一个需求提案 | 用户已有明确首版功能想法 | 进入 OpenSpec 提案并在 `openspec/changes/` 对齐假设，不直接写代码 |
| 补齐真实测试与高风险约定 | `AGENTS.md` 仍有 `<待补充...>` 且项目已有源码 | 结合 `oil-govern` 扫描并填实 `oil-dev` 开发约定，需读少量配置 |

## 资源导航

- [scripts/init_project.py](scripts/init_project.py)：零第三方依赖的项目骨架初始化与无损接入脚本。
- [assets/AGENTS.md.tmpl](assets/AGENTS.md.tmpl)：精简常驻规范模板（含沟通红线、工作流分流与 `oil-dev` 开发约定）。
- [assets/openspec-config.yaml.tmpl](assets/openspec-config.yaml.tmpl)：中文 OpenSpec 配置与提案/归档约束模板。
- [assets/README.md.tmpl](assets/README.md.tmpl)、[assets/gitignore.tmpl](assets/gitignore.tmpl)：入口说明与忽略规则模板。
- [tests/test_init_project.py](tests/test_init_project.py)：初始化脚本回归测试，仅在改动脚本或模板时运行。
