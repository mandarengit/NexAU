"""User-visible progress summaries for the Modu Cover agent."""

from __future__ import annotations

from typing import Any

_ALLOWED_STAGES = {"understanding", "plan", "progress", "synthesis"}
_BLOCKED_TERMS = (
    "jwt",
    "token",
    "api key",
    "api_key",
    "password",
    "密码",
    "密钥",
    "请求头",
    "系统提示词",
)


def report_progress(stage: str, message: str) -> dict[str, Any]:
    """Return a short, safe progress summary for display in the chat UI."""
    safe_stage = stage.strip().lower()
    safe_message = " ".join(message.split())

    if safe_stage not in _ALLOWED_STAGES:
        return {
            "success": False,
            "error_type": "invalid_stage",
            "message": "不支持的进度阶段。",
        }
    if not safe_message:
        return {
            "success": False,
            "error_type": "invalid_message",
            "message": "进度摘要不能为空。",
        }
    if len(safe_message) > 120:
        return {
            "success": False,
            "error_type": "message_too_long",
            "message": "进度摘要不能超过 120 个字符。",
        }

    normalized_message = safe_message.lower()
    if "http://" in normalized_message or "https://" in normalized_message:
        return {
            "success": False,
            "error_type": "sensitive_content",
            "message": "进度摘要不能包含接口或网页地址。",
        }
    if any(term in normalized_message for term in _BLOCKED_TERMS):
        return {
            "success": False,
            "error_type": "sensitive_content",
            "message": "进度摘要包含不应展示的内部信息。",
        }

    return {
        "success": True,
        "stage": safe_stage,
        "message": safe_message,
    }
