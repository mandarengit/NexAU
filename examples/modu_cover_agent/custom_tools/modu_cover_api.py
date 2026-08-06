"""Tools for the Modu Cover backend APIs."""

from __future__ import annotations

import os
from collections.abc import Callable
from datetime import datetime
from typing import Any

import httpx

from nexau.archs.main_sub.agent_state import AgentState

_INDICATOR_PAGE_PATH = "/v1/gpt-prompt-template-tag/page"
_INDICATOR_CREATE_PATH = "/v1/gpt-prompt-template-tag/add"
_INDICATOR_REGISTER_PATH = "/v1/gpt-prompt-template-tag/register"
_INDICATOR_REORDER_PATH = "/v1/gpt-prompt-template-tag/batch-edit-order"
_INDICATOR_DELETE_PATH = "/v1/gpt-prompt-template-tag/delete"
_PROMPT_TEMPLATE_PAGE_PATH = "/v1/gpt-prompt-template/page"
_PROMPT_TEMPLATE_CREATE_PATH = "/v1/gpt-prompt-template/save"
_PROMPT_TEMPLATE_REORDER_PATH = "/v1/gpt-prompt-template/batch-edit-order"
_PROMPT_TEMPLATE_DELETE_PATH = "/v1/gpt-prompt-template/delete"
_TASK_PAGE_PATH = "/v1/gpt-pic-task/page"
_TASK_DETAIL_PATH = "/v1/gpt-pic-task/detail"
_TASK_CREATE_PATH = "/v1/gpt-pic-task/save"
_TASK_DELETE_PATH = "/v1/gpt-pic-task/delete"
_TASK_SWITCH_PATH = "/v1/gpt-pic-task/switch"
_FULL_ANSWER_PAGE_PATH = "/v1/gpt-pic-history/page"
_FULL_ANSWER_DETAIL_PATH = "/v1/gpt-pic-history/detail"
_EXTRACTED_RESULT_PAGE_PATH = "/v1/gpt-pic-task-index-result/page"
_EXTRACTED_RESULT_DELETE_PATH = "/v1/gpt-pic-task-index-result/delete"
_EXTRACTED_RESULT_ALARM_FLAG_PATH = "/v1/gpt-pic-task-index-result/update-alarm-flag"
_DEFAULT_TIMEOUT_SECONDS = 15.0
_DEFAULT_API_BASE_URL = "http://172.20.107.155/api/mvp-gpt-service"
_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def _error(message: str, *, error_type: str = "backend_error") -> dict[str, Any]:
    return {
        "success": False,
        "message": message,
        "error_type": error_type,
        "pagination": None,
        "items": [],
    }


def _compact_text(value: Any, limit: int = 800) -> Any:
    if not isinstance(value, str) or len(value) <= limit:
        return value
    return f"{value[:limit]}…"


def _select_fields(
    item: dict[str, Any],
    fields: tuple[str, ...],
    *,
    text_limit: int = 800,
) -> dict[str, Any]:
    return {field: _compact_text(item.get(field), text_limit) for field in fields if field in item}


def _indicator_summary(item: dict[str, Any]) -> dict[str, Any]:
    return _select_fields(
        item,
        (
            "id",
            "tag",
            "indexName",
            "periodType",
            "type",
            "eventPeriod",
            "periodValidity",
            "priority",
            "modelCode",
            "searchCount",
            "deviceCount",
            "createUserId",
            "createUserName",
            "createTime",
            "modifyTime",
        ),
    )


def _prompt_template_summary(item: dict[str, Any]) -> dict[str, Any]:
    return _select_fields(
        item,
        (
            "id",
            "templateName",
            "tag",
            "periodType",
            "type",
            "positive",
            "priority",
            "content",
            "content1",
            "createUserId",
            "createTime",
            "modifyTime",
        ),
        text_limit=1000,
    )


