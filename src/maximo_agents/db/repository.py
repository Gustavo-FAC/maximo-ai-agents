"""Consultas ao cadastro. Funções puras sobre uma conexão já aberta.

Leitura e auditoria rodam na conexão da aplicação (``Database.tenant``, sob RLS).
Escrita do cadastro (``insert_*``/``update_*``) só na conexão do dono (CLI de admin).
"""

import uuid
from dataclasses import dataclass

import psycopg
from psycopg.rows import dict_row

from maximo_agents.mcp.session import ToolCallRecord

_TENANT_COLUMNS = (
    "id, name, mcp_url, analysis_profile, llm_provider, llm_model, llm_base_url, "
    "llm_key_ref, max_concurrency, active"
)
_USER_COLUMNS = "id, tenant_id, email, display_name, maximo_user, maximo_key_ref, active"

TENANT_UPDATABLE = (
    "name",
    "mcp_url",
    "analysis_profile",
    "llm_provider",
    "llm_model",
    "llm_base_url",
    "llm_key_ref",
    "max_concurrency",
    "active",
)
USER_UPDATABLE = ("display_name", "maximo_user", "maximo_key_ref", "active")


@dataclass(frozen=True)
class TenantRecord:
    id: str
    name: str
    mcp_url: str
    analysis_profile: str
    llm_provider: str
    llm_model: str
    llm_base_url: str = ""
    llm_key_ref: str | None = None
    max_concurrency: int = 4
    active: bool = True


@dataclass(frozen=True)
class UserRecord:
    id: uuid.UUID
    tenant_id: str
    email: str
    display_name: str
    maximo_user: str | None = None
    maximo_key_ref: str | None = None
    active: bool = True


def normalize_email(email: str) -> str:
    return email.strip().lower()


def get_tenant(conn: psycopg.Connection, tenant_id: str) -> TenantRecord | None:
    with conn.cursor(row_factory=dict_row) as cur:
        row = cur.execute(
            f"SELECT {_TENANT_COLUMNS} FROM tenants WHERE id = %s",  # noqa: S608 (colunas fixas)
            (tenant_id,),
        ).fetchone()
    return TenantRecord(**row) if row else None


def list_tenants(conn: psycopg.Connection) -> list[TenantRecord]:
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(
            f"SELECT {_TENANT_COLUMNS} FROM tenants ORDER BY id"  # noqa: S608 (colunas fixas)
        ).fetchall()
    return [TenantRecord(**r) for r in rows]


def get_user(conn: psycopg.Connection, user_id: uuid.UUID) -> UserRecord | None:
    with conn.cursor(row_factory=dict_row) as cur:
        row = cur.execute(
            f"SELECT {_USER_COLUMNS} FROM users WHERE id = %s",  # noqa: S608 (colunas fixas)
            (user_id,),
        ).fetchone()
    return UserRecord(**row) if row else None


def get_user_by_email(conn: psycopg.Connection, email: str) -> UserRecord | None:
    with conn.cursor(row_factory=dict_row) as cur:
        row = cur.execute(
            f"SELECT {_USER_COLUMNS} FROM users WHERE email = %s",  # noqa: S608 (colunas fixas)
            (normalize_email(email),),
        ).fetchone()
    return UserRecord(**row) if row else None


def list_users(conn: psycopg.Connection, tenant_id: str) -> list[UserRecord]:
    with conn.cursor(row_factory=dict_row) as cur:
        rows = cur.execute(
            f"SELECT {_USER_COLUMNS} FROM users WHERE tenant_id = %s ORDER BY email",  # noqa: S608
            (tenant_id,),
        ).fetchall()
    return [UserRecord(**r) for r in rows]


def insert_audit(
    conn: psycopg.Connection, tenant_id: str, user_id: uuid.UUID | None, record: ToolCallRecord
) -> None:
    conn.execute(
        "INSERT INTO audit_events"
        " (tenant_id, user_id, kind, tool, argument_names, ok, error, duration_ms)"
        " VALUES (%s, %s, 'tool_call', %s, %s, %s, %s, %s)",
        (
            tenant_id,
            user_id,
            record.tool,
            list(record.argument_names),
            record.ok,
            record.error,
            record.duration_ms,
        ),
    )


def insert_tenant(conn: psycopg.Connection, tenant: TenantRecord) -> None:
    conn.execute(
        f"INSERT INTO tenants ({_TENANT_COLUMNS})"  # noqa: S608 (colunas fixas)
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (
            tenant.id,
            tenant.name,
            tenant.mcp_url,
            tenant.analysis_profile,
            tenant.llm_provider,
            tenant.llm_model,
            tenant.llm_base_url,
            tenant.llm_key_ref,
            tenant.max_concurrency,
            tenant.active,
        ),
    )


def insert_user(
    conn: psycopg.Connection,
    tenant_id: str,
    email: str,
    display_name: str,
    maximo_user: str | None = None,
) -> UserRecord:
    with conn.cursor(row_factory=dict_row) as cur:
        row = cur.execute(
            "INSERT INTO users (tenant_id, email, display_name, maximo_user)"  # noqa: S608
            f" VALUES (%s, %s, %s, %s) RETURNING {_USER_COLUMNS}",  # colunas fixas
            (tenant_id, normalize_email(email), display_name.strip(), maximo_user),
        ).fetchone()
    return UserRecord(**row)


def update_tenant(conn: psycopg.Connection, tenant_id: str, **fields) -> None:
    _update(conn, "tenants", tenant_id, TENANT_UPDATABLE, fields)


def update_user(conn: psycopg.Connection, user_id: uuid.UUID, **fields) -> None:
    _update(conn, "users", user_id, USER_UPDATABLE, fields)


def _update(conn, table: str, key_value, allowed: tuple[str, ...], fields: dict) -> None:
    unknown = set(fields) - set(allowed)
    if unknown or not fields:
        raise ValueError(f"Cannot update {table} fields: {sorted(unknown) or 'none given'}.")
    names = sorted(fields)
    assignments = ", ".join(f"{name} = %s" for name in names)
    result = conn.execute(
        f"UPDATE {table} SET {assignments}, updated_at = now() WHERE id = %s",  # noqa: S608 (nomes da lista fixa)
        (*[fields[n] for n in names], key_value),
    )
    if result.rowcount != 1:
        raise LookupError(f"No row in {table} with id {key_value!r}.")
