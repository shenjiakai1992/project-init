#!/usr/bin/env python3
"""Lightweight sample & template file contents for standard two-layer workspaces."""

from __future__ import annotations

from typing import Dict, List


def workspace_sample_files(project_name: str, today: str) -> Dict[str, str]:
    """Return relative workspace paths -> UTF-8 sample contents (all lightweight & non-intrusive)."""
    return {
        "01-docs/_示例-业务资料.md": (
            f"# 示例：业务资料沉淀 — {project_name}\n\n"
            "> 本文件为轻量示例，不影响开发。日常任务中沉淀出的通用产品知识、用户调研、品牌定位或第三方账号说明，"
            "都可以按主题放在 `01-docs/` 下长期保留。\n\n"
            "## 适合放进 `01-docs/` 的内容\n\n"
            "- 核心用户画像与业务流程说明\n"
            "- 竞品对比结论与商业模式思考\n"
            "- 通用品牌视觉素材、参考大图（不进代码 Git 仓库）\n"
        ),
        "02-tasks/_示例模板/1-开发示例/01-思考与记录.md": (
            "# 思考与讨论（开发任务示例）\n\n"
            "> 用于记录前期多轮沟通、业务背景、方案对比与关键取舍；聊清楚后再把定稿收口到 `02-需求说明.md`。\n\n"
            "## 问题背景\n\n"
            "- 当前痛点是什么？谁在什么场景下遇到？\n\n"
            "## 讨论与备选方案\n\n"
            "- 方案 A（推荐）：……\n"
            "- 方案 B：……\n"
        ),
        "02-tasks/_示例模板/1-开发示例/02-需求说明.md": (
            "# 需求说明（开发任务示例）\n\n"
            "- 状态：示例（真实任务填：进行中 / 待验收 / 暂缓 / 已完成）\n"
            "- 分支：`feat/YYYYMMDD-short-slug`\n"
            "- Worktree：`04-worktrees/feat-YYYYMMDD-short-slug`（单任务可留空，合并上线后清理）\n"
            "- OpenSpec：`03-repo/openspec/changes/<模块>-YYYYMMDD-short-slug`（小改动可写：无）\n"
            "- GitHub PR：`#<编号>`（合并后补填，便于日后回溯代码）\n\n"
            "## 1. 这次要做什么（人话版）\n\n"
            "- 站在使用者视角描述新增或改动后的体验。\n\n"
            "## 2. 本期明确不做\n\n"
            "- 列出暂时不展开的边界，避免范围蔓延。\n\n"
            "## 3. 验收标准\n\n"
            "- [ ] 关键路径实测通过，体验符合 `03-原型相关/` 预期。\n"
        ),
        "02-tasks/_示例模板/1-开发示例/03-原型相关/README.md": (
            "# 原型相关（示例）\n\n"
            "放置本需求涉及的交互 HTML 原型、界面草图、流程图或截图标注。\n"
            "提示：HTML 页面引用的同目录静态图片或脚本，文件名尽量避免空格和特殊符号。\n"
        ),
        "02-tasks/_示例模板/2-设计示例/01-思考与记录.md": (
            "# 思考与记录（设计 / 生图任务示例）\n\n"
            "- 风格方向：……\n"
            "- 关键提示词（Prompt）与参数记录：……\n"
            "- 筛图反馈与迭代意见：……\n"
        ),
        "02-tasks/_示例模板/2-设计示例/02-产出说明.md": (
            "# 产出说明（设计 / 生图任务示例）\n\n"
            "- 状态：示例\n"
            "- 最终选用清单：记录 `03-图片素材/C类-选定成品/` 中每张图的用途。\n"
            "- 长期沉淀去向：通用品牌图复制到 `01-docs/`；需打包进界面的小素材压缩后放入 `03-repo/`。\n"
        ),
        "02-tasks/_示例模板/3-运营示例/01-思考与记录.md": (
            "# 思考与记录（运营任务示例）\n\n"
            "- 目标渠道与受众：……\n"
            "- 选题方向、节奏与数据目标：……\n"
        ),
        "02-tasks/_示例模板/3-运营示例/02-产出说明.md": (
            "# 产出说明（运营任务示例）\n\n"
            "- 状态：示例\n"
            "- 核心文案定稿与执行排期（相关表格、配图放入 `03-运营物料/`）。\n\n"
            "## 执行清单\n\n"
            "- [ ] 文案与配图终审\n"
            "- [ ] 发布并记录复盘数据\n"
        ),
        "02-tasks/_示例模板/3-运营示例/03-运营物料/README.md": (
            "# 运营物料（示例）\n\n"
            "放置本次运营任务产出的表格、配图、海报或发布素材。\n"
        ),
        "02-tasks/_示例模板/4-思考示例/01-思考与记录.md": (
            "# 思考与记录（纯思考 / 调研任务示例）\n\n"
            "- 核心问题拆解：……\n"
            "- 多轮讨论与外部参考要点：……\n"
        ),
        "02-tasks/_示例模板/4-思考示例/02-结论与沉淀.md": (
            "# 结论与沉淀（纯思考 / 调研任务示例）\n\n"
            "- 状态：示例\n"
            "- 核心结论摘要（3–5 条）：……\n"
            "- 是否需要沉淀到 `01-docs/`：是 / 否（若需要，写明目标文档名）。\n"
        ),
        "02-tasks/_示例模板/4-思考示例/03-参考资料/README.md": (
            "# 参考资料（示例）\n\n"
            "放置本次思考或调研引用的截图、对比表与原始参考文件。\n"
        ),
    }


def workspace_sample_dirs() -> List[str]:
    """Empty structural directories created inside the two-layer workspace (not inside Git)."""
    return [
        "02-tasks/_示例模板/1-开发示例/_tmp",
        "02-tasks/_示例模板/2-设计示例/03-图片素材/A类-参考图",
        "02-tasks/_示例模板/2-设计示例/03-图片素材/B类-风格探索",
        "02-tasks/_示例模板/2-设计示例/03-图片素材/C类-选定成品",
        "02-tasks/_示例模板/2-设计示例/_tmp",
        "02-tasks/_示例模板/3-运营示例/_tmp",
        "02-tasks/_示例模板/4-思考示例/_tmp",
        "02-tasks/_archive",
        "04-worktrees",
    ]


def repo_initial_spec_files(project_name: str, summary: str, today: str) -> Dict[str, str]:
    """Starter spec files inside 03-repo/openspec/specs/ (created only when missing)."""
    return {
        "openspec/specs/roadmap.md": (
            f"# 工程路线图 — {project_name}\n\n"
            f"> {summary}\n\n"
            "## 当前阶段\n\n"
            f"- {today}：初始化标准工程骨架与 OpenSpec 规格库。\n\n"
            "## 后续演进方向\n\n"
            "- 在此维护面向工程版本的里程碑；日常零碎想法与非开发待办记录在外层 `01-docs/01-项目待办.md`。\n"
        ),
        "openspec/specs/design/README.md": (
            "# 全局 UI 设计规范（进 Git）\n\n"
            "本目录存放**已定稿、长期约束代码实现的 UI 设计规范**（如 `design.md`、颜色/字体/组件预览 `.html`）。\n\n"
            "- 单次需求的局部草图或交互原型：放外层 `02-tasks/<任务>/03-原型相关/`。\n"
            "- 品牌大素材、参考图包：放外层 `01-docs/`（不进代码仓）。\n"
        ),
    }
