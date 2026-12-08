"""Contexto do cliente: tudo que uma pergunta precisa saber sobre quem pergunta.

O resto do código (análises, ferramentas, grafos) recebe o contexto pronto e nunca
escolhe o cliente: em produção ele vem da sessão autenticada (``TenantResolver``); no
desenvolvimento, do .env (``context_from_settings``).
"""

import asyncio
import uuid
from dataclasses import dataclass, field

from langchain_core.language_models import BaseChatModel
from pydantic import SecretStr

from maximo_agents.analysis.config import ClientConfig, load_client_config
from maximo_agents.config.settings import Settings
from maximo_agents.llm.gateway import LLMConfig, create_chat_model
from maximo_agents.mcp.session import AuditHook, open_maximo_session_for


@dataclass(frozen=True)
class TenantContext:
    tenant_id: str
    user_id: uuid.UUID | None
    config: ClientConfig
    maximo_url: str = field(repr=False)
    maximo_key: SecretStr = field(repr=False)
    llm: LLMConfig = field(repr=False)
    limiter: asyncio.Semaphore | None = field(default=None, repr=False)
    audit: AuditHook | None = field(default=None, repr=False)
    # Mensagem quando falta URL ou chave do Maximo.
    setup_hint: str = field(default="Maximo MCP URL or API key is not registered.", repr=False)

    def open_maximo(self):
        """Sessão do MCP do Maximo do cliente, com a chave do gerente."""
        return open_maximo_session_for(
            self.maximo_url,
            self.maximo_key,
            limiter=self.limiter,
            audit=self.audit,
            missing_hint=self.setup_hint,
        )

    def chat_model(self) -> BaseChatModel:
        return create_chat_model(self.llm)


class TenantLimits:
    """Um semáforo por cliente: limita chamadas simultâneas ao Maximo dele."""

    def __init__(self) -> None:
        self._semaphores: dict[str, tuple[int, asyncio.Semaphore]] = {}

    def for_tenant(self, tenant_id: str, max_concurrency: int) -> asyncio.Semaphore:
        current = self._semaphores.get(tenant_id)
        if current is None or current[0] != max_concurrency:
            current = (max_concurrency, asyncio.Semaphore(max_concurrency))
            self._semaphores[tenant_id] = current
        return current[1]


def context_from_settings(settings: Settings, client: str | None = None) -> TenantContext:
    """Desenvolvimento: um cliente, tudo do .env (sem banco, cofre nem auditoria)."""
    config = load_client_config(client or settings.tenant_id)
    return TenantContext(
        tenant_id=settings.tenant_id,
        user_id=None,
        config=config,
        maximo_url=settings.maximo_mcp_url,
        maximo_key=settings.maximo_api_key,
        llm=LLMConfig.from_settings(settings),
        setup_hint="Set MAXIMO_MCP_URL and MAXIMO_API_KEY in .env.",
    )
