"""Monta o contexto do cliente a partir do cadastro (Postgres, RLS) e do cofre (OCI Vault).

``TenantResolver.context(tenant_id, user_id)`` é a porta de entrada do portal: os dois
ids vêm da sessão autenticada, nunca de parâmetro do cliente. A leitura roda sob RLS do
próprio cliente, então um gerente de outro cliente simplesmente não existe ali.
"""

import asyncio
import logging
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from pydantic import SecretStr

from maximo_agents.analysis.config import CLIENTS_DIR, load_client_config
from maximo_agents.config.settings import Settings
from maximo_agents.db import Database, check_tenant_id
from maximo_agents.db import repository as repo
from maximo_agents.db.database import DatabaseError
from maximo_agents.llm.gateway import LLMConfig
from maximo_agents.mcp.session import ToolCallRecord
from maximo_agents.tenancy.context import TenantContext, TenantLimits, context_from_settings
from maximo_agents.vault import SecretStore, create_secret_store

logger = logging.getLogger(__name__)


class TenantAccessError(PermissionError):
    """Cliente ou gerente inexistente, inativo ou de outro cliente (mensagem genérica)."""

    def __init__(self) -> None:
        super().__init__("Access denied.")


class TenantSetupError(RuntimeError):
    """Cadastro incompleto (ex.: gerente sem chave do Maximo). Mensagem sem segredo."""


class TenantResolver:
    def __init__(
        self,
        db: Database,
        secrets: SecretStore,
        settings: Settings,
        limits: TenantLimits | None = None,
        clients_dir=CLIENTS_DIR,
    ) -> None:
        self._db = db
        self._secrets = secrets
        self._settings = settings
        self._limits = limits or TenantLimits()
        self._clients_dir = clients_dir

    async def context(self, tenant_id: str, user_id: uuid.UUID | str) -> TenantContext:
        try:
            check_tenant_id(tenant_id)
            user_uuid = user_id if isinstance(user_id, uuid.UUID) else uuid.UUID(str(user_id))
        except (DatabaseError, ValueError):
            raise TenantAccessError() from None
        tenant, user = await asyncio.to_thread(self._load, tenant_id, user_uuid)
        return await self._build(tenant, user)

    async def context_by_email(self, tenant_id: str, email: str) -> TenantContext:
        """Só para CLI do operador (o portal usa o id do gerente da sessão)."""
        try:
            check_tenant_id(tenant_id)
        except DatabaseError:
            raise TenantAccessError() from None
        tenant, user = await asyncio.to_thread(self._load_by_email, tenant_id, email)
        return await self._build(tenant, user)

    def _load(self, tenant_id: str, user_id: uuid.UUID):
        with self._db.tenant(tenant_id) as conn:
            return repo.get_tenant(conn, tenant_id), repo.get_user(conn, user_id)

    def _load_by_email(self, tenant_id: str, email: str):
        with self._db.tenant(tenant_id) as conn:
            return repo.get_tenant(conn, tenant_id), repo.get_user_by_email(conn, email)

    async def _build(
        self, tenant: repo.TenantRecord | None, user: repo.UserRecord | None
    ) -> TenantContext:
        # A RLS já esconde gerente de outro cliente; a conferência explícita é a 2ª camada.
        if (
            tenant is None
            or user is None
            or not tenant.active
            or not user.active
            or user.tenant_id != tenant.id
        ):
            raise TenantAccessError()
        if not user.maximo_key_ref:
            raise TenantSetupError("This user has no Maximo API key registered yet.")
        maximo_key = await self._secrets.get(user.maximo_key_ref)
        if tenant.llm_key_ref:
            llm_key = await self._secrets.get(tenant.llm_key_ref)
            key_source = "the tenant LLM key in the Vault"
        else:
            llm_key: SecretStr = self._settings.anthropic_api_key
            key_source = "ANTHROPIC_API_KEY (platform key) in .env"
        s = self._settings
        llm = LLMConfig(
            provider=tenant.llm_provider,
            model=tenant.llm_model,
            api_key=llm_key,
            base_url=tenant.llm_base_url,
            temperature=s.llm_temperature,
            max_tokens=s.llm_max_tokens,
            timeout_seconds=s.llm_timeout_seconds,
            key_source=key_source,
        )
        return TenantContext(
            tenant_id=tenant.id,
            user_id=user.id,
            config=load_client_config(tenant.analysis_profile, self._clients_dir),
            maximo_url=tenant.mcp_url,
            maximo_key=maximo_key,
            llm=llm,
            limiter=self._limits.for_tenant(tenant.id, tenant.max_concurrency),
            audit=self._audit_hook(tenant.id, user.id),
        )

    def _audit_hook(self, tenant_id: str, user_id: uuid.UUID):
        async def record(event: ToolCallRecord) -> None:
            try:
                await asyncio.to_thread(self._write_audit, tenant_id, user_id, event)
            except Exception:
                # Falha de auditoria não derruba a pergunta, mas fica no log (sem dados).
                logger.exception("Audit write failed for tenant %s", tenant_id)

        return record

    def _write_audit(self, tenant_id: str, user_id: uuid.UUID, event: ToolCallRecord) -> None:
        with self._db.tenant(tenant_id) as conn:
            repo.insert_audit(conn, tenant_id, user_id, event)


@asynccontextmanager
async def open_tenant_context(
    settings: Settings,
    tenant: str | None = None,
    user_email: str | None = None,
    client: str | None = None,
) -> AsyncIterator[TenantContext]:
    """CLIs: com ``tenant`` e ``user_email``, cadastro + Vault; sem, o .env (dev).

    ``client`` só troca as regras de análise no modo .env.
    """
    if tenant is None and user_email is None:
        yield context_from_settings(settings, client)
        return
    if not tenant or not user_email:
        raise TenantSetupError("Give both --tenant and --user (e-mail), or neither (.env mode).")
    if client:
        raise TenantSetupError("--client only applies to .env mode; the tenant has its rules.")
    with Database(settings.database_url, max_size=2) as db:
        resolver = TenantResolver(db, create_secret_store(settings), settings)
        yield await resolver.context_by_email(tenant, user_email)
