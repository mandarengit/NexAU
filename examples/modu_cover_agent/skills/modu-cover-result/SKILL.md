---
name: modu-cover-result
description: 魔都封面成果提取和告警数据模块的实时查询、解释与分析能力。用户询问成果提取、告警数据、告警结果、正向命中、成果数量、推送状态，或比较全量回答与成果数量时使用。
---

# 魔都封面成果提取

## 工作流程

1. 解释、分析或比较结果时，使用 `read_file` 读取 `references/result-model.md`。
2. 查询实时数据前调用 `ToolSearch`，固定使用查询词 `+modu +extracted +result`，再调用返回的 `list_modu_extracted_results`。
3. 将“告警数据”“告警结果”“正向命中结果”统一映射为成果提取。
4. 用户要求与原始回答核对时，再加载 `modu-cover-answer`，并遵守全量回答的时间范围要求。
5. 删除使用 `ToolSearch("+modu +extracted +delete")`；停止或恢复告警推送使用 `+modu +extracted +alarm +flag`。
6. 写操作前先查询真实成果 ID。首次调用必须 `confirmed=false` 并展示操作预览；仅在用户后续明确确认时才可原样设为 `true` 执行。

## 查询输出

- 先概括总数和筛选条件，再展示任务、指标、类型、成果数量、更新时间和推送状态。
- 不输出原始 JSON、内部接口地址或鉴权信息。
- 工具失败后不要用相同参数重复调用。

## 能力边界

- 当前支持分页查询、删除，以及设置告警推送状态（`0` 正常推送，`1` 停止推送）。
- 当前不支持修改成果内容或导出。
