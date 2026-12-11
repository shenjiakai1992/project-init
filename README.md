# project-init

为新项目初始化目录清晰、对开发小白友好的**两层项目工作区骨架**（资料/任务/代码仓/并行分支区），支持将已有单层代码仓库无损迁入标准工作区（`wrap`），并提供只读目录结构与 GitHub 仓库卫生体检（`audit`）。

## 解决什么问题

- **主干纯英文、旁支随便用中文**：把资料（`01-docs/`）和过程任务（`02-tasks/`）与业务代码仓（`03-repo/`）物理分离；主干路径全英文规避构建链与脚本编码坑，资料与任务内部可用中文且不污染 GitHub。
- **开箱即用的四段式任务模板与看板**：初始化即自带 4 套轻量示例（开发、设计/生图、运营、思考），统一遵循 `01-思考与记录` / `02-产出或需求` / `03-附件目录` / `_tmp` 结构，配动态 `01-任务看板.md` 与 `01-项目待办.md` 方便追踪与定期清理。
- **严谨的 OpenSpec 与多会话 Worktree 协作**：外层 `AGENTS.md`、内层 `03-repo/AGENTS.md` 与 `openspec/config.yaml` 三处写入 OpenSpec 分级确认与完整性硬约束（严禁跳过或照抄），并预留 `04-worktrees/` 支撑多会话多分支物理隔离开发。
- **无损迁入与只读体检**：支持 `--mode wrap` 将已有单层 Git 仓库（含完整 `.git` 历史）整体无损移入 `03-repo/`；支持只读体检脚本自动排查密钥、垃圾文件、中文主干路径与治理缺口。

## 生成的两层工作区结构

```text
<project-name>/                               # 主干路径必须纯英文
├── README.md                                 # 1 页项目总览与目录速查卡
├── AGENTS.md                                 # 外层工作区协作总规矩（≤ 80 行）
├── 01-docs/                                  # 长期项目资料（内部可用中文，不进代码 Git）
│   ├── 00-目录说明与协作手册.md               # 给开发小白看的白话词典与完整 SOP
│   ├── 01-项目待办.md                        # 项目级全局待办池（近期要做 / 想法池 / 已完成）
│   └── _示例-业务资料.md
├── 02-tasks/                                 # 任务中心（内部可用中文，不进代码 Git）
│   ├── 00-任务使用说明.md                     # 命名规范、四段式结构与清理指南
│   ├── 01-任务看板.md                        # 动态状态与更新时间总账
│   ├── _示例模板/                             # 收拢 4 套示例：1-开发 / 2-设计 / 3-运营 / 4-思考
│   └── _archive/                             # 已完结任务归档区
├── 03-repo/                                  # 【唯一 Git 仓库 & GitHub 推送主体】
│   ├── .git/
│   ├── .gitignore                            # 忽略 .tmp/、openspec/changes/、密钥与构建产物
│   ├── README.md                             # GitHub 首页说明与推送自检
│   ├── AGENTS.md                             # 纯工程规范（≤ 80 行，OpenSpec 与 PR 红线）
│   ├── src/ & tests/（或 apps/ & server/）
│   └── openspec/
│       ├── config.yaml                       # 中文规则 + 完整性禁令 + 归档至本地 archive/
│       ├── specs/                            # 当前生效的系统规格与定稿 UI 设计规范（进 Git）
│       └── changes/                          # 大需求开发期变更单（仅本地，含 archive/）
└── 04-worktrees/                             # 多会话并行分支隔离区（平时为空）
```

## 安装与使用

将本目录放入支持 Agent Skills 标准的全局技能目录即可启用。对 Agent 直接说出：

- 「帮我在这个空目录初始化一个新项目」
- 「把这个已有代码仓库无损升级成标准两层工作区」
- 「帮我给这个项目做一次目录结构体检，检查 GitHub 上传卫生」

### 手动调试命令

预览新建两层工作区：

```bash
python3 scripts/init_project.py /path/to/my-project \
  --mode new \
  --layout single \
  --name "my-project" \
  --summary "一句话描述项目目标" \
  --dry-run
```

预览将已有单层代码仓库无损迁入 `03-repo/`：

```bash
python3 scripts/init_project.py /path/to/existing-repo \
  --mode wrap \
  --layout monorepo \
  --name "existing-repo" \
  --dry-run --json
```

只读运行工作区与 GitHub 卫生体检：

```bash
python3 scripts/audit_structure.py /path/to/my-project --max-file-mb 1.0
```

## 兼容范围与安全边界

- **运行环境**：Python 3.9+ 标准库即可运行，无第三方依赖；已验证 macOS，路径与文件操作采用跨平台 `pathlib`。
- **外部工具**：联动本机 `git` 与 `openspec` CLI；未安装 `openspec` 时自动降级生成等价结构与配置；GitHub 远端关联复用本机现有 Git 认证，不保存任何凭据。
- **覆盖与迁移保护**：主干路径含非 ASCII 字符默认拦截；`wrap` 遇 Git 未提交改动默认拦截；除非显式传 `--force`，绝不覆盖已有业务代码、`AGENTS.md`、`README.md` 或 `openspec/config.yaml`；体检脚本严格只读。

## 运行回归测试

```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
```
