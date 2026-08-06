---
name: modu-cover-answer
description: 魔都封面全量回答模块的实时查询、详情读取和原始结果分析能力。用户询问全量回答、原始回答、设备理解记录、处理状态、回答正文、中间答案，或要求按任务、设备和时间分析结果时使用。
---

# 魔都封面全量回答

## 工作流程

1. 解释或分析全量回答时，使用 `read_file` 读取 `references/answer-model.md`。
2. 查询前必须取得明确的开始时间和结束时间，格式为 `yyyy-MM-dd HH:mm:ss`；缺失时先询问，不得查询全部历史。
3. 调用 `ToolSearch`，固定使用查询词 `+modu +full +answer`。查询列表时调用 `list_modu_full_answers`。
4. 用户要求正文或单条分析时，先从分页结果取得真实 `historyId`，再调用同一次搜索返回的 `get_modu_full_answer_detail`；不得猜测 ID。

## 查询输出

- 列表展示任务、设备、理解时间、处理状态和回答摘要。
- 详情分析以 `question`、`question1`、`answer` 和 `midAnswer` 为证据。
- 不展示快照地址、内部接口地址、鉴权信息或原始 JSON。
- 工具失败后不要用相同参数重复调用。

## 能力边界

- 当前支持列表查询和单条详情，不支持导出、删除或修改全量回答。
