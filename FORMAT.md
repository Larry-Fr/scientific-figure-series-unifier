# 输出契约与配置文件规范（FORMAT.md）

本文档定义系列图风格统一任务的契约适配原则、可复用双配置最小规范、`result.json` 格式、`status` 判定标准及末尾语义复核清单。

---

## 一、异构 `output_contract` 适配与命名优先原则

测试案例的 `case.json` 中 `output_contract` 可能呈 **JSON Schema**、**字段名列表**、**嵌套字典** 或 **`null`** 四种形态：
1. **案例指定键名/文件名优先**：若契约明确要求特定键名（如 `unified_figures`、`generated_artifacts`、`reusable_config`、`style_manifest`、`asset_to_stage_mapping`）或特定文件名（如 `style_manifest.json`），**100% 无条件服从案例契约写入**。
2. **相对路径解析基准**：`result.json` 中所有输出文件相对路径均优先相对 `result.json` 所在目录（如 `/app/output`）解析；不存在时再回退当前工作目录。
3. **禁止空置真实路径**：即便 PNG 渲染失败，真实生成的 `.svg` 路径与配置文件路径也必须如实保留在 `result.json` 中，绝不可置为 `null` 或 `[]`。

---

## 二、可复用双配置最小规范（默认格式）

当 `output_contract` 未规定自定义文件名或合并格式时，采用以下扁平双文件结构（**严禁在配置中重复编写 `nodes`/`edges` 拓扑或像素坐标编译器**）：

### 1. `style_config.json`（视觉宪法）
> **占位警告**：下方色值（如 `#2563EB`）仅为 JSON 键结构占位。**严禁照抄默认蓝！** 必须按 `inspect` 返回的 `inferred_style_baseline` 优先级（已有配置 > `mandatory_colors` > 参考图实测 > 既有图稿）填入真实视觉参数。
```json
{
  "canvas": { "width": 1200, "height": 720, "background": "#FFFFFF", "orientation": "LR" },
  "fonts": {
    "family": "Noto Sans CJK SC, Arial, Liberation Sans, DejaVu Sans, sans-serif",
    "sizes": { "title": 18, "section": 14, "body": 12, "note": 10 }
  },
  "palette": {
    "primary": "#2563EB",
    "secondary": "#0D9488",
    "accent": "#D97706",
    "panel_bg": "#F8FAFC",
    "stroke": "#334155",
    "text": "#0F172A",
    "role_map": {}
  },
  "stroke": { "panel_width": 1.75, "connector_width": 1.5, "radius": 8, "arrow": "arrow-solid" },
  "prompt_style_lock": "flat scientific vector illustration, clean uniform outline, pure white background, no text or labels"
}
```
- `canvas`：统一画幅基准、背景色（十六进制 Hex）与主排版流向（`LR` / `TB` / `grid`）。
- `fonts`：CJK 安全回退字体栈与 4 级规范字号（标题/分区/正文/注释）。
- `palette`：全系列允许的宿主层规范 Hex 色板及对象语义角色映射（`role_map`）。
- `stroke`：统一面板边框宽度、连接线宽度、圆角半径与 `<marker>` 样式 ID；`prompt_style_lock`（可选）用于锁定生图模型画风。

### 2. `asset_mapping.json`（素材台账与科学结构锁）
```json
{
  "assets": {
    "asset_catalyst": {
      "source": "assets/catalyst.svg",
      "symbol_id": "asset-catalyst",
      "mode": "svg_symbol",
      "size": [48, 48]
    }
  },
  "figures": {
    "fig_1": {
      "orientation": "LR",
      "expected_node_count": 4,
      "used_assets": { "asset_catalyst": 2 },
      "preserved_texts": ["Calcination 500 ℃", "TiO₂"]
    }
  }
}
```
- `assets`：每个科研实体的原始素材路径、SVG `<symbol>` ID、嵌入方式（`svg_symbol` / `image_inline` / `image_rel` / `vector_native`）与基准尺寸。
- `figures`：记录每张图稿的流向锁、节点总数锁、预期素材引用次数及需保留的科学文本锚点。
- **增量新增/替换继承协议**：若 `existing_configs` 已存在或任务为新增/替换单图，既有 `style_config` 与已登记 `assets` **只读冻结**；仅对新出现的科学实体执行 Append-Only 追加。

---

## 三、`result.json` 最小合法样例

```json
{
  "case_id": "demo_case_01",
  "status": "success",
  "generation_mode": "deterministic_svg_synthesis",
  "figures": [
    {
      "id": "fig_1",
      "svg": "figures/fig_1.svg",
      "png": "figures/fig_1.png"
    }
  ],
  "style_config": "style_config.json",
  "asset_mapping": "asset_mapping.json",
  "limits": [],
  "uncertainty": []
}
```
- `generation_mode` 如实标明：`deterministic_svg_synthesis`（原生 SVG 合成）或 `hybrid_asset_gen_plus_svg`（含探测到的生图工具局部生成素材）。
- 当受限于环境缺渲染器或输入素材缺失时，`png` 可置 `null` 或省略，同时 `status` 改标 `"partial"` 并在 `limits`/`uncertainty` 写明客观原因。

---

## 四、`status` 判定表

| `status` 取值 | 触发条件（必须同时满足） | `limits` / `uncertainty` 要求 |
| :--- | :--- | :--- |
| `"success"` | `audit` 退出码 `0`、0 条 `[ERROR]`；契约全部必填字段非空；要求的 SVG（及要求的 PNG 预览）均存在且有效 | 空列表 `[]` 或仅写客观说明（如商业字体回退） |
| `"partial"` | 真实产出了合法 SVG 与可复用配置，但受**沙盒无 PNG 渲染器**或**案例输入素材磁盘缺失**阻塞而无法补全全部目标 | **必填非空**：明确写明缺失的渲染器/素材路径及受影响产物 |
| `"needs_review"` | 存在未通过的语义冲突、多处 `[WARN]` 风险，或 2 轮修补后仍存在局部可疑偏差需人工复核 | **必填非空**：逐项列出待核查图稿 ID 与风险点 |

---

## 五、AI 末尾语义复核清单

输出最终 `result.json` 前，AI 必须逐项默核以下 5 条科学保真底线：
1. **主体归属正确**：每张图的反应物、催化剂、产物与实验阶段标签未被张冠李戴。
2. **节点与素材守恒**：每张图节点总数与指定对象使用次数与 `case.json` 及原图严格一致（`data-node-id` / `data-asset-id` 未多画或漏画）。
3. **流向与拓扑不变**：原有 `LR`（自左向右）或 `TB`（自上而下）流程图方向及分支箭头流向未被篡改。
4. **科学数值与单位完整**：所有数字、百分比 `%`、温度 `℃`/`K`、希腊字母 `μ`/`µ`、化学式上下标（`TiO₂`、`H₂O`、`CO₂`）及误差范围完整保留。
5. **跨图风格一致性**：同系列所有图稿共享同一 `style_config` 字族、字号层级、色板、边框粗细、圆角与箭头 `<marker>` 样式。
