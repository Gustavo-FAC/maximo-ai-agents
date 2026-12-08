import asyncio
from types import SimpleNamespace

import pytest
from pydantic import SecretStr

from maximo_agents.config.settings import Settings
from maximo_agents.llm.gateway import LLMConfig, LLMConfigError, create_chat_model
from maximo_agents.mcp.session import MaximoSessionError, ToolCallRecord, guarded_call_tool
from maximo_agents.tenancy.context import TenantLimits, context_from_settings
from maximo_agents.tenancy.resolve import TenantSetupError, open_tenant_context

TOOL = "script_queryworkorders"
KEY = "chave-maximo-xyz-987"  # noqa: S105 (valor falso de teste)


def settings(**values) -> Settings:
    return Settings(_env_file=None, **values)


def ok_result(text='{"total": 1}'):
    return SimpleNamespace(content=[SimpleNamespace(text=text)], is_error=False)


# --- Sessão do Maximo: allowlist, limite, auditoria -------------------------------------


def test_ferramenta_fora_da_allowlist_nem_chama():
    calls = []

    async def raw(name, arguments):
        calls.append(name)
        return ok_result()

    call = guarded_call_tool(raw)
    with pytest.raises(MaximoSessionError, match="allowlist"):
        asyncio.run(call("CHANGESTATUS", {}))
    assert calls == []


def test_limite_de_chamadas_simultaneas_do_cliente():
    running = {"now": 0, "max": 0}

    async def raw(name, arguments):
        running["now"] += 1
        running["max"] = max(running["max"], running["now"])
        await asyncio.sleep(0.01)
        running["now"] -= 1
        return ok_result()

    async def many():
        call = guarded_call_tool(raw, limiter=asyncio.Semaphore(2))
        return await asyncio.gather(*(call(TOOL, {}) for _ in range(6)))

    assert asyncio.run(many()) == [{"total": 1}] * 6
    assert running["max"] == 2


def test_auditoria_sem_valores_dos_argumentos():
    events: list[ToolCallRecord] = []

    async def audit(event):
        events.append(event)

    async def raw(name, arguments):
        return ok_result()

    async def failing(name, arguments):
        return SimpleNamespace(content=[SimpleNamespace(text="BMXAA erro")], is_error=True)

    args = {"siteid": "SEGREDO-DO-CLIENTE", "date_from": "2026-01-01"}
    asyncio.run(guarded_call_tool(raw, audit=audit)(TOOL, args))
    with pytest.raises(MaximoSessionError):
        asyncio.run(guarded_call_tool(failing, audit=audit)(TOOL, args))
    assert [(e.tool, e.argument_names, e.ok, e.error) for e in events] == [
        (TOOL, ("date_from", "siteid"), True, None),
        (TOOL, ("date_from", "siteid"), False, "tool_failed"),
    ]
    assert "SEGREDO" not in repr(events)


def test_falha_de_conexao_e_auditada():
    events = []

    async def audit(event):
        events.append(event)

    async def raw(name, arguments):
        raise ConnectionError("rede")

    with pytest.raises(ConnectionError):
        asyncio.run(guarded_call_tool(raw, audit=audit)(TOOL, {}))
    assert events[0].error == "connection"


def test_limites_por_cliente():
    limits = TenantLimits()
    a = limits.for_tenant("alfa", 2)
    assert limits.for_tenant("alfa", 2) is a
    assert limits.for_tenant("beta", 2) is not a
    assert limits.for_tenant("alfa", 3) is not a  # mudou no cadastro: semáforo novo


# --- Contexto no modo .env ---------------------------------------------------------------


def test_contexto_do_env():
    ctx = context_from_settings(
        settings(tenant_id="itambe", maximo_mcp_url="https://x/mcp", maximo_api_key=KEY)
    )
    assert ctx.tenant_id == "itambe"
    assert ctx.user_id is None
    assert ctx.config.client_id == "itambe"
    assert ctx.limiter is None and ctx.audit is None
    assert ctx.maximo_key.get_secret_value() == KEY
    assert KEY not in repr(ctx)


def test_contexto_do_env_sem_maximo_avisa_o_env():
    ctx = context_from_settings(settings())

    async def open_():
        async with ctx.open_maximo():
            pass

    with pytest.raises(MaximoSessionError, match=r"\.env"):
        asyncio.run(open_())


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"tenant": "itambe"}, "--user"),
        ({"user_email": "a@b.com"}, "--tenant"),
        ({"tenant": "itambe", "user_email": "a@b.com", "client": "itambe"}, "--client"),
    ],
)
def test_cli_exige_tenant_e_usuario_juntos(kwargs, message):
    async def open_():
        async with open_tenant_context(settings(), **kwargs):
            pass

    with pytest.raises(TenantSetupError, match=message):
        asyncio.run(open_())


def test_cli_sem_tenant_usa_env():
    async def open_():
        async with open_tenant_context(settings(tenant_id="itambe")) as ctx:
            return ctx.tenant_id

    assert asyncio.run(open_()) == "itambe"


# --- LLM por cliente ---------------------------------------------------------------------


def test_llm_do_cliente():
    model = create_chat_model(
        LLMConfig(provider="anthropic", model="claude-sonnet-5-5", api_key=SecretStr("k1"))
    )
    assert model.model == "claude-sonnet-5-5"
    assert model.anthropic_api_key.get_secret_value() == "k1"


def test_llm_do_cliente_sem_chave_diz_onde_procurar():
    config = LLMConfig(provider="anthropic", model="m", key_source="the tenant LLM key")
    with pytest.raises(LLMConfigError, match="tenant LLM key"):
        create_chat_model(config)
