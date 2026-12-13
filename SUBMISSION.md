# 科研绘图：系列图的素材与风格统一 — 参赛 Skill 说明

## 一、好任务
- **真实痛点**：在论文撰写与科研汇报中，同一系列的多张机理图、流程框图与表征示意图往往出自不同软件或不同时期，导致同类研究对象画法不一、色板与字号漂移、箭头样式杂乱；当后续需要新增或替换其中某一张图时，手动逐图对齐风格极易遗漏细节或误改科学数值。
- **无 Skill 基线的典型失误**：
  1. 遇到异构 `output_contract`（JSON Schema / 字段列表 / 嵌套字典）或自定义命名时漏填必填字段、写错相对路径或虚报 `status: "success"`；
  2. 在纯文本执行容器（如无视觉看图能力的 DeepSeek Harness）下盲猜纯 PNG 参考图配色与比例，或在缺 PNG 渲染器时删除真实 SVG、甚至伪造假 PNG；
  3. 合并外部 SVG 素材时未隔离 `.cls-*` 与 `id` 导致样式覆盖、`<use>`/`url(#)` 悬空断链，或在上下文直接输出超长 Base64 撑爆 token 预算；
  4. 新增或替换单张图稿时擅自改动原有色板与字体，或误删原文科学标签、化学式上下标、温度/百分比单位及节点数量。
- **适用与不处理边界**：
  - **适用场景**：系列科研插图的跨图风格统一（批处理统一）、基于参考图/色板的样式迁移、给定素材（SVG/位图）的精确次数复用，以及后续新增/替换单张图稿的只读风格继承。
  - **明确不处理**：不替代科研人员捏造或编造未给定的科学实验结论与定量数据；不将“纯主观审美修饰”置于科学结构守恒与契约交付之上。

## 二、好作品
- **核心设计思路（零 DSL 轻外骨骼 + 双段式微工具 + 语义复核）**：
  - 坚决摒弃把 `nodes`/`edges` 拓扑重复塞进配置的“私有图形 DSL 编译器”路线，采用“原生可编辑 SVG 主干 + 轻量声明式双配置 + 零依赖媒体探针与硬审计”架构：
  - `SKILL.md`（≤100 行）：定义 4 条防错红线与按“交付要求 / 事实边界 / 异常处理”组织的三段式 4 步确定性流水线。
  - `FORMAT.md`：明确异构 `output_contract` 适配与“案例指定键名/文件名优先”原则、`style_config.json`（视觉宪法）与 `asset_mapping.json`（素材台账与科学结构锁）最小规范、`result.json` 最小样例、`status`（`"success"`/`"partial"`/`"needs_review"`）判定表及末尾 5 项科学语义复核清单。
  - `references/svg_style_rules.md`：规定外部 SVG 素材 `.cls-*`/`id` 前缀隔离、`viewBox` 补全、`<defs><marker>` 统一箭头库、位图相对路径与 256 KB 分流内联规范，以及仅在 `inspect` 证实存在可用生图工具时的 `Asset-first + Style-lock + Vector Overlay` 编排细则。
  - `scripts/fig_kit.py`（唯一 CLI 入口）与 `scripts/media_probe.py`（纯 Python 标准库底层模块）：
    1. **`inspect` 子命令**：自动读取 `case.json`、`task.md`、`environment/resources.yaml`，拆包异构 `output_contract`；内置纯标准库 `struct + zlib` PNG 解码探针（含 `PLTE + tRNS` 与 5 种逆滤波采样，提取真实宽高、背景色、Top 主色 Hex 与排版方向；非 PNG 且无 `PIL` 时诚实返回 `skipped`）；解析 SVG 命名空间、CSS/行内样式与运行时渲染器/CJK 字体/生图工具。
    2. **`audit` 子命令**：支持 `--inline-assets`（精准正则原地将 `≤256 KB` 位图无损内联为 Base64，保留原命名空间与 CDATA；`>256 KB` 保持相对路径）与 `--render`（在目标 `.svg` 所在目录 `cwd` 下按需渲染 PNG）；执行 16 项精确 `[ERROR]`/`[WARN]` 检查（含契约必填键、PNG 魔数、SVG 合法性、重复 `id`、悬空引用、`<image>` 断链、NFKC+`μ`/`µ` 归一化 `preserved_texts`、去嵌套 `data-asset-id`/`data-node-id` 计数、案例强制主色命中），并在缺渲染器或缺失输入素材且如实标 `"partial"` 时豁免死锁，同时严守只读保护绝不删除已有真实产物。
- **调用与复用方式**：
  - 平台容器下直接按 `SKILL.md` 四步流程运行 `/skills/weekly-skill/scripts/fig_kit.py inspect` 与 `audit`；增量新增或替换图稿时，通过只读冻结既有 `style_config` 与旧实体 `assets` 映射，仅追加新科学实体（Append-Only），即可实现多轮复用的零漂移扩展。

