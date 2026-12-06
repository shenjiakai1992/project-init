---
name: project-init
description: 初始化新项目、为已有代码库无损补齐清晰目录与新手友好开发 SOP（AGENTS.md + README.md + OpenSpec + .gitignore + .tmp/），或对已有项目执行目录结构与 GitHub 仓库卫生体检并在确认后安全整理。当用户新建项目、搭项目骨架、接入 OpenSpec 规范、检查项目结构是否杂乱或精简待上传 GitHub 的文件时使用；不用于功能开发（oil-plan）、慢测试拆分与分支治理（oil-govern）或业务写作。
license: MIT
compatibility: 脚本仅使用 Python 3.9+ 标准库；支持 Git 与 OpenSpec CLI（未安装 OpenSpec CLI 时自动降级生成等价目录与中文配置）；兼容 macOS、Linux 与 Windows。
metadata:
  version: "2.1.0"
---

# project-init

为项目立起清晰、长期迭代不乱、对开发小白友好的工程结构与开发 SOP，或在不动业务代码的前提下对已有仓库做结构与 GitHub 卫生体检、确认后安全整理。

`SKILL_DIR` 指当前 Skill 的绝对目录；`<python>` 指 Python 3.9+ 解释器（macOS/Linux 通常为 `python3`，Windows 通常为 `py -3`）；`INIT` 是 `<python> "$SKILL_DIR"/scripts/init_project.py` 的简写；`AUDIT` 是 `<python> "$SKILL_DIR"/scripts/audit_structure.py` 的简写。

## 先选模式

| 模式 | 适用场景 | 执行入口 | 默认停止点 |
| --- | --- | --- | --- |
| **新建项目（`new`）** | 空目录或尚未创建的新项目文件夹 | `INIT --mode new` | 完成骨架生成、校验与下一步引导 |
| **已有接入（`adopt`）** | 已有源码目录，要无损补齐规范壳、新手 SOP 与 `.tmp/` | `INIT --mode adopt` | 无损补齐治理壳并校准开发约定 |
| **结构体检与整理（`audit`）** | 已有项目目录杂乱、担心把垃圾或密钥推上 GitHub、想理顺目录归属 | `AUDIT` → 出对照表 → 确认后调整 | 输出体检报告与迁移对照表，等用户勾选后再改动 |

目标目录若已存在业务文件但用户说是新建，立刻停下来确认是改用 `adopt`、`audit` 还是换目录，绝不静默混写。

## 核心规则

- **OpenSpec 单一文档主线**：长期文档只保留 `README.md`（给人看的目录地图与开发 SOP）与 `openspec/specs/`（当前系统规格）；进行中的方案、设计与任务统一放 `openspec/changes/<任务名>/`，做完归档清空；过程调试垃圾统一进 `.tmp/`（已忽略，不进 Git）。若环境同时装有 `oil-dev` 系列技能，仅作为各阶段可选辅助，不另建 `docs/` 过程方案目录。
- **不覆盖已有资产、不擅自搬动文件**：`INIT` 默认跳过已存在的 `AGENTS.md`、`README.md` 与 `openspec/config.yaml`，并对 `.gitignore` 做增量合并（未经确认不加 `--force`）；`AUDIT` 严格只读，任何移动、移出追踪或删除操作都必须先列对照表由用户逐项确认。
- **不编造真实命令**：`AGENTS.md` 与 `README.md` 中的运行、快测与门禁命令，只有查实或实跑通过的才写入；尚未建立时保留 `<待补充...>` 占位符。
- **默认只改当前项目目录**：调用 `INIT` 时保持 `--openspec-tools none`，不悄悄修改本机全局配置；仅在用户明确要求时才调整全局工具配置。

## 工作流 A：新建或接入（`new` / `adopt`）

### 1. 静默检查目标与环境

只读检查目标路径是否为空、是否已有 `.git`、已有源码/配置文件以及本机是否装有 `git` 和 `openspec`。若处于 `adopt` 模式且目录较杂乱，可顺带跑一次只读 `AUDIT "<目标目录>" --json` 摸底。

### 2. 一次问清缺失信息

已有明确答案的项直接复用，只针对缺失项集中问一次（不超过 4 个短问题）：