def _task_summary(item: dict[str, Any]) -> dict[str, Any]:
    return _select_fields(
        item,
        (
            "id",
            "taskId",
            "taskName",
            "remark",
            "taskSwitch",
            "taskType",
            "deviceCount",
            "sendCount",
            "startTime",
            "endTime",
            "cycleInterval",
            "concurrentNum",
            "deviceSource",
            "deviceGroupId",
            "questionId",
            "quality",
            "snapshotStorageConfig",
            "preferDayPermanent",
            "modelCode",
            "modelTaskCode",
            "bigModelType",
            "createUserId",
            "createTime",
            "modifyTime",
        ),
    )


def _full_answer_summary(item: dict[str, Any]) -> dict[str, Any]:
    """Keep answer evidence but remove snapshots, URLs and oversized raw payloads."""
    stable_fields = {
        "id",
        "historyId",
        "taskId",
        "taskName",
        "deviceId",
        "deviceName",
        "askTime",
        "createTime",
        "modifyTime",
        "handleStatus",
        "modelCode",
    }
    evidence_terms = ("question", "prompt", "answer", "result", "response", "content")
    blocked_terms = ("image", "img", "snapshot", "base64", "url", "objectkey")

    summary: dict[str, Any] = {}
    for key, value in item.items():
        normalized_key = key.lower()
        if any(term in normalized_key for term in blocked_terms):
            continue
        if key not in stable_fields and not any(term in normalized_key for term in evidence_terms):
            continue
        if isinstance(value, (str, int, float, bool)) or value is None:
            summary[key] = _compact_text(value, 1500)
    return summary


def _full_answer_detail_summary(item: dict[str, Any]) -> dict[str, Any]:
    summary = _full_answer_summary(item)
    raw_answers = item.get("list")
    answers = []
    if isinstance(raw_answers, list):
        for answer in raw_answers:
            if not isinstance(answer, dict):
                continue
            answers.append(
                _select_fields(
                    answer,
                    ("question", "question1", "answer", "midAnswer"),
                    text_limit=2000,
                )
            )
    summary["answers"] = answers
    return summary


def _extracted_result_summary(item: dict[str, Any]) -> dict[str, Any]:
    return _select_fields(
        item,
        (
            "id",
            "taskId",
            "taskName",
            "indexId",
            "indexName",
            "periodType",
            "resultCount",
            "understandResultCount",
            "deviceCount",
            "alarmFlag",
            "bigModelType",
            "createUserId",
            "createTime",
            "modifyTime",
            "updateTime",
        ),
    )


def _page_params(page_num: int, page_size: int) -> tuple[int, int, dict[str, str | int]]:
    safe_page_num = max(1, page_num)
    safe_page_size = min(50, max(1, page_size))
    return (
        safe_page_num,
        safe_page_size,
        {
            "pageNum": safe_page_num,
            "pageSize": safe_page_size,
        },
    )