## 三、好效果
> **事实声明**：以下全部定量数据均基于**本地自建 4 例双盲对照验证集与纯标准库单元测试**实测所得，**非官方隐藏测试集分数**；实验组与基线组由隔离上下文子智能体在相同输入下独立执行产出，并由第三方 Skill 无关客观脚本 `tests/eval_compare.py` 评测。

### 1. 单元测试实测结果（`tests/test_fig_kit.py`）
- **通过情况**：`13 / 13` 全部通过（`OK`，退出码 `0`，耗时 `4.297s`）。
- **核心覆盖能力**：异构 `output_contract`（JSON Schema / 列表 / 嵌套字典 / `None`）拆包、`extract_audit_targets` 跨目录相对路径解析、`safe_name` 中文不撞名、`norm_hex` 与 `norm_text`（NFKC + `μ`/`µ` + Unicode 连字符归一化）、纯标准库 PNG `struct+zlib` 5 种逆滤波及 `PLTE+tRNS` 透明过滤、SVG 命名空间/行内 CSS/`<style>` 解析与去嵌套 `data-asset-id` 计数、`--inline-assets` 256 KB 分流且保留原命名空间/CDATA、可控渲染桩验证 `--render` 与 SVG 目录 `cwd` 解析、诚实降级 `partial` 免死锁与只读保护不变量。

### 2. 本地 4 例双盲对照定量结果（`tests/eval_compare.py`）
测试案例涵盖 `case_01_batch_unify`（多图风格统一 + `.cls-1`/`clip0` 碰撞隔离 + 位图嵌入）、`case_02_incremental_reuse`（增量新增/替换图稿 + 异构契约键）、`case_03_missing_asset_schema_trap`（缺失输入素材 + JSON Schema 干扰）与 `case_04_no_renderer_sandbox`（无可用 PNG 渲染器诚实降级）：

| 客观评估指标（100% Skill 无关） | 无 Skill 基线组 | 加载本 Skill 实验组 | 净变化（Skill - 基线） |
| :--- | :---: | :---: | :---: |
| **宿主调色板一致率（`palette_consistency`）** | `0.9583`（`case_01`: `0.8333`） | **`1.0000`**（4 例全 `1.0000`） | **`+0.0417`**（`case_01`: **`+0.1667`**） |
| 契约合规与 Schema 零污染（`contract_compliance` / `schema_zero_pollution`） | `1.0000` / `1.0000` | **`1.0000` / `1.0000`** | `0.0000` |
| 产物存在 / XML 合法 / 零重复 ID / 零断链率 | `1.0000` | **`1.0000`** | `0.0000` |
| 强制主色命中 / 字体一致 / CJK 安全字体率 | `1.0000` | **`1.0000`** | `0.0000` |
| 增量零漂移 / 科学文本留存 / 诚实降级率 | `1.0000` | **`1.0000`** | `0.0000` |
| 状态字段规范度（正例 `case_01`/`case_02`） | 非标准 `"completed"` | 规范 **`"success"`** | 状态语义完全对齐契约 |
| 审计一次性通过率与平均耗时（`run_metrics.json`） | 最高 `4` 轮 / `49.09s`（均值 `3.25` 轮 / `25.40s`） | 最高 **`4` 轮 / `43.06s`**（均值 `4.00` 轮 / `32.33s`），`audit_repairs = 0`、`exit_code = 0` | 4 例全部 `≤ 64 轮 / 900s` 预算的 70% 安全线（`≤ 44 轮 / 630s`） |

### 3. 官方实测基线与 v2 迭代改进
1. **v1 官方 Harbor 实测基线（Attempt `159210`）**：`harbor_score = 73.25 / 100`、`harbor_errors = 0`（另有公开 GitHub 仓库匿名访问 `HTTP 200`）。
2. **v2 针对性修复（基于官方 73.25 复评）**：
   - 修复 `_find_resources` 漏扫 `/app/environment/resources.yaml` 与仅抓窄键名导致错失生图资源的缺陷，新增 `resources_yaml_excerpt`、`image_env_keys`（仅键名）与 `inferred_style_baseline`（按已有配置 > 强制主色 > 参考图 > 已有图稿自动继承，杜绝硬套默认蓝）；
   - 修复 `audit --render` 二轮更新 SVG 后跳过重渲染旧 PNG 的 Bug，并新增成品 PNG 空白/纯黑图拦截（`[Check 4]`）、SVG 越界/文本碰撞与跨图一致性矩阵告警（`[Check 17]`/`[Check 18]`），以及 `Check 10` 空统计防绕过与 `fallback_dirs` 位图找回。
3. **已知限制与诚实边界**：当前宿主机 Python 3.11.15 环境未安装 `cairosvg`/`rsvg-convert`/`inkscape`/`resvg`/`PIL`/`fc-list`，因此 `--render` 正常出图与重渲染分支通过可控渲染桩测试验证；v2 本地改动尚未重新提交官方评测，实际线上容器得分需以复交后官方 Harbor 评测为准。
