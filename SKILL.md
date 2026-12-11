---
name: project-init
description: 初始化标准两层项目工作区（资料/任务/代码仓/并行分支区），为已有代码库无损迁入或补齐 OpenSpec 规范与新手 SOP，或执行目录与 GitHub 卫生体检。当用户新建项目、重构项目骨架、接入 OpenSpec 或整理杂乱仓库时使用；不用于具体功能开发、慢测试治理或业务写作。
license: MIT
compatibility: 核心脚本仅使用 Python 3.9+ 标准库；联动本机 Git 与 OpenSpec CLI（未安装 OpenSpec CLI 时自动降级生成等价结构与中文配置）；已验证 macOS，跨平台路径逻辑兼容 Linux 与 Windows。
metadata:
  version: "3.0.0"
---

# project-init

为项目建立长期迭代不乱、对开发小白友好的**两层工作区骨架**（外层管资料与任务、内层 `03-repo/` 独立管代码与 GitHub），支持已有单层代码库无损迁入与只读仓库卫生体检。

`SKILL_DIR` 指当前 Skill 的绝对目录；`<python>` 指 Python 3.9+ 解释器（macOS/Linux 通常为 `python3`，Windows 通常为 `py -3`）；`INIT` 为 `<python> "$SKILL_DIR"/scripts/init_project.py`；`AUDIT` 为 `<python> "$SKILL_DIR"/scripts/audit_structure.py`。

## 先选模式

| 模式 | 适用场景 | 执行入口 | 默认停止点 |
| --- | --- | --- | --- |
| **新建工作区（`new`）** | 本地刚建好的空英文目录 | `INIT --mode new` | 完成两层骨架、示例模板与 Git 初始化，提醒关联 GitHub |
| **已有仓无损迁入（`wrap`）** | 已有单层代码仓库，升级为标准两层工作区 | `INIT --mode wrap` | 将原仓库整体无损包入 `03-repo/` 并补齐外层骨架 |
| **已有补齐（`adopt`）** | 已有两层工作区或保留单层仓，无损补齐缺失文件 | `INIT --mode adopt` | 跳过已有文件、增量合并 `.gitignore` 并补齐缺口 |
| **结构体检与整理（`audit`）** | 排查目录杂乱、中文主干路径、密钥/垃圾误传风险 | `AUDIT` → 对照表 → 确认后调整 | 输出分级报告与迁移对照表，等用户勾选后再改动 |

目标目录非空却要求 `new`、或 `wrap` 时存在未提交 Git 改动，脚本会返回 `NEEDS_CONFIRMATION` 并暂停，绝不静默覆盖或打断进行中的开发。

## 核心规则

- **主干路径全英文，旁支目录可用中文**：项目根目录、`03-repo/` 与 `04-worktrees/` 整条父路径链必须纯英文（脚本硬校验）；`01-docs/` 与 `02-tasks/` 内部子目录与文档名可自由使用中文。
- **两层分离，清晰分工**：外层管项目资料（`01-docs/`）、全局待办池、任务看板与 4 类四段式示例模板（`02-tasks/`）以及多会话并行分支隔离区（`04-worktrees/`）；唯一业务 Git 仓库与 GitHub 推送主体固定在 `03-repo/`。
- **OpenSpec 分级与完整性红线**：动代码前先汇报分级并等确认（小改动 2–3 句话说明改法不走 OpenSpec；中/大改动提议走 OpenSpec）。一旦确认进 OpenSpec，必须在 `03-repo/openspec/changes/` 完整生成 `proposal.md`、`design.md`、`specs/` 与 `tasks.md`，`02-tasks/` 需求说明仅作上游输入，严禁跳过或照抄；验收后同步规则回 `openspec/specs/` 并移入本地 `changes/archive/`（已忽略，不进 Git）。
- **GitHub 与 PR 安全边界**：初始化后固定提醒关联 GitHub 远端；开工前提醒拉取最新 `main`；多会话并行强制使用 `04-worktrees/`；`git push`、提 PR 与合并 `main` 必须先获用户确认。
- **只读预览、不覆盖已有资产**：写入前先跑 `--dry-run --json` 预览；默认不覆盖已有 `AGENTS.md`、`README.md` 与 `openspec/config.yaml`，`.gitignore` 仅做增量合并；保持 `--openspec-tools none`，不改动本机全局配置。

## 工作流 A：新建、迁入或补齐（`new` / `wrap` / `adopt`）

### 1. 静默检查目标与环境

只读检查目标目录是否为空、是否含非 ASCII 路径、是否已有 `03-repo/`、是否有 `.git` 及未提交改动，以及本机是否安装 `git` 与 `openspec`。对已有仓库可顺带跑一次只读 `AUDIT "<目标目录>" --json` 摸底。

### 2. 一次问清缺失信息

已有明确答案的项直接复用，只针对缺失项集中问一次（不超过 4 个短问题）：

