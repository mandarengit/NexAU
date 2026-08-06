"""Start the Modu Cover agent with a small JWT-aware chat application."""

from __future__ import annotations

import base64
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any

import httpx
import uvicorn
from dotenv import load_dotenv
from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from nexau.archs.main_sub.config import AgentConfig
from nexau.archs.main_sub.context_value import ContextValue
from nexau.archs.session.orm import InMemoryDatabaseEngine
from nexau.archs.transports.http import HTTPConfig, SSETransportServer
from nexau.archs.transports.http.models import AgentResponse, StopResponse
from nexau.core.messages import Message

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

DEFAULT_MODU_API_BASE_URL = "http://172.20.107.155/api/mvp-gpt-service"
DEFAULT_LOGIN_URL = "http://172.20.107.155/api/mvp-basis-service/v1/login"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ModuChatRequest(BaseModel):
    """Browser-facing chat request; identity is derived from the JWT."""

    messages: str | list[Message]
    session_id: str | None = None


class ModuStopRequest(BaseModel):
    """Stop the current browser conversation."""

    session_id: str
    agent_id: str | None = None
    force: bool = False
    timeout: float = 30.0


def _jwt_claims_without_verification(token: str) -> dict[str, Any]:
    """Decode claims only for test-session namespacing.

    The downstream gateway remains responsible for signature, expiry, and
    permission validation. Never use these unverified claims for authorization.
    """
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return {}
        encoded = parts[1] + "=" * (-len(parts[1]) % 4)
        payload = base64.urlsafe_b64decode(encoded.encode("ascii"))
        decoded = json.loads(payload.decode("utf-8"))
        return decoded if isinstance(decoded, dict) else {}
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
        return {}


def _user_id_from_token(token: str) -> str:
    claims = _jwt_claims_without_verification(token)
    user_id = claims.get("userId")
    if not isinstance(user_id, str) or not user_id.strip():
        raise HTTPException(status_code=401, detail="登录 token 格式无效，请重新登录。")
    return user_id.strip()


def _runtime_variables(token: str, user_id: str) -> ContextValue:
    return ContextValue(
        runtime_vars={
            "modu_token": token,
            "modu_user_id": user_id,
        },
    )


def create_server() -> SSETransportServer:
    """Build the NexAU server and install Modu-specific routes."""
    load_dotenv(SCRIPT_DIR / ".env")
    os.environ.setdefault("MODU_API_BASE_URL", DEFAULT_MODU_API_BASE_URL)

    agent_config = AgentConfig.from_yaml(SCRIPT_DIR / "agent.yaml")
    server = SSETransportServer(
        engine=InMemoryDatabaseEngine(),
        config=HTTPConfig(host="127.0.0.1", port=8000),
        default_agent_config=agent_config,
    )

    router = APIRouter(prefix="/modu", tags=["modu-cover"])

    @router.get("")
    async def chat_page() -> FileResponse:
        return FileResponse(SCRIPT_DIR / "web" / "index.html")

    @router.post("/auth/login")
    async def test_login() -> dict[str, Any]:
        username = os.getenv("MODU_TEST_USERNAME", "administrator")
        password = os.getenv("MODU_TEST_PASSWORD")
        if not password:
            raise HTTPException(
                status_code=503,
                detail="服务端尚未配置 MODU_TEST_PASSWORD，请在 .env 中配置测试登录参数。",
            )

        login_url = os.getenv("MODU_LOGIN_URL", DEFAULT_LOGIN_URL)
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                response = await client.post(
                    login_url,
                    json={"userName": username, "password": password},
                    headers={"Accept": "application/json"},
                )
        except httpx.TimeoutException as exc:
            raise HTTPException(status_code=504, detail="登录接口请求超时。") from exc
        except httpx.RequestError as exc:
            raise HTTPException(status_code=502, detail="无法连接测试环境登录接口。") from exc

        if response.status_code >= 400:
            raise HTTPException(status_code=502, detail=f"登录接口返回 HTTP {response.status_code}。")

        try:
            payload = response.json()
        except ValueError as exc:
            raise HTTPException(status_code=502, detail="登录接口返回了无法解析的数据。") from exc

        if not isinstance(payload, dict) or payload.get("code") != 0:
            message = payload.get("message") if isinstance(payload, dict) else None
            raise HTTPException(status_code=401, detail=str(message or "测试账号登录失败。"))

        data = payload.get("data")
        if not isinstance(data, dict) or not isinstance(data.get("jwt"), str):
            raise HTTPException(status_code=502, detail="登录响应中缺少 JWT。")

        user = data.get("user") if isinstance(data.get("user"), dict) else {}
        return {
            "success": True,
            "jwt": data["jwt"],
            "user": {
                "user_id": user.get("userId"),
                "user_name": user.get("userName"),
                "user_alias": user.get("userAlias"),
                "org_id": user.get("orgId"),
            },
        }

    @router.post("/query")
    async def modu_query(
        request: ModuChatRequest,
        token: str = Header(..., alias="token"),
    ) -> AgentResponse:
        user_id = _user_id_from_token(token)
        try:
            response = await server.handle_request(
                message=request.messages,
                user_id=user_id,
                session_id=request.session_id,
                variables=_runtime_variables(token, user_id),
            )
            return AgentResponse(status="success", response=response)
        except Exception as exc:
            logger.exception("Modu query failed for session %s", request.session_id)
            raise HTTPException(status_code=500, detail=str(exc)) from exc

    @router.post("/stream")
    async def modu_stream(
        request: ModuChatRequest,
        token: str = Header(..., alias="token"),
    ) -> StreamingResponse:
        user_id = _user_id_from_token(token)
        return StreamingResponse(
            server._stream_agent_response(
                message=request.messages,
                user_id=user_id,
                agent_config=agent_config,
                session_id=request.session_id,
                variables=_runtime_variables(token, user_id),
            ),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @router.post("/stop")
    async def modu_stop(
        request: ModuStopRequest,
        token: str = Header(..., alias="token"),
    ) -> StopResponse:
        user_id = _user_id_from_token(token)
        try:
            result = await server.handle_stop_request(
                user_id=user_id,
                session_id=request.session_id,
                agent_id=request.agent_id,
                force=request.force,
                timeout=request.timeout,
            )
            return StopResponse(
                status="success",
                stop_reason=result.stop_reason.name,
                message_count=len(result.messages),
            )
        except ValueError as exc:
            return StopResponse(status="error", error=str(exc))

    server.app.include_router(router)
    return server


def main() -> None:
    server = create_server()
    print("魔都封面智能体已启动：http://127.0.0.1:8000/modu")
    uvicorn.run(server.app, host=server.host, port=server.port, log_level="info")


if __name__ == "__main__":
    main()