1. **项目名称与一句话目标**：默认用目标文件夹名，确认做什么。
2. **结构形态**：单端项目（默认 `single`）还是多端联合项目（`monorepo`，放 `apps/`）。
3. **业务红线（可选）**：是否有绝对不能碰的底线（例如只读源文件、推 GitHub 前脱敏）。
4. **冲突确认（仅需要时）**：目录非空或已有 `AGENTS.md` 时，确认走 `adopt` 跳过原文件、先跑 `audit` 整理，还是允许覆盖。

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

若 `adopt` 模式下仓库已有真实运行、快测、门禁命令或明确的高风险目录，通过 `--run-cmd`、`--quick-test`、`--merge-gate`、`--high-risk`、`--do-not-edit` 一并传入；无法证实的项留空以保留占位符。

### 4. 核验结果并汇报

执行完成后核对三件事：

1. 检查脚本返回 `status: OK`，若出现 `openspec_mode: fallback` 或 `warnings`，如实说明原因。
2. 核对生成的 `AGENTS.md` 行数不超过 80 行、`README.md` 含目录地图与新手开发 SOP，且 `.tmp/` 已被 `.gitignore` 忽略。
3. 若处于 `adopt` 模式且已识别出真实快测命令，实跑一次确认可用；跑不通时改回占位符并在汇报中说明。

## 工作流 B：结构体检与安全整理（`audit`）

1. **只读采集客观事实**：运行 `AUDIT "<目标目录>" --json`（可按需传 `--max-file-mb 1.0` 调整大文件提醒阈值）。
2. **输出分级报告与迁移对照表**：按「高风险（密钥/环境文件进 Git）→ 中风险（构建垃圾进追踪、根目录临时/旧备份目录、缺少关键忽略规则、`AGENTS.md` 过长）→ 建议项（治理壳缺口、根目录散落文档、大文件提醒）」分条说明，并给出清晰的「原路径 → 建议动作/目标路径」对照表请用户勾选。
3. **仅执行用户勾选的整理动作**：
   - 挪动源码或文档优先用 `git mv` 保留历史，并检查是否有相对路径引用需要同步更新。
   - 清理误入 Git 的临时/缓存/密钥文件时，先补 `.gitignore` 再用 `git rm --cached` 移出追踪（保留本地文件不误删）。
   - 若同时缺少治理骨架，调用 `INIT --mode adopt` 无损补齐。
4. **整理后复验**：再次运行 `AUDIT "<目标目录>" --json` 对比前后风险计数，并跑一次项目快测（若有）确认未破坏原有引用。

## 完成后提示下一步

汇报末尾从下表按当前状态挑选最多 3 条（第一条标「推荐」），等用户选择后再继续：

| 候选动作 | 适用条件 | 说明与代价 |
| --- | --- | --- |
| 创建首个 Git 提交 | `git_initialized` 为真或工作区有新增/整理后的文件 | 把干净的初始化骨架或结构整理纳入版本记录，几秒完成 |
| 发起第一个需求提案 | 用户已有明确首版功能想法 | 在 `openspec/changes/` 对齐需求与假设，不直接写业务代码 |
| 补齐真实测试与高风险约定 | `AGENTS.md` 仍有 `<待补充...>` 且项目已有源码 | 结合项目配置或 `oil-govern` 扫描并填实开发约定，需读少量配置 |

## 资源导航

- [scripts/init_project.py](scripts/init_project.py)：零第三方依赖的项目骨架初始化与无损接入脚本。
- [scripts/audit_structure.py](scripts/audit_structure.py)：零第三方依赖的只读目录结构与 GitHub 仓库卫生体检脚本。
- [assets/AGENTS.md.tmpl](assets/AGENTS.md.tmpl)：精简常驻规范模板（≤ 80 行，OpenSpec 单主线，兼顾 `oil-dev` 可选协同）。
- [assets/README.md.tmpl](assets/README.md.tmpl)：面向开发小白的入口模板（含目录归属表、4 场景开发 SOP 与 GitHub 上传自检）。
- [assets/openspec-config.yaml.tmpl](assets/openspec-config.yaml.tmpl)、[assets/gitignore.tmpl](assets/gitignore.tmpl)：中文 OpenSpec 配置与防误传忽略规则模板。
- [tests/test_init_project.py](tests/test_init_project.py)、[tests/test_audit_structure.py](tests/test_audit_structure.py)：回归测试，仅在改动脚本或模板时运行。