def _request_payload(
    *,
    path: str,
    params: dict[str, Any] | None,
    resource_name: str,
    agent_state: AgentState | None,
    method: str = "GET",
    json_body: dict[str, Any] | None = None,
    allow_direct_data: bool = False,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    if agent_state is None:
        return None, _error("缺少 Agent 运行上下文，无法读取登录凭证。", error_type="missing_context")

    token = agent_state.get_variable("modu_token")
    if not token:
        return None, _error("登录状态已失效或尚未登录，请重新点击登录按钮。", error_type="authentication_required")

    base_url = os.getenv("MODU_API_BASE_URL", _DEFAULT_API_BASE_URL)
    url = f"{base_url.rstrip('/')}{path}"
    try:
        response = httpx.request(
            method,
            url,
            params=params,
            json=json_body,
            headers={"token": token, "Accept": "application/json"},
            timeout=_DEFAULT_TIMEOUT_SECONDS,
        )
    except httpx.TimeoutException:
        return None, _error(f"魔都封面{resource_name}接口请求超时，请稍后重试。", error_type="timeout")
    except httpx.RequestError:
        return None, _error(f"无法连接魔都封面{resource_name}接口，请检查测试环境网络。", error_type="network_error")

    if response.status_code in (401, 403):
        return None, _error(
            f"登录凭证已失效或没有{resource_name}权限，请重新登录。",
            error_type="authentication_failed",
        )
    if response.status_code >= 400:
        return None, _error(
            f"魔都封面{resource_name}接口返回 HTTP {response.status_code}。",
            error_type="http_error",
        )

    try:
        payload = response.json()
    except ValueError:
        return None, _error(f"魔都封面{resource_name}接口返回了无法解析的数据。", error_type="invalid_response")

    if not isinstance(payload, dict):
        return None, _error(f"魔都封面{resource_name}接口返回格式不正确。", error_type="invalid_response")
    if allow_direct_data and "code" not in payload:
        return {"code": 0, "message": "成功", "data": payload}, None
    if payload.get("code") != 0:
        return None, _error(
            str(payload.get("message") or f"魔都封面{resource_name}查询失败。"),
            error_type="business_error",
        )
    return payload, None


def _operation_preview(operation: str, target: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Return a non-executing preview for a mutating operation."""
    return {
        "success": False,
        "executed": False,
        "confirmation_required": True,
        "error_type": "confirmation_required",
        "message": "这是写操作。请向用户展示以下操作摘要，并在用户明确确认后再执行。",
        "operation": operation,
        "target": target,
        "request": payload,
    }


def _request_mutation(
    *,
    path: str,
    resource_name: str,
    operation: str,
    target: str,
    params: dict[str, Any] | None,
    json_body: dict[str, Any] | None,
    confirmed: bool,
    agent_state: AgentState | None,
    method: str = "POST",
) -> dict[str, Any]:
    preview_payload = {
        "params": params or {},
        "body": json_body or {},
    }
    if not confirmed:
        return _operation_preview(operation, target, preview_payload)

    payload, error = _request_payload(
        path=path,
        params=params,
        resource_name=resource_name,
        agent_state=agent_state,
        method=method,
        json_body=json_body,
    )
    if error is not None:
        return error
    assert payload is not None
    return {
        "success": True,
        "executed": True,
        "message": str(payload.get("message") or "操作成功"),
        "operation": operation,
        "target": target,
        "data": payload.get("data"),
    }


def _without_none(**values: Any) -> dict[str, Any]:
    return {key: value for key, value in values.items() if value is not None}


def _validate_reorder_items(items: list[dict[str, Any]]) -> str | None:
    if not items:
        return "排序列表不能为空。"
    seen_ids: set[int] = set()
    for item in items:
        item_id = item.get("id")
        priority = item.get("priority")
        if not isinstance(item_id, int) or isinstance(item_id, bool):
            return "每个排序项都必须包含整数 id。"
        if not isinstance(priority, int) or isinstance(priority, bool):
            return "每个排序项都必须包含整数 priority。"
        if item_id in seen_ids:
            return f"排序列表中存在重复 id：{item_id}。"
        seen_ids.add(item_id)
    return None


def _request_page(
    *,
    path: str,
    params: dict[str, str | int],
    safe_page_num: int,
    safe_page_size: int,
    resource_name: str,
    item_summary: Callable[[dict[str, Any]], dict[str, Any]],
    agent_state: AgentState | None,
) -> dict[str, Any]:
    payload, error = _request_payload(
        path=path,
        params=params,
        resource_name=resource_name,
        agent_state=agent_state,
    )
    if error is not None:
        return error
    assert payload is not None

    data = payload.get("data")
    if not isinstance(data, dict):
        return _error(f"魔都封面{resource_name}接口缺少分页数据。", error_type="invalid_response")

    raw_items = data.get("list")
    items = [item_summary(item) for item in raw_items if isinstance(item, dict)] if isinstance(raw_items, list) else []
    return {
        "success": True,
        "message": str(payload.get("message") or "成功"),
        "pagination": {
            "page_num": data.get("pageNum", safe_page_num),
            "page_size": data.get("pageSize", safe_page_size),
            "size": data.get("size", len(items)),
            "total": data.get("total", len(items)),
            "pages": data.get("pages"),
            "has_next_page": data.get("hasNextPage", False),
            "has_previous_page": data.get("hasPreviousPage", False),
        },
        "items": items,
    }


def list_modu_indicators(
    page_num: int = 1,
    page_size: int = 10,
    index_name: str = "",
    period_type: int | None = None,
    create_user: str = "",
    sort_by_search_count: int | None = None,
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Query a page of Modu Cover indicators."""
    safe_page_num, safe_page_size, params = _page_params(page_num, page_size)
    if index_name.strip():
        params["indexName"] = index_name.strip()
    if period_type is not None:
        params["periodType"] = period_type
    if create_user.strip():
        params["createUser"] = create_user.strip()
    if sort_by_search_count is not None:
        params["sortBySearchCount"] = sort_by_search_count
    return _request_page(
        path=_INDICATOR_PAGE_PATH,
        params=params,
        safe_page_num=safe_page_num,
        safe_page_size=safe_page_size,
        resource_name="指标查询",
        item_summary=_indicator_summary,
        agent_state=agent_state,
    )


def create_modu_indicator(
    tag: str,
    period_type: int,
    indicator_use_type: int,
    event_period: int | None = None,
    period_validity: int | None = None,
    priority: int | None = None,
    confirmed: bool = False,
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Create a Modu Cover indicator after explicit user confirmation."""
    safe_tag = tag.strip()
    if not safe_tag:
        return _error("指标名称不能为空。", error_type="invalid_parameters")
    body = _without_none(
        tag=safe_tag,
        periodType=period_type,
        type=indicator_use_type,
        eventPeriod=event_period,
        periodValidity=period_validity,
        priority=priority,
    )
    return _request_mutation(
        path=_INDICATOR_CREATE_PATH,
        resource_name="指标新增",
        operation="新增指标",
        target=safe_tag,
        params=None,
        json_body=body,
        confirmed=confirmed,
        agent_state=agent_state,
    )


def register_modu_indicator_model(
    indicator_id: int,
    model_code: str = "",
    model_name: str = "",
    model_description: str = "",
    model_image_url: str = "",
    confirmed: bool = False,
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Bind an existing model or register a new model for an indicator."""
    safe_model_code = model_code.strip()
    safe_model_name = model_name.strip()
    if bool(safe_model_code) == bool(safe_model_name):
        return _error(
            "model_code 与 model_name 必须二选一：绑定已有模型时填写 model_code，注册新模型时填写 model_name。",
            error_type="invalid_parameters",
        )
    body: dict[str, Any] = {"id": indicator_id}
    if safe_model_code:
        body["modelCode"] = safe_model_code
    else:
        body["registerModelAlgoDTO"] = _without_none(
            modelName=safe_model_name,
            modelDesc=model_description.strip() or None,
            modelImg=model_image_url.strip() or None,
        )
    return _request_mutation(
        path=_INDICATOR_REGISTER_PATH,
        resource_name="指标模型注册",
        operation="注册或绑定指标模型",
        target=str(indicator_id),
        params=None,
        json_body=body,
        confirmed=confirmed,
        agent_state=agent_state,
    )


def reorder_modu_indicators(
    items: list[dict[str, Any]],
    confirmed: bool = False,
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Update indicator priorities in one confirmed operation."""
    validation_error = _validate_reorder_items(items)
    if validation_error:
        return _error(validation_error, error_type="invalid_parameters")
    normalized_items = [{"id": item["id"], "priority": item["priority"]} for item in items]
    return _request_mutation(
        path=_INDICATOR_REORDER_PATH,
        resource_name="指标排序",
        operation="调整指标顺序",
        target=f"{len(normalized_items)} 个指标",
        params=None,
        json_body={"list": normalized_items},
        confirmed=confirmed,
        agent_state=agent_state,
    )


def delete_modu_indicator(
    indicator_id: int,
    confirmed: bool = False,
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Delete one indicator after explicit user confirmation."""
    return _request_mutation(
        path=_INDICATOR_DELETE_PATH,
        resource_name="指标删除",
        operation="删除指标",
        target=str(indicator_id),
        params={"id": indicator_id},
        json_body=None,
        confirmed=confirmed,
        agent_state=agent_state,
    )


def list_modu_prompt_templates(
    page_num: int = 1,
    page_size: int = 10,
    indicator_id: str = "",
    template_name: str = "",
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Query a page of Modu Cover prompt templates."""
    safe_page_num, safe_page_size, params = _page_params(page_num, page_size)
    if indicator_id.strip():
        params["tag"] = indicator_id.strip()
    if template_name.strip():
        params["templateName"] = template_name.strip()
    return _request_page(
        path=_PROMPT_TEMPLATE_PAGE_PATH,
        params=params,
        safe_page_num=safe_page_num,
        safe_page_size=safe_page_size,
        resource_name="Prompt 模板查询",
        item_summary=_prompt_template_summary,
        agent_state=agent_state,
    )


def create_modu_prompt_template(
    template_name: str,
    indicator_id: str,
    template_type: int,
    content: str,
    content1: str = "",
    template_variable: str = "",
    icon: str = "",
    priority: int | None = None,
    confirmed: bool = False,
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Create a prompt template after explicit user confirmation."""
    safe_name = template_name.strip()
    safe_indicator_id = indicator_id.strip()
    safe_content = content.strip()
    if not safe_name or not safe_indicator_id or not safe_content:
        return _error("模板名称、关联指标 ID 和图生文模板内容不能为空。", error_type="invalid_parameters")
    if template_type == 1 and not content1.strip():
        return _error("图生文+文生文模板必须提供 content1。", error_type="invalid_parameters")
    body = _without_none(
        templateName=safe_name,
        tag=safe_indicator_id,
        type=template_type,
        content=safe_content,
        content1=content1.strip() or None,
        var=template_variable.strip() or None,
        icon=icon.strip() or None,
        priority=priority,
    )
    return _request_mutation(
        path=_PROMPT_TEMPLATE_CREATE_PATH,
        resource_name="Prompt 模板新增",
        operation="新增 Prompt 模板",
        target=safe_name,
        params=None,
        json_body=body,
        confirmed=confirmed,
        agent_state=agent_state,
    )


def reorder_modu_prompt_templates(
    items: list[dict[str, Any]],
    confirmed: bool = False,
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Update prompt-template priorities in one confirmed operation."""
    validation_error = _validate_reorder_items(items)
    if validation_error:
        return _error(validation_error, error_type="invalid_parameters")
    normalized_items = [{"id": item["id"], "priority": item["priority"]} for item in items]
    return _request_mutation(
        path=_PROMPT_TEMPLATE_REORDER_PATH,
        resource_name="Prompt 模板排序",
        operation="调整 Prompt 模板顺序",
        target=f"{len(normalized_items)} 个模板",
        params=None,
        json_body={"list": normalized_items},
        confirmed=confirmed,
        agent_state=agent_state,
    )


def delete_modu_prompt_template(
    template_id: str,
    confirmed: bool = False,
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Delete one prompt template after explicit user confirmation."""
    safe_template_id = template_id.strip()
    if not safe_template_id:
        return _error("template_id 不能为空。", error_type="invalid_parameters")
    return _request_mutation(
        path=_PROMPT_TEMPLATE_DELETE_PATH,
        resource_name="Prompt 模板删除",
        operation="删除 Prompt 模板",
        target=safe_template_id,
        params={"templateId": safe_template_id},
        json_body=None,
        confirmed=confirmed,
        agent_state=agent_state,
    )


def list_modu_tasks(
    page_num: int = 1,
    page_size: int = 10,
    task_name: str = "",
    task_switch: int | None = None,
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Query a page of Modu Cover image-understanding tasks."""
    safe_page_num, safe_page_size, params = _page_params(page_num, page_size)
    if task_name.strip():
        params["taskName"] = task_name.strip()
    if task_switch is not None:
        params["taskSwitch"] = task_switch
    return _request_page(
        path=_TASK_PAGE_PATH,
        params=params,
        safe_page_num=safe_page_num,
        safe_page_size=safe_page_size,
        resource_name="任务查询",
        item_summary=_task_summary,
        agent_state=agent_state,
    )


def get_modu_task_detail(
    task_id: str,
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Get the backend configuration for one image-understanding task."""
    safe_task_id = task_id.strip()
    if not safe_task_id:
        return _error("task_id 不能为空。", error_type="invalid_parameters")
    payload, error = _request_payload(
        path=_TASK_DETAIL_PATH,
        params={"taskId": safe_task_id},
        resource_name="任务详情查询",
        agent_state=agent_state,
        allow_direct_data=True,
    )
    if error is not None:
        return error
    assert payload is not None
    data = payload.get("data")
    if not isinstance(data, dict):
        return _error("魔都封面任务详情接口缺少结果数据。", error_type="invalid_response")
    return {
        "success": True,
        "message": str(payload.get("message") or "成功"),
        "item": _task_summary(data),
    }


def create_modu_task(
    task_name: str,
    task_type: int,
    question_id: str,
    device_source: int,
    device_group_id: str = "",
    remark: str = "",
    big_model_type: int | None = None,
    concurrent_num: int | None = None,
    cycle_interval: int | None = None,
    device_count: int | None = None,
    start_time: str = "",
    end_time: str = "",
    prefer_day_permanent: int | None = None,
    quality: str = "",
    snapshot_storage_config: int | None = None,
    confirmed: bool = False,
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Create an image-understanding task after explicit user confirmation."""
    safe_name = task_name.strip()
    safe_question_id = question_id.strip()
    if not safe_name or not safe_question_id:
        return _error("任务名称和提示词模板 ID 不能为空。", error_type="invalid_parameters")
    body = _without_none(
        taskName=safe_name,
        taskType=task_type,
        questionId=safe_question_id,
        deviceSource=device_source,
        deviceGroupId=device_group_id.strip() or None,
        remark=remark.strip() or None,
        bigModelType=big_model_type,
        concurrentNum=concurrent_num,
        cycleInterval=cycle_interval,
        deviceCount=device_count,
        startTime=start_time.strip() or None,
        endTime=end_time.strip() or None,
        preferDayPermanent=prefer_day_permanent,
        quality=quality.strip() or None,
        snapshotStorageConfig=snapshot_storage_config,
    )
    return _request_mutation(
        path=_TASK_CREATE_PATH,
        resource_name="任务创建",
        operation="创建图片理解任务",
        target=safe_name,
        params=None,
        json_body=body,
        confirmed=confirmed,
        agent_state=agent_state,
    )


def delete_modu_task(
    task_id: str,
    confirmed: bool = False,
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Delete one image-understanding task after explicit user confirmation."""
    safe_task_id = task_id.strip()
    if not safe_task_id:
        return _error("task_id 不能为空。", error_type="invalid_parameters")
    return _request_mutation(
        path=_TASK_DELETE_PATH,
        resource_name="任务删除",
        operation="删除图片理解任务",
        target=safe_task_id,
        params={"taskId": safe_task_id},
        json_body=None,
        confirmed=confirmed,
        agent_state=agent_state,
    )


def set_modu_task_switch(
    task_id: str,
    task_switch: int,
    confirmed: bool = False,
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Enable or disable an image-understanding task after confirmation."""
    safe_task_id = task_id.strip()
    if not safe_task_id:
        return _error("task_id 不能为空。", error_type="invalid_parameters")
    if task_switch not in (0, 1):
        return _error("task_switch 只能是 0（关闭）或 1（开启）。", error_type="invalid_parameters")
    operation = "开启图片理解任务" if task_switch == 1 else "关闭图片理解任务"
    return _request_mutation(
        path=_TASK_SWITCH_PATH,
        resource_name="任务开关",
        operation=operation,
        target=safe_task_id,
        params={"taskId": safe_task_id, "taskSwitch": task_switch},
        json_body=None,
        confirmed=confirmed,
        agent_state=agent_state,
    )


def list_modu_full_answers(
    start_time: str,
    end_time: str,
    page_num: int = 1,
    page_size: int = 10,
    task_name: str = "",
    device_id: str = "",
    device_name: str = "",
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Query full model answers for an explicit time range."""
    try:
        parsed_start = datetime.strptime(start_time, _TIME_FORMAT)
        parsed_end = datetime.strptime(end_time, _TIME_FORMAT)
    except ValueError:
        return _error(
            "开始时间和结束时间必须使用 yyyy-MM-dd HH:mm:ss 格式。",
            error_type="invalid_parameters",
        )
    if parsed_start > parsed_end:
        return _error("开始时间不能晚于结束时间。", error_type="invalid_parameters")

    safe_page_num, safe_page_size, params = _page_params(page_num, page_size)
    params["startTime"] = start_time
    params["endTime"] = end_time
    if task_name.strip():
        params["taskName"] = task_name.strip()
    if device_id.strip():
        params["deviceId"] = device_id.strip()
    if device_name.strip():
        params["deviceName"] = device_name.strip()
    return _request_page(
        path=_FULL_ANSWER_PAGE_PATH,
        params=params,
        safe_page_num=safe_page_num,
        safe_page_size=safe_page_size,
        resource_name="全量回答查询",
        item_summary=_full_answer_summary,
        agent_state=agent_state,
    )


def get_modu_full_answer_detail(
    history_id: str,
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Get the question and answer content for one full-answer record."""
    safe_history_id = history_id.strip()
    if not safe_history_id:
        return _error("history_id 不能为空。", error_type="invalid_parameters")

    payload, error = _request_payload(
        path=_FULL_ANSWER_DETAIL_PATH,
        params={"historyId": safe_history_id},
        resource_name="全量回答详情查询",
        agent_state=agent_state,
    )
    if error is not None:
        return error
    assert payload is not None
    data = payload.get("data")
    if not isinstance(data, dict):
        return _error("魔都封面全量回答详情接口缺少结果数据。", error_type="invalid_response")
    return {
        "success": True,
        "message": str(payload.get("message") or "成功"),
        "item": _full_answer_detail_summary(data),
    }


def list_modu_extracted_results(
    page_num: int = 1,
    page_size: int = 10,
    task_name: str = "",
    index_name: str = "",
    period_type: int | None = None,
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Query a page of Modu Cover extracted results."""
    safe_page_num, safe_page_size, params = _page_params(page_num, page_size)
    if task_name.strip():
        params["taskName"] = task_name.strip()
    if index_name.strip():
        params["indexName"] = index_name.strip()
    if period_type is not None:
        params["periodType"] = period_type
    return _request_page(
        path=_EXTRACTED_RESULT_PAGE_PATH,
        params=params,
        safe_page_num=safe_page_num,
        safe_page_size=safe_page_size,
        resource_name="成果提取查询",
        item_summary=_extracted_result_summary,
        agent_state=agent_state,
    )


def delete_modu_extracted_result(
    result_id: int,
    confirmed: bool = False,
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Delete one extracted-result record after explicit confirmation."""
    return _request_mutation(
        path=_EXTRACTED_RESULT_DELETE_PATH,
        resource_name="成果提取删除",
        operation="删除成果提取记录",
        target=str(result_id),
        params={"id": result_id},
        json_body=None,
        confirmed=confirmed,
        agent_state=agent_state,
        method="GET",
    )


def set_modu_extracted_result_alarm_flag(
    result_id: int,
    alarm_flag: int,
    confirmed: bool = False,
    *,
    agent_state: AgentState | None = None,
) -> dict[str, Any]:
    """Start or stop alarm delivery for one extracted-result record."""
    if alarm_flag not in (0, 1):
        return _error("alarm_flag 只能是 0（正常推送）或 1（停止推送）。", error_type="invalid_parameters")
    operation = "恢复成果告警推送" if alarm_flag == 0 else "停止成果告警推送"
    return _request_mutation(
        path=_EXTRACTED_RESULT_ALARM_FLAG_PATH,
        resource_name="成果告警推送设置",
        operation=operation,
        target=str(result_id),
        params={"id": result_id, "alarmFlag": alarm_flag},
        json_body=None,
        confirmed=confirmed,
        agent_state=agent_state,
        method="GET",
    )
