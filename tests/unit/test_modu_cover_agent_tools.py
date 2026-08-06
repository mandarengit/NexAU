from __future__ import annotations

from typing import Any

from examples.modu_cover_agent.custom_tools import modu_cover_api


class _FakeAgentState:
    def __init__(self, token: str = "test-token") -> None:
        self.token = token

    def get_variable(self, name: str) -> str | None:
        return self.token if name == "modu_token" else None


class _FakeResponse:
    def __init__(self, payload: dict[str, Any], status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code

    def json(self) -> dict[str, Any]:
        return self._payload


def test_unconfirmed_write_returns_preview_without_http(monkeypatch: Any) -> None:
    def fail_request(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("unconfirmed operation must not make an HTTP request")

    monkeypatch.setattr(modu_cover_api.httpx, "request", fail_request)

    result = modu_cover_api.create_modu_indicator(
        tag="积水",
        period_type=1,
        indicator_use_type=0,
        agent_state=_FakeAgentState(),
    )

    assert result["success"] is False
    assert result["executed"] is False
    assert result["confirmation_required"] is True
    assert result["request"]["body"]["tag"] == "积水"


def test_confirmed_indicator_create_sends_token_and_json(monkeypatch: Any) -> None:
    captured: dict[str, Any] = {}

    def fake_request(method: str, url: str, **kwargs: Any) -> _FakeResponse:
        captured.update(method=method, url=url, **kwargs)
        return _FakeResponse({"code": 0, "message": "成功", "data": {"id": 41}})

    monkeypatch.setattr(modu_cover_api.httpx, "request", fake_request)

    result = modu_cover_api.create_modu_indicator(
        tag="积水",
        period_type=1,
        indicator_use_type=0,
        priority=3,
        confirmed=True,
        agent_state=_FakeAgentState(),
    )

    assert result["success"] is True
    assert result["executed"] is True
    assert captured["method"] == "POST"
    assert captured["url"].endswith("/v1/gpt-prompt-template-tag/add")
    assert captured["headers"]["token"] == "test-token"
    assert captured["json"] == {"tag": "积水", "periodType": 1, "type": 0, "priority": 3}


def test_task_detail_uses_documented_query_parameter(monkeypatch: Any) -> None:
    captured: dict[str, Any] = {}

    def fake_request(method: str, url: str, **kwargs: Any) -> _FakeResponse:
        captured.update(method=method, url=url, **kwargs)
        return _FakeResponse({"taskId": "task-1", "taskName": "测试任务", "questionId": "prompt-1"})

    monkeypatch.setattr(modu_cover_api.httpx, "request", fake_request)

    result = modu_cover_api.get_modu_task_detail("task-1", agent_state=_FakeAgentState())

    assert result["success"] is True
    assert result["item"]["questionId"] == "prompt-1"
    assert captured["method"] == "GET"
    assert captured["params"] == {"taskId": "task-1"}


def test_extracted_result_delete_uses_backend_get_semantics(monkeypatch: Any) -> None:
    captured: dict[str, Any] = {}

    def fake_request(method: str, url: str, **kwargs: Any) -> _FakeResponse:
        captured.update(method=method, url=url, **kwargs)
        return _FakeResponse({"code": 0, "message": "成功", "data": None})

    monkeypatch.setattr(modu_cover_api.httpx, "request", fake_request)

    result = modu_cover_api.delete_modu_extracted_result(
        9,
        confirmed=True,
        agent_state=_FakeAgentState(),
    )

    assert result["success"] is True
    assert captured["method"] == "GET"
    assert captured["params"] == {"id": 9}


def test_reorder_rejects_duplicate_ids_without_http(monkeypatch: Any) -> None:
    def fail_request(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("invalid operation must not make an HTTP request")

    monkeypatch.setattr(modu_cover_api.httpx, "request", fail_request)

    result = modu_cover_api.reorder_modu_indicators(
        [{"id": 1, "priority": 1}, {"id": 1, "priority": 2}],
        confirmed=True,
        agent_state=_FakeAgentState(),
    )

    assert result["success"] is False
    assert result["error_type"] == "invalid_parameters"


def test_invalid_task_switch_is_not_sent(monkeypatch: Any) -> None:
    def fail_request(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("invalid operation must not make an HTTP request")

    monkeypatch.setattr(modu_cover_api.httpx, "request", fail_request)

    result = modu_cover_api.set_modu_task_switch(
        "task-1",
        2,
        confirmed=True,
        agent_state=_FakeAgentState(),
    )

    assert result["success"] is False
    assert result["error_type"] == "invalid_parameters"
