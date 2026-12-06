# project-init

为新项目快速初始化目录清晰、对开发小白友好的工程治理壳，为已有代码库无损接入 OpenSpec 规格流与新手开发 SOP，并提供**目录结构与 GitHub 仓库卫生体检**能力。

## 解决什么问题

- **目录归属一目了然，长期迭代不乱**：明确区分源码（`src/` 或 `apps/`）、当前有效规格（`openspec/specs/`）、进行中任务（`openspec/changes/`，归档即清空）与本地临时垃圾（`.tmp/`，绝不进 Git），并在 `README.md` 里提供带「是否上传 GitHub」列的目录地图。
- **对开发小白友好的单一主线 SOP**：以 OpenSpec 为唯一文档与任务状态主线，在 `README.md` 内置「改小问题 / 做新功能 / 修 Bug / 上传 GitHub 前 30 秒自检」四场景白话 SOP；同时保持 `AGENTS.md` ≤ 80 行只给 AI 看（如装有 `oil-dev` 可按需辅助，没装也能完整跑通）。
- **已有项目结构体检与安全整理**：内置只读体检脚本 `scripts/audit_structure.py`，自动发现根目录散落垃圾/旧备份目录、误入 Git 的 `.env`/密钥/缓存/大文件以及 `.gitignore` 缺口，先出分级报告与迁移对照表，经确认后再安全归位。
- **安全可重跑**：零第三方依赖（仅用 Python 3.9+ 标准库），支持 `--dry-run` 预览、`adopt` 无损接入、`.gitignore` 增量合并与 OpenSpec CLI 缺失自动降级。

## 生成的目录结构

默认单端结构（`--layout single`）：

```text
<project-name>/
├── AGENTS.md           # 给 AI 看的精简常驻规范（≤ 80 行，OpenSpec 单主线）
├── README.md           # 给人看的项目入口、目录归属表、新手开发 SOP 与 GitHub 上传自检
├── .gitignore          # 忽略 .tmp/、缓存、系统文件、密钥与常见构建产物
├── openspec/
│   ├── config.yaml     # 中文规格产出与提案/归档规则
│   ├── specs/          # 当前有效系统规格（全局说明书）
│   └── changes/        # 进行中的任务隔离盒（归档后清空，含 archive/）
├── src/                # 源码目录（多端模式替换为 apps/）
├── tests/              # 自动化测试（多端模式按各端组织）
└── .tmp/               # 过程调试与临时产物隔离区（不进 Git，任务完即删）
```

## 安装与使用

将本目录放入支持 Agent Skills 标准的全局技能目录即可启用。对 Agent 直接说出：

- 「帮我在这个目录初始化一个新项目」
- 「给这个已有代码库接入 OpenSpec 和清晰开发规范」
- 「帮我给这个项目做一次目录结构体检，看看准备上传 GitHub 有没有多余垃圾」

### 手动调试命令

预览初始化骨架：

```bash
python3 scripts/init_project.py /path/to/new-project \
  --mode new \
  --layout single \
  --name "my-project" \
  --summary "一句话描述项目目标" \
  --dry-run
```

只读运行结构与 GitHub 卫生体检：

```bash
python3 scripts/audit_structure.py /path/to/existing-project --max-file-mb 1.0
```

## 兼容范围与安全边界

- **运行环境**：Python 3.9+ 标准库即可运行，无第三方依赖；已验证 macOS，路径处理采用跨平台 `pathlib`。
- **外部工具**：自动联动本机 `git` 与 `openspec` CLI；未安装 `openspec` 时自动降级生成等价目录与 `openspec/config.yaml`。
- **数据与覆盖保护**：不联网外传数据、默认不修改本机全局配置；除非显式传入 `--force`，绝不覆盖已有业务代码、`AGENTS.md`、`README.md` 或 `openspec/config.yaml`；体检脚本严格只读，绝不擅自移动或删除任何文件。

## 运行回归测试

```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
```
