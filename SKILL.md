---
name: scientific-figure-series-unifier
description: 科研绘图系列图的素材复用与风格统一 Skill。指导 AI 探测输入图稿、素材与参考图及 output_contract，统一对象画法、图标、配色与 CJK 安全字体，支持新增与替换图稿的只读继承，交付可编辑 SVG、按需 PNG 预览、可复用配置与合法 result.json。
---

# 科研绘图：系列图素材与风格统一

## 一、核心防错红线
1. **禁止私有图形 DSL 编译器**：`style_config.json` 仅存视觉参数，`asset_mapping.json` 仅存素材台账与科学结构锁；严禁重复手写 `nodes`/`edges` 坐标与拓扑编译器。
2. **禁止手吐 Base64**：SVG 引用位图一律写相对路径 `href="assets/..."`，严禁在上下文直接生成 Base64；交由 `audit --inline-assets` 自动内联 `≤256 KB` 小图。
3. **禁止伪造或清空已有产物**：缺渲染器或输入素材缺失时，绝不伪造替代图或清空已有 `.svg` 路径，必须保留真实产物并标 `"partial"`。
4. **修复上限 ≤ 2 轮**：`audit` 发现 `[ERROR]` 最多局部修复 2 轮；受客观沙盒环境阻塞时按 `FORMAT.md` 诚实降级落盘。

| 关键路径 / 状态 | Harbor 容器约定 | 说明 |
| :--- | :--- | :--- |
| Skill 挂载根目录 | `/skills/weekly-skill` | 包含 `SKILL.md`、`FORMAT.md`、`scripts/`、`references/` |
| 运行时输入 | `/input/case.json`、`task.md` | 异构契约与案例要求 |
| 工作与输出目录 | `/app/work` → `/app/output/result.json` | 产物路径相对 `result.json` 所在目录解析 |
| 状态取值 | `"success"` / `"partial"` / `"needs_review"` | 遇阻塞诚实降级并填写 `limits`/`uncertainty` |

## 二、四步确定性流水线

### Step 1：环境与输入探底（`inspect`）
- **交付要求**：
  - 执行探底命令：
    `python3 -B /skills/weekly-skill/scripts/fig_kit.py inspect --input /input/case.json --workdir /app/work`
    （本地调试可用相对路径 `python3 -B scripts/fig_kit.py inspect --input <case.json>`）。
  - 读取返回的 `case_id`、`task_mode`、`output_contract`、`figures`、`assets`、`reference_styles`、`existing_configs`（含摘要）、`inferred_style_baseline`、`constraints` 及 `env`（含 `resources_yaml_excerpt` 与 `image_env_keys`）。
- **事实边界**：
  - 仅以 `inspect` 实测的文件存在性、PNG 统计色板/尺寸及 `resources_yaml_excerpt` 工具列表为准；若容器已配置生图模型/API，严禁跳过不调用。
  - 若非 PNG 参考图返回 `probe_status: "skipped"`，严禁脑补未测出的配色或布局。
- **异常处理**：
  - 声明素材 `exists: false` 时立即登记缺口，绝不伪造文件。
  - `env.best_renderer` 为 `null` 时记录“无 PNG 渲染器”，提前按诚实降级分支规划交付。

### Step 2：契约对齐与双配置锁定
- **交付要求**：
  - 完整读取同目录 `FORMAT.md` 与 `references/svg_style_rules.md`。
  - 若 `output_contract` 指定配置键名或文件名（如 `style_manifest.json`、`asset_to_stage_mapping`），100% 优先服从；未指定时默认落盘 `style_config.json` 与 `asset_mapping.json`。
  - 锁定画布宽高/方向、CJK 安全字体栈、主辅色板、描边圆角及每图 `expected_node_count`/`used_assets`/`preserved_texts`；**视觉参数优先继承 `inferred_style_baseline`（已有配置 > `mandatory_colors` > 参考图实测 > 既有图稿），严禁有参考图或旧图时照抄默认蓝 `#2563EB`**。
- **事实边界**：
  - 当 `task_mode` 为 `incremental_add_or_replace` 或存在 `existing_configs` 时，既有视觉参数与旧实体映射**只读冻结**，仅允许追加新科学实体（Append-Only）。
- **异常处理**：
  - 若参考图配色与 `case.json` 的 `mandatory_colors` 冲突，以 `mandatory_colors` 为硬约束并保留全部原文科学标签与单位（`%`、`℃`、`μ`、上下标）。

### Step 3：原生可编辑 SVG 合成与素材复用
- **交付要求**：
  - 合成或统一全系列可编辑 `.svg`：设置完整 `viewBox`、`<defs>` 共享 `<symbol>` 与 `<marker>` 统一箭头库，并在复用对象/节点上附加 `data-asset-id` 与 `data-node-id`；严格遵守 `svg_style_rules.md` 防重叠与统一栅格准则。
  - 外部 `.svg` 素材合并时按 `references/svg_style_rules.md` 加唯一前缀（可用 `inspect` 返回的 `safe_prefix`）隔离 `.cls-*`/`.st*` 与 `id`。
  - 当 `inspect` 证实 `env.image_gen_tools` 或 `env.image_env_keys` 非空且存在非几何插画缺口时，按 `Asset-first + Style-lock + Vector Overlay` 生成无文字纯底原子素材存入 `assets/` 并跨图复用（若案例要求整图风格迁移则固化 `prompt_style_lock`）；无生图工具环境以原生可编辑 SVG 合成即属正常完成态。
- **事实边界**：
  - 严禁跨图擅自更改主字体族、流向（LR/TB）或遗漏 `preserved_texts`。
- **异常处理**：
  - 沙盒缺少目标商业字体时，应用 `env.recommended_font_family` 作为安全回退字体栈。
  - 确认同文档内无重复 `id` 及悬空 `<use>`/`url(#)` 引用。

### Step 4：硬审计、语义复核与诚实落盘
- **交付要求**：
  - 执行硬审计：
    `python3 -B /skills/weekly-skill/scripts/fig_kit.py audit --input <case.json> --output <result.json> --render --inline-assets`
  - 逐项核对 `FORMAT.md` 末尾语义复核清单后写入最终 `result.json`。
- **事实边界**：
  - 仅当 `audit` 返回退出码 `0`、0 条 `[ERROR]` 且契约要求的全部产物（含要求时的合法 PNG）均在磁盘有效存在，方可置 `status: "success"`。
- **异常处理**：
  - `audit` 返回 `1` 时仅针对 `[ERROR]`（含纯白/坏图 PNG）做局部修补，并优先处理高危文本重叠/越界（`Check 17`）与跨图漂移（`Check 18`）`[WARN]`（最多 2 轮）。
  - 若因沙盒缺渲染器导致 PNG 无法生成，或案例输入素材本身缺失，保留全部真实 SVG 与配置路径，置 `status: "partial"` 并填实 `limits`/`uncertainty` 后重跑 `audit` 确认返回 `0`。
