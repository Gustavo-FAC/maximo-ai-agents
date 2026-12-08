"""Isolamento entre clientes no Postgres: RLS, permissões do papel da aplicação,
resolução do contexto e auditoria. Rodam só com banco de teste (ver conftest)."""

import asyncio
import uuid

import psycopg
import pytest
from pydantic import SecretStr

from maximo_agents.config.settings import Settings
from maximo_agents.db import DatabaseError, admin_connection
from maximo_agents.db import repository as repo
from maximo_agents.db.migrate import migrate
from maximo_agents.mcp.session import ToolCallRecord
from maximo_agents.tenancy import admin
from maximo_agents.tenancy.resolve import TenantAccessError, TenantResolver, TenantSetupError
from maximo_agents.vault import MemorySecretStore

from .conftest import ADMIN_URL, APP_URL, requires_db, tenant

pytestmark = requires_db

MAXIMO_KEY = "chave-maximo-alfa"  # noqa: S105 (valor falso de teste)
FAKE_REF = "ocid1.vaultsecret.test.fake"  # gitleaks:allow (referência falsa)


def count(conn, table: str) -> int:
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]  # noqa: S608


def record(tool="script_queryworkorders", ok=True) -> ToolCallRecord:
    return ToolCallRecord(tool, ("date_from", "siteid"), ok, None if ok else "tool_failed", 12)


# --- RLS -------------------------------------------------------------------------------


def test_cliente_ve_so_o_proprio_cadastro(seeded, db):
    with db.tenant("alfa") as conn:
        assert [t.id for t in repo.list_tenants(conn)] == ["alfa"]
        assert repo.get_tenant(conn, "beta") is None
        assert repo.list_users(conn, "beta") == []
        assert repo.get_user(conn, seeded["beta"].id) is None
        assert repo.get_user_by_email(conn, "gerente@beta.com") is None
        assert repo.get_user(conn, seeded["alfa"].id).email == "gerente@alfa.com"


def test_sem_cliente_nao_ve_nada(seeded):
    with psycopg.connect(APP_URL) as conn:
        assert count(conn, "tenants") == 0
        assert count(conn, "users") == 0


def test_cliente_nao_vaza_para_a_proxima_transacao(seeded, db):
    with db.tenant("alfa") as conn:
        assert count(conn, "users") == 1
    # Mesma conexão do pool (max_size=1), transação nova sem set_config.
    with db._pool.connection() as conn:
        assert conn.execute("SELECT app_tenant()").fetchone()[0] is None
        assert count(conn, "users") == 0


def test_aplicacao_nao_altera_cadastro(seeded, db):
    with pytest.raises(psycopg.errors.InsufficientPrivilege), db.tenant("alfa") as conn:
        repo.insert_tenant(conn, tenant("gama"))
    with pytest.raises(psycopg.errors.InsufficientPrivilege), db.tenant("alfa") as conn:
        repo.update_user(conn, seeded["alfa"].id, maximo_key_ref=FAKE_REF)
    with pytest.raises(psycopg.errors.InsufficientPrivilege), db.tenant("alfa") as conn:
        conn.execute("DELETE FROM audit_events")


def test_auditoria_so_no_proprio_cliente(seeded, db):
    with db.tenant("alfa") as conn:
        repo.insert_audit(conn, "alfa", seeded["alfa"].id, record())
    # Gravar em nome de outro cliente: a política (WITH CHECK) recusa.
    with pytest.raises(psycopg.errors.InsufficientPrivilege), db.tenant("alfa") as conn:
        repo.insert_audit(conn, "beta", seeded["beta"].id, record())
    # Gerente de outro cliente com o tenant certo: a chave estrangeira recusa.
    with pytest.raises(psycopg.errors.ForeignKeyViolation), db.tenant("alfa") as conn:
        repo.insert_audit(conn, "alfa", seeded["beta"].id, record())
    with db.tenant("beta") as conn:
        assert count(conn, "audit_events") == 0
    with db.tenant("alfa") as conn:
        row = conn.execute("SELECT tool, argument_names, ok FROM audit_events").fetchone()
    assert row == ("script_queryworkorders", ["date_from", "siteid"], True)


def test_tenant_id_invalido_nem_chega_ao_banco(db):
    for bad in ["", "Alfa", "alfa'; drop table users; --", "a"]:
        with pytest.raises(DatabaseError), db.tenant(bad):
            pass


def test_migracao_idempotente(admin_conn):
    assert migrate(admin_conn) == []


# --- Resolução do contexto ---------------------------------------------------------------


@pytest.fixture
def resolver(seeded, db, admin_conn):
    store = MemorySecretStore()
    ref = asyncio.run(store.create("k", SecretStr(MAXIMO_KEY), "teste"))
    repo.update_user(admin_conn, seeded["alfa"].id, maximo_key_ref=ref)
    settings = Settings(_env_file=None, anthropic_api_key="chave-plataforma")
    return TenantResolver(db, store, settings), store


