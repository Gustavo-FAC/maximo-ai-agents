"""Sessão com o MCP Server do Maximo que só chama ferramentas de leitura da allowlist.

Entrega call_tool(nome, argumentos) -> dict (JSON da resposta do script). A chave
vai só no header; nunca aparece em mensagens de erro.

Multi-cliente: ``open_maximo_session_for`` recebe URL e chave do cliente e do gerente,
um limite de chamadas simultâneas do cliente e um registro de auditoria opcional.
"""

import asyncio
import json
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager, nullcontext
from dataclasses import dataclass

from mcp import ClientSession
from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client
from pydantic import SecretStr

from maximo_agents.config.settings import Settings, get_settings
from maximo_agents.mcp.allowlist import is_allowed


class MaximoSessionError(RuntimeError):
    """Falha de configuração ou de chamada ao MCP Server (mensagem sem segredo)."""


@dataclass(frozen=True)
class ToolCallRecord:
    """O que a auditoria guarda de uma chamada: sem valores dos argumentos nem resposta."""

    tool: str
    argument_names: tuple[str, ...]
    ok: bool
    error: str | None
    duration_ms: int


AuditHook = Callable[[ToolCallRecord], Awaitable[None]]


@asynccontextmanager
async def open_maximo_session(settings: Settings | None = None) -> AsyncIterator:
    """Sessão do .env (desenvolvimento, um cliente)."""
    settings = settings or get_settings()
    async with open_maximo_session_for(
        settings.maximo_mcp_url,
        settings.maximo_api_key,
        missing_hint="Set MAXIMO_MCP_URL and MAXIMO_API_KEY in .env.",
    ) as call_tool:
        yield call_tool


@asynccontextmanager
async def open_maximo_session_for(
    url: str,
    api_key: SecretStr,
    *,
    limiter: asyncio.Semaphore | None = None,
    audit: AuditHook | None = None,
    missing_hint: str = "Maximo MCP URL or API key is not configured.",
) -> AsyncIterator:
    key = api_key.get_secret_value()
    if not url or not key:
        raise MaximoSessionError(missing_hint)

    async with create_mcp_http_client(headers={"apikey": key}) as http_client:
        async with streamable_http_client(url, http_client=http_client) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield guarded_call_tool(session.call_tool, limiter=limiter, audit=audit)


RawCall = Callable[[str, dict], Awaitable]


def guarded_call_tool(
    raw_call: RawCall,
    *,
    limiter: asyncio.Semaphore | None = None,
    audit: AuditHook | None = None,
):
    """call_tool com allowlist, limite de concorrência e auditoria sobre a chamada crua."""

    async def call_tool(name: str, arguments: dict[str, str]) -> dict:
        if not is_allowed(name):
            raise MaximoSessionError(f"Tool '{name}' is not in the allowlist.")
        start = time.perf_counter()
        error = None
        try:
            async with limiter or nullcontext():
                return _parse(name, await raw_call(name, arguments))
        except MaximoSessionError:
            error = "tool_failed"
            raise
        except Exception:
            error = "connection"
            raise
        finally:
            if audit is not None:
                await audit(
                    ToolCallRecord(
                        tool=name,
                        argument_names=tuple(sorted(arguments or {})),
                        ok=error is None,
                        error=error,
                        duration_ms=int((time.perf_counter() - start) * 1000),
                    )
                )

    return call_tool


def _parse(name: str, result) -> dict:
    text = "".join(getattr(part, "text", "") for part in result.content)
    if result.is_error:
        raise MaximoSessionError(f"{name} failed: {text[:500]}")
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise MaximoSessionError(f"{name} returned non-JSON content.") from e
