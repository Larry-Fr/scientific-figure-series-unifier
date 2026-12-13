# scientific-figure-series-unifier

玻尔比赛北化分站《科研绘图·系列图的素材与风格统一》（`challenge-c6011c12`）参赛 Skill 作品。

## 文件结构

- `SKILL.md`：Skill 主入口规范（YAML frontmatter + 轻量化执行流）
- `FORMAT.md`：异构契约适配、声明式双配置骨架、`status` 判定与语义复核清单
- `SUBMISSION.md`：作品说明（好任务 / 好作品 / 好效果及本地实测对照）
- `references/svg_style_rules.md`：外部 SVG 前缀隔离、`<marker>` 复用、排版防重叠与位图内联细则
- `scripts/fig_kit.py`：100% Python 标准库微工具 CLI（`inspect` / `audit`）
- `scripts/media_probe.py`：100% Python 标准库 PNG/SVG/CSS 与渲染探针支持模块
