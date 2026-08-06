# 魔都封面智能体（测试版）

当前版本提供：

- 简单的流式对话页面；
- 服务端代理测试账号登录；
- JWT 通过 NexAU `runtime_vars` 安全传给 Tool；
- 五个业务模块的分页查询 Tool：指标、Prompt 模板、图片理解任务、全量回答和成果提取；任务和全量回答另有单条详情 Tool。
- 指标新增、模型注册/绑定、排序和删除；Prompt 新增、排序和删除；任务创建、删除和启停；成果删除和告警推送开关。
- 一个跨模块核心 Skill 和五个模块 Skill，按用户问题选择加载；
- 业务查询 Tool 使用 NexAU `ToolSearch` 按需注入，初始请求不携带全部业务 Tool Schema。

所有写 Tool 都采用两阶段确认：第一次只返回操作预览，不请求后端；用户在下一条消息中明确确认后，智能体才能以 `confirmed=true` 执行。当前 Swagger 未提供通用编辑指标、Prompt 或任务配置的接口，因此这些“编辑字段”能力没有用猜测方式实现。

## 按需加载流程

```text
用户问题 → 识别业务模块 → LoadSkill → ToolSearch → 模块 Tool → 最终回答
```

常驻能力为 `report_progress`、`read_file`、`LoadSkill` 和 `ToolSearch`。所有业务 Tool 均为 deferred Tool，只有被搜索命中后才会出现在下一轮模型的 Tool 列表中。

写操作流程：

```text
用户提出意图 → 查询真实对象 → 写 Tool 生成预览（confirmed=false）
→ 用户明确确认 → 写 Tool 执行（confirmed=true）→ 依据工具结果回答
```

## 配置

复制环境变量样例，并填写测试环境参数：

```bash
cp examples/modu_cover_agent/.env.example examples/modu_cover_agent/.env
```

必须配置：

- `LLM_MODEL`
- `LLM_BASE_URL`
- `LLM_API_KEY`
- `MODU_TEST_PASSWORD`

`.env` 已在该 Agent 的 `nexau.json` 中排除，不应提交到版本库。

## 启动

在 NexAU 项目根目录执行：

```bash
uv run python examples/modu_cover_agent/start_server.py
```

浏览器打开：

```text
http://127.0.0.1:8000/modu
```

点击“登录测试环境”后，JWT 仅保存在当前页面的 JavaScript 内存中；刷新页面后需要重新登录。

## Postman 查询

先从登录接口取得 JWT，然后调用：

```http
POST http://127.0.0.1:8000/modu/query
Content-Type: application/json
token: <JWT>
```

```json
{
  "messages": "查询当前开启的图片理解任务",
  "session_id": "modu-postman-001"
}
```

也可以测试：

```text
查询名称包含“积水”的指标
查询关联指标 ID 为 39 的 Prompt 模板
查询 2026-07-01 00:00:00 到 2026-07-30 23:59:59 的全量回答
查询指标名称包含“积水”的成果提取结果
```

全量回答查询必须包含开始时间和结束时间，防止误查全部历史数据。
