# SVG 素材复用与风格统一工程规范（svg_style_rules.md）

## 一、外部 SVG 素材封装与命名空间隔离
将外部 `.svg` 图标或科研部件合并进目标图稿的 `<defs><symbol>` 时，必须严格执行防碰撞处理：
1. **CSS 类名加唯一前缀**：
   - 若素材 `<style>` 中存在通用导出类名（如 `.cls-1`、`.st0`），必须重命名为 `.{prefix}_cls-1`、`.{prefix}_st0`（或直接展开为元素行内 `style`）。
   - 严禁多个外部素材共享裸 `.cls-1` 导致系列图拼接后样式互相覆盖。
2. **内部 `id` 与引用同步重命名**：
   - 素材内部所有 `id`（如 `clip0`、`grad1`、`mask1`）必须改为 `{prefix}_clip0`、`{prefix}_grad1`、`{prefix}_mask1`。
   - 同步更新其内部的 `url(#{prefix}_clip0)` 与 `href="#{prefix}_..."`，防止 `audit` 报重复 `id` 或悬空引用错误。
3. **`<symbol>` 封装与 `viewBox` 补全**：
   - 使用安全标识 `<symbol id="asset-{safe_id}" viewBox="0 0 W H">` 封装图形内容（`safe_id` 保留中文与字母数字）。
   - 若原素材缺少 `viewBox` 但存在 `width`/`height`（含 `px`/`pt`/`mm` 换算），必须显式补全四元组 `viewBox="0 0 W H"`，确保 `<use>` 缩放不变形。
   - 示例：`"催化剂 A.svg"` 映射为 `safe_id="催化剂_A"`，`symbol id="asset-催化剂_A"`。
4. **语义轻量属性标注**：
   - 实例化复用素材时使用 `<use href="#asset-{safe_id}" data-asset-id="{asset_id}" .../>`。
   - 若外层已套 `<g data-asset-id="{asset_id}">`，内层 `<use>` 勿重复写相同 `data-asset-id`，避免双重计数。
   - 每个独立科研步骤/节点外层 `<g>` 附加 `data-node-id="{node_id}"`，便于 `audit` 精准核验数量守恒。
   - 若某局部区域需保持原貌不变，可附加 `data-preserved="true"` 标记。

## 二、统一 `<defs>` 与 `<marker>` 箭头库
严禁在各张图稿中手画大小不一的三角形 `<polygon>` 箭头，全系列统一在 `<defs>` 中声明以下 4 类标准 `<marker>`：
```xml
<defs>
  <marker id="arrow-solid" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
    <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#334155"/>
  </marker>
  <marker id="arrow-dashed" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
    <path d="M 0 2 L 8.5 5 L 0 8" fill="none" stroke="#334155" stroke-width="1.5"/>
  </marker>
  <marker id="inhibit-tbar" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6" orient="auto">
    <line x1="5" y1="1" x2="5" y2="9" stroke="#334155" stroke-width="2"/>
  </marker>
  <marker id="arrow-bidir" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
    <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#2563EB"/>
  </marker>
</defs>
```

## 三、位图素材嵌入与 256 KB 分流规则
1. **生成态一律写相对路径**：LLM 编写 SVG 时，对 `.png`/`.jpg`/`.webp` 位图素材一律写相对路径（如 `<image href="assets/catalyst.png" x="..." y="..." width="..." height="..."/>`），**严禁在上下文中手吐 Base64 编码**（防止撑爆单轮 token 上限）。
2. **审计态自动分流内联**：运行 `fig_kit.py audit --inline-assets` 时，脚本自动扫描 `<image>` 标签：
   - 原始体积 **`≤ 256 KB`**：由 Python 原地编码为 `data:image/<mime>;base64,...` 写回 SVG，保证单文件自包含便携；
   - 原始体积 **`> 256 KB`**：保持相对路径不变，并在 `--render` 阶段锁定子进程 `cwd` 为目标 `.svg` 所在目录以正常解析路径。
3. **`asset_mapping.json` 保留原始 `source`**：台账始终记录原始素材相对路径，不被 Base64 字符串污染。

## 四、系列图跨图统一排版与防重叠 5 条工程准则
1. **统一画布栅格与留白**：同系列图稿使用一致 `viewBox` 比例与外边距（四周 `≥ 36px`）；宿主层 `<text>`/`<tspan>` 统一引用 `style_config.json` 的 `fonts.family`（优先 `inspect` 探测到的 CJK 字体，追加 `Noto Sans CJK SC, Arial, Liberation Sans, DejaVu Sans, sans-serif`）。
2. **宿主层色板锁**：面板边框、背景、文字与箭头必须严格取自 `style_config.palette` 与 `mandatory_colors`（渐变 `<stop>`、未引用 `<defs>` 及 `<image>` 除外）。
3. **节点内边距与折行估算**：文本框两侧预留 `≥ 12px` 内边距；按中文 `1.0×字号`、英文 `0.6×字号` 估算框宽，超宽长标签必须用 `<tspan dy="1.25em">` 折行，禁止文本冲出面板框或相互压盖。
4. **连接线贴边锚点**：箭头起止点必须落在节点外框边界（保留 `4~6px` 间隙），严禁斜穿中间节点或压过 `<text>` 文字区域。
5. **统一子图角标、图例与对象比例锁**：同系列图的 `(a)/(b)/(c)` 角标字号与偏移固定、图例锚位一致；同一科学实体在不同图中的渲染宽高比例保持一致。
   - 无 `viewBox` 素材补全换算参考：`1pt ≈ 1.333px`、`1mm ≈ 3.78px`、`1cm ≈ 37.8px`、`1in = 96px`。

## 五、双轨生图工具编排细则（仅当 `inspect` 证实可用时启用）
当且仅当 `env.image_gen_tools` 或 `env.image_env_keys` 非空且案例确有非几何写实插画（如特定实验仪器/微观晶格纹理）缺口时，执行 **`Asset-first + Style-lock + Vector Overlay`** 三步法：
1. **Asset-first（先产原子素材）**：调用生图工具仅生成纯白/透明背景的**局部单一对象**（严禁提示词包含文字、化学式、箭头或完整多栏版式，规避生图模型中文乱码），保存至 `assets/` 并登记进 `asset_mapping.json` 跨图复用。
2. **Style-lock（风格参数锁）**：将 `style_config.palette` 主色与 `prompt_style_lock` 写入生图提示词；若案例明确要求整图风格迁移/图生图，亦须固化同一 `prompt_style_lock` 以便后续图稿保持一致画风。
3. **Vector Overlay（外层矢量合成）**：将生成的局部素材以 `<image href="assets/..." data-asset-id="..."/>` 嵌入原生 SVG 容器，由外层 SVG 统一承载面板框、`<marker>` 箭头与所有科学文字标注，确保 100% 文字清晰与数值可核验。
