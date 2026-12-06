# project-init

为新项目快速初始化干净、团队化的工程治理壳，或为已有代码库无损接入 OpenSpec 规格流与 `oil-dev` 开发约定。

## 解决什么问题

- **避免目录杂乱**：用 `openspec/specs/` 保留当前有效说明书、用 `openspec/changes/` 隔离进行中的任务、用 `.tmp/` 隔离所有过程垃圾，不再维护多层手工文档目录或本地回收站。
- **把沟通与工程红线一次配好**：初始化即生成不超过 80 行的精简 `AGENTS.md` 与中文 `openspec/config.yaml`，固定「先确认假设再开发」「小修直达、大改走提案」「提交前审查」的协作节奏。
- **安全可重跑**：内置确定性 Python 脚本，支持预览（`--dry-run`）、已有项目无损接入（`adopt`）、`.gitignore` 安全合并与 OpenSpec 缺失自动降级。

## 生成的目录结构

默认单端结构（`--layout single`）：

```text
<project-name>/
├── AGENTS.md           # 精简常驻规则与 oil-dev 开发约定
├── README.md           # 项目说明与运行/测试入口
├── .gitignore          # 忽略 .tmp/、系统文件、密钥与常见构建产物
├── openspec/
│   ├── config.yaml     # 中文规格产出与提案/归档规则
│   ├── specs/          # 当前有效系统规格
│   └── changes/        # 进行中的任务隔离盒（含 archive/）
├── src/                # 源码目录（多端模式替换为 apps/）
├── tests/              # 自动化测试（多端模式按各端组织）
└── .tmp/               # 过程调试与临时产物隔离区（不进 Git）
```

## 安装与使用

将本目录放入支持 Agent Skills 标准的全局技能目录即可启用。对 Agent 直接说出：

- 「帮我在这个目录初始化一个新项目」
- 「给这个已有代码库接入 OpenSpec 和工程规范」

如需手动调试脚本，可直接运行预览：

```bash
python3 scripts/init_project.py /path/to/new-project \
  --mode new \
  --layout single \
  --name "my-project" \
  --summary "一句话描述项目目标" \
  --dry-run
```

## 兼容范围与安全边界

- **运行环境**：Python 3.9+ 标准库即可运行，无第三方依赖；已验证 macOS，Linux 与 Windows 路径处理采用跨平台 `pathlib` 并在待实机验证范围。
- **外部工具**：自动联动本机 `git` 与 `openspec` CLI；未安装 `openspec` 时自动降级生成等价目录与 `openspec/config.yaml`。
- **数据与覆盖保护**：不读取或写入密钥、不联网外传数据、默认不修改本机全局配置；除非显式传入 `--force`，绝不覆盖已有业务代码、`AGENTS.md`、`README.md` 或已有 `openspec/config.yaml`。

## 运行回归测试

```bash
python3 -m unittest discover -s tests -p "test_*.py" -v
```