def test_contexto_do_gerente_certo(seeded, resolver):
    res, _ = resolver
    ctx = asyncio.run(res.context("alfa", seeded["alfa"].id))
    assert ctx.tenant_id == "alfa"
    assert ctx.user_id == seeded["alfa"].id
    assert ctx.maximo_url == "https://alfa.example.com/mcp"
    assert ctx.maximo_key.get_secret_value() == MAXIMO_KEY
    assert ctx.llm.api_key.get_secret_value() == "chave-plataforma"
    assert ctx.config.client_id == "itambe"
    assert MAXIMO_KEY not in repr(ctx)


@pytest.mark.parametrize(
    "tenant_id, user",
    [("alfa", "beta"), ("beta", "alfa"), ("gama", "alfa")],
)
def test_gerente_de_outro_cliente_e_negado(seeded, resolver, tenant_id, user):
    res, _ = resolver
    with pytest.raises(TenantAccessError, match="Access denied"):
        asyncio.run(res.context(tenant_id, seeded[user].id))


def test_ids_invalidos_sao_negados(resolver):
    res, _ = resolver
    for tenant_id, user_id in [("alfa", "nao-e-uuid"), ("ALFA", uuid.uuid4()), ("alfa", "")]:
        with pytest.raises(TenantAccessError):
            asyncio.run(res.context(tenant_id, user_id))


def test_inativos_sao_negados(seeded, resolver, admin_conn):
    res, _ = resolver
    repo.update_user(admin_conn, seeded["alfa"].id, active=False)
    with pytest.raises(TenantAccessError):
        asyncio.run(res.context("alfa", seeded["alfa"].id))
    repo.update_user(admin_conn, seeded["alfa"].id, active=True)
    repo.update_tenant(admin_conn, "alfa", active=False)
    with pytest.raises(TenantAccessError):
        asyncio.run(res.context("alfa", seeded["alfa"].id))


def test_gerente_sem_chave(seeded, resolver):
    res, _ = resolver
    with pytest.raises(TenantSetupError, match="no Maximo API key"):
        asyncio.run(res.context("beta", seeded["beta"].id))


def test_chave_de_llm_do_cliente(seeded, resolver, admin_conn):
    res, store = resolver
    ref = asyncio.run(store.create("llm", SecretStr("chave-llm-alfa"), "teste"))
    repo.update_tenant(admin_conn, "alfa", llm_key_ref=ref)
    ctx = asyncio.run(res.context("alfa", seeded["alfa"].id))
    assert ctx.llm.api_key.get_secret_value() == "chave-llm-alfa"


def test_auditoria_pelo_contexto(seeded, resolver, db):
    res, _ = resolver
    ctx = asyncio.run(res.context("alfa", seeded["alfa"].id))
    asyncio.run(ctx.audit(record(ok=False)))
    with db.tenant("alfa") as conn:
        row = conn.execute("SELECT user_id, ok, error FROM audit_events").fetchone()
    assert row == (seeded["alfa"].id, False, "tool_failed")


# --- CLI de admin ------------------------------------------------------------------------


def run_admin(monkeypatch, *argv) -> int:
    monkeypatch.setattr(
        admin, "get_settings", lambda: Settings(_env_file=None, database_admin_url=ADMIN_URL)
    )
    return admin.main(list(argv))


def test_admin_cadastra_cliente_e_gerente(admin_conn, monkeypatch, capsys):
    add = [
        "tenant-add",
        "gama",
        "--name",
        "Gama",
        "--mcp-url",
        "https://gama.example.com/mcp",
        "--analysis-profile",
        "itambe",
        "--llm-provider",
        "Anthropic",
        "--llm-model",
        "claude-sonnet-5-5",
    ]
    assert run_admin(monkeypatch, *add) == 0
    assert run_admin(monkeypatch, *add) == 2
    assert "already exists" in capsys.readouterr().err
    assert run_admin(monkeypatch, "user-add", "gama", "G@Gama.com", "--name", "G") == 0
    assert run_admin(monkeypatch, "user-add", "gama", "g@gama.com", "--name", "Outro") == 2
    assert run_admin(monkeypatch, "tenant-update", "gama", "--max-concurrency", "2") == 0
    with admin_connection(SecretStr(ADMIN_URL)) as conn:
        gama = repo.get_tenant(conn, "gama")
        assert (gama.llm_provider, gama.max_concurrency) == ("anthropic", 2)
        assert repo.get_user_by_email(conn, "g@gama.com").tenant_id == "gama"


LLM = ["--llm-provider", "anthropic", "--llm-model", "m"]
NEW = ["tenant-add", "gama", "--name", "x"]


@pytest.mark.parametrize(
    "argv, message",
    [
        (["tenant-add", "Gama!", "--name", "x", "--mcp-url", "https://x", *LLM], "Invalid tenant"),
        ([*NEW, "--mcp-url", "http://x", *LLM], "https://"),
        ([*NEW, "--mcp-url", "https://x", "--llm-provider", "x", "--llm-model", "m"], "PROVIDER"),
        ([*NEW, "--mcp-url", "https://x", "--analysis-profile", "nao_existe", *LLM], "profile"),
        (["user-add", "zeta", "a@b.com", "--name", "x"], "No tenant"),
        (["user-disable", "alfa", "gerente@beta.com"], "No user"),
    ],
)
def test_admin_recusa_entrada_invalida(seeded, monkeypatch, capsys, argv, message):
    assert run_admin(monkeypatch, *argv) == 2
    assert message in capsys.readouterr().err
