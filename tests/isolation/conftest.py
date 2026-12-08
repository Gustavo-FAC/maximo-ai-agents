"""Postgres real para os testes de isolamento entre clientes (RLS).

Precisa de um banco de teste criado com ``src/maximo_agents/db/bootstrap.sql`` e de:
    TEST_DATABASE_ADMIN_URL  (maximo_agents_owner)
    TEST_DATABASE_URL        (maximo_agents_app)
Sem as duas variáveis os testes são pulados. ATENÇÃO: cada teste apaga e recria as
tabelas; nunca apontar para o banco de produção.
"""

import os

import pytest
from pydantic import SecretStr

from maximo_agents.db import Database, admin_connection
from maximo_agents.db import repository as repo
from maximo_agents.db.migrate import migrate

ADMIN_URL = os.environ.get("TEST_DATABASE_ADMIN_URL", "")
APP_URL = os.environ.get("TEST_DATABASE_URL", "")

requires_db = pytest.mark.skipif(
    not (ADMIN_URL and APP_URL),
    reason="TEST_DATABASE_ADMIN_URL and TEST_DATABASE_URL not set",
)


def tenant(tenant_id: str, **overrides) -> repo.TenantRecord:
    values = {
        "id": tenant_id,
        "name": f"Cliente {tenant_id}",
        "mcp_url": f"https://{tenant_id}.example.com/mcp",
        "analysis_profile": "itambe",
        "llm_provider": "anthropic",
        "llm_model": "claude-sonnet-5-5",
    }
    values.update(overrides)
    return repo.TenantRecord(**values)


@pytest.fixture
def admin_conn():
    with admin_connection(SecretStr(ADMIN_URL)) as conn:
        conn.execute("DROP TABLE IF EXISTS audit_events, users, tenants, schema_migrations CASCADE")
        conn.execute("DROP FUNCTION IF EXISTS app_tenant()")
        migrate(conn)
        yield conn


@pytest.fixture
def seeded(admin_conn):
    """Dois clientes (alfa, beta), um gerente em cada."""
    repo.insert_tenant(admin_conn, tenant("alfa"))
    repo.insert_tenant(admin_conn, tenant("beta"))
    return {
        "alfa": repo.insert_user(admin_conn, "alfa", "Gerente@Alfa.com", "Gerente Alfa"),
        "beta": repo.insert_user(admin_conn, "beta", "gerente@beta.com", "Gerente Beta"),
    }


@pytest.fixture
def db():
    # Uma conexão só: prova que o cliente da transação anterior não vaza no pool.
    with Database(SecretStr(APP_URL), min_size=1, max_size=1) as database:
        yield database
