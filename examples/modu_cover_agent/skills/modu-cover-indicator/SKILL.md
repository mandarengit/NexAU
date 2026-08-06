---
name: modu-cover-indicator
description: 魔都封面指标模块的查询、解释、设计和配置操作能力。用户询问指标列表、指标名称、指标类型、检索次数、关联设备、有效期、结果超时、模型编码，或要求设计、检查、新增、注册模型、排序、删除指标时使用。
---

# 魔都封面指标

## 工作流程

1. 设计、解释或检查指标时，使用 `read_file` 读取 `references/indicator-design.md`。
2. 查询实时指标前调用 `ToolSearch`，固定使用查询词 `+modu +indicator list`，再调用返回的 `list_modu_indicators`。
3. 用户只给出指标名称时，将其作为 `index_name`，不得猜测指标 ID。
4. 区分 `periodType` 与其他名为 `type` 的字段；含义不确定时明确要求接口核验。
5. 新增时使用 `ToolSearch("+modu +indicator +create")`；模型注册/绑定使用 `+modu +indicator +register`；排序使用 `+modu +indicator +reorder`；删除使用 `+modu +indicator +delete`。
6. 注册、排序或删除前，先查询真实指标 ID。写 Tool 首次调用必须 `confirmed=false`，将返回的预览展示给用户；仅在用户后续明确确认时才以原参数和 `confirmed=true` 执行。

## 查询规则

- `period_type=0` 表示智能打标，`1` 表示智能发现，`2` 表示机器找点；用户未指定时传空。
- 检索次数排序：`1` 为降序，`2` 为升序。
- 查询结果按名称、类型、检索次数、关联设备次数和更新时间汇总，不输出原始 JSON。
- 工具失败后不要用相同参数重复调用，说明失败原因或提示重新登录。

## 能力边界

- 当前支持查询、新增、模型注册/绑定、批量排序和删除。
- 当前接口文档没有通用“编辑指标字段”接口，也没有导出接口；不得用新增接口冒充编辑。