1. **项目名称与一句话简介**：默认沿用目录名，确认做什么。
2. **代码仓形态**：单端（`single`，默认 `src/` + `tests/`）还是多端联合（`monorepo`，`apps/` + `server/`）。
3. **业务红线（可选）**：如源数据只读、隐私脱敏等底线。
4. **冲突确认（仅需要时）**：非空目录走 `wrap` 还是 `adopt`；`wrap` 遇未提交改动时确认先提交还是允许迁入。

### 3. 预览并执行初始化脚本

先运行 `--dry-run --json` 核对迁入清单、新建项与跳过项；确认无误后再去掉 `--dry-run` 执行：

```text
INIT "<目标目录>" \
  --mode <new|wrap|adopt> \
  --layout <single|monorepo> \
  --name "<项目名>" \
  --summary "<一句话简介>" \
  --guardrail "<业务红线>" \
  --dry-run --json
```

若 `wrap` 或 `adopt` 已查实运行、快测、门禁命令或高风险目录，通过 `--run-cmd`、`--quick-test`、`--merge-gate`、`--high-risk`、`--do-not-edit` 传入；未查实的保留 `<待补充...>` 占位符，绝不编造。

### 4. 核验结果并汇报

1. 核对脚本返回 `status: OK`，若出现 `openspec_mode: fallback` 或 `warnings`，如实说明。
2. 核对生成的两份 `AGENTS.md` 均 ≤ 80 行、`01-docs/` 含白话手册与待办池、`02-tasks/` 含任务看板与 4 套示例模板、`03-repo/.gitignore` 忽略 `.tmp/` 与 `openspec/changes/`。
3. 若处于 `wrap` 或 `adopt` 且识别到真实快测命令，实跑一次确认原项目无损。

## 工作流 B：结构体检与安全整理（`audit`）

1. **只读扫描**：运行 `AUDIT "<目标目录>" --json`（按需传 `--max-file-mb 1.0`），脚本自动识别两层工作区或单层代码仓。
2. **分级汇报与迁移对照表**：按「高风险（密钥/环境文件风险）→ 中风险（非 ASCII 主干路径、追踪垃圾/大文件、缺失 `.gitignore` 规则、`AGENTS.md` 超长）→ 建议项（工作区或治理缺口、散落文档）」输出报告与「原路径 → 建议动作」对照表。
3. **经勾选后再安全整理**：挪动已追踪文件用 `git mv` 保留历史；误追踪垃圾/密钥先补 `.gitignore` 再用 `git rm --cached` 移出追踪；整理后重跑 `AUDIT` 复验。

## 完成后提示下一步

汇报末尾结合当前状态给出最多 3 条下一步建议（第一条标「推荐」）：

| 候选动作 | 适用条件 | 说明与代价 |
| --- | --- | --- |
| 关联 GitHub 远端并首次推送 | `github_remote` 为空 | 提醒创建或绑定 GitHub 仓库，完成 `03-repo/` 首个提交与推送 |
| 记入首批项目待办或新建第一个任务 | 工作区刚初始化完成 | 在 `01-docs/01-项目待办.md` 记想法，或在 `02-tasks/` 按示例建首个任务 |
| 补齐真实测试命令与高风险目录 | `03-repo/AGENTS.md` 仍有 `<待补充...>` | 核对项目构建配置并实跑验证后填实 |

## 资源导航

- [scripts/init_project.py](scripts/init_project.py)：两层工作区初始化、已有仓库无损 `wrap` 迁入与 `adopt` 补齐脚本。
- [scripts/workspace_templates.py](scripts/workspace_templates.py)：4 套轻量任务示例、资料示例与初始 OpenSpec 规格模板内容。
- [scripts/audit_structure.py](scripts/audit_structure.py)：只读工作区与 GitHub 卫生体检脚本。
- [assets/workspace-AGENTS.md.tmpl](assets/workspace-AGENTS.md.tmpl)、[assets/workspace-README.md.tmpl](assets/workspace-README.md.tmpl)：外层工作区规范与一页目录速查模板。
- [assets/docs-handbook.md.tmpl](assets/docs-handbook.md.tmpl)、[assets/docs-todo.md.tmpl](assets/docs-todo.md.tmpl)：小白白话目录手册与项目待办池模板。
- [assets/tasks-guide.md.tmpl](assets/tasks-guide.md.tmpl)、[assets/tasks-board.md.tmpl](assets/tasks-board.md.tmpl)：任务使用说明与动态任务看板模板。
- [assets/AGENTS.md.tmpl](assets/AGENTS.md.tmpl)、[assets/README.md.tmpl](assets/README.md.tmpl)：内层 `03-repo/` 工程规范与 GitHub 首页模板。
- [assets/openspec-config.yaml.tmpl](assets/openspec-config.yaml.tmpl)、[assets/gitignore.tmpl](assets/gitignore.tmpl)：中文 OpenSpec 完整性配置与仓库忽略规则模板。
- [tests/test_init_project.py](tests/test_init_project.py)、[tests/test_audit_structure.py](tests/test_audit_structure.py)：回归测试集，仅在改动脚本或模板时运行。
