---
name: modu-cover-prompt
description: 魔都封面 Prompt 模板模块的查询、二分类 Prompt 设计、校验和配置操作能力。用户询问 Prompt、提示词、模板、关联指标、图生文内容，或要求生成、优化、检查、新增、排序、删除 Prompt 模板时使用。
---

# 魔都封面 Prompt 模板

## 工作流程

1. 设计、优化或检查 Prompt 时，使用 `read_file` 读取 `references/prompt-design.md`。
2. 查询实时模板前调用 `ToolSearch`，固定使用查询词 `+modu +prompt list`，再调用返回的 `list_modu_prompt_templates`。
3. 查询参数 `indicator_id` 必须是指标 ID。用户只有指标名称时，加载 `modu-cover-indicator`，调用 `ToolSearch("+modu +indicator list")` 查询真实 ID；不得把名称冒充 ID。
4. 新增使用 `ToolSearch("+modu +prompt +create")`，排序使用 `+modu +prompt +reorder`，删除使用 `+modu +prompt +delete`。
5. 写操作前查询并核对真实指标或模板 ID。首次调用写 Tool 时保持 `confirmed=false` 并展示预览；用户后续明确确认后才可原样设为 `true` 执行。

## 强制约束

- 统一输出二分类：命中时 `指标名称：1`，未命中时 `指标名称：0`。
- 正负结果必须使用完全相同的指标名称。
- 不生成概率、置信度、多级分类、解释文字或 Markdown 输出。
- 模板查询结果展示模板名称、关联指标、类型和内容摘要，不输出原始 JSON。
- 工具失败后不要用相同参数重复调用。

## 能力边界

- 当前支持查询、新增、批量排序和删除。
- 当前接口文档没有通用“编辑 Prompt 模板字段”接口，也没有导出接口；不得用新增接口冒充编辑。
