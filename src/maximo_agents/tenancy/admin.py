"""CLI do operador: banco, clientes, gerentes e chaves (no OCI Vault).

Usa DATABASE_ADMIN_URL (dono das tabelas). Chaves são digitadas sem eco e vão direto
para o Vault; o banco guarda só o OCID. Rodar num terminal próprio (não colar chave em
chat nem em linha de comando).

    uv run python -m maximo_agents.tenancy.admin migrate
    uv run python -m maximo_agents.tenancy.admin tenant-add itambe --name "Itambé Cimentos" \\
        --mcp-url https://... --llm-provider anthropic --llm-model claude-sonnet-5-5
    uv run python -m maximo_agents.tenancy.admin tenant-list
    uv run python -m maximo_agents.tenancy.admin tenant-update itambe --max-concurrency 2
    uv run python -m maximo_agents.tenancy.admin tenant-set-llm-key itambe
    uv run python -m maximo_agents.tenancy.admin user-add itambe gerente@cliente.com \\
        --name "Nome" --maximo-user LOGIN
    uv run python -m maximo_agents.tenancy.admin user-list itambe
    uv run python -m maximo_agents.tenancy.admin user-set-maximo-key itambe gerente@cliente.com
    uv run python -m maximo_agents.tenancy.admin user-disable itambe gerente@cliente.com
"""

import argparse
import asyncio
import getpass
import re
import sys

import psycopg
from pydantic import SecretStr

from maximo_agents.analysis.config import ClientConfigError, load_client_config
from maximo_agents.config.settings import Settings, get_settings
from maximo_agents.db import DatabaseError, admin_connection, check_tenant_id
from maximo_agents.db import repository as repo
from maximo_agents.db.migrate import migrate
from maximo_agents.llm.gateway import LLMConfigError, validate_llm
from maximo_agents.vault import VaultError, create_secret_store

_URL = re.compile(r"^https://\S+$")


class AdminError(ValueError):
    """Entrada inválida ou cadastro inexistente (mensagem para o operador)."""


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m maximo_agents.tenancy.admin")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("migrate", help="Aplica as migrações pendentes")

    add = sub.add_parser("tenant-add", help="Cadastra um cliente")
    add.add_argument("tenant")
    add.add_argument("--name", required=True)
    add.add_argument("--mcp-url", required=True)
    add.add_argument("--llm-provider", required=True)
    add.add_argument("--llm-model", required=True)
    add.add_argument("--llm-base-url", default="")
    add.add_argument("--analysis-profile", help="Regras em analysis/clients/ (padrão: o id)")
    add.add_argument("--max-concurrency", type=int, default=4)

    sub.add_parser("tenant-list", help="Lista os clientes")

    upd = sub.add_parser("tenant-update", help="Altera um cliente")
    upd.add_argument("tenant")
    upd.add_argument("--name")
    upd.add_argument("--mcp-url")
    upd.add_argument("--llm-provider")
    upd.add_argument("--llm-model")
    upd.add_argument("--llm-base-url")
    upd.add_argument("--analysis-profile")
    upd.add_argument("--max-concurrency", type=int)
    state = upd.add_mutually_exclusive_group()
    state.add_argument("--active", dest="active", action="store_true", default=None)
    state.add_argument("--inactive", dest="active", action="store_false")

    llm_key = sub.add_parser("tenant-set-llm-key", help="Grava a chave de LLM do cliente")
    llm_key.add_argument("tenant")

    uadd = sub.add_parser("user-add", help="Cadastra um gerente")
    uadd.add_argument("tenant")
    uadd.add_argument("email")
    uadd.add_argument("--name", required=True)
    uadd.add_argument("--maximo-user", help="Login no Maximo dono da chave")

    ulist = sub.add_parser("user-list", help="Lista os gerentes de um cliente")
    ulist.add_argument("tenant")

    ukey = sub.add_parser("user-set-maximo-key", help="Grava a chave do Maximo do gerente")
    ukey.add_argument("tenant")
    ukey.add_argument("email")

    udis = sub.add_parser("user-disable", help="Desativa um gerente")
    udis.add_argument("tenant")
    udis.add_argument("email")
    return parser.parse_args(argv)


def _tenant_id(value: str) -> str:
    try:
        return check_tenant_id(value)
    except DatabaseError as e:
        raise AdminError(str(e)) from None


def _check_url(url: str) -> str:
    if not _URL.match(url):
        raise AdminError("--mcp-url must be an https:// URL.")
    return url


def _check_profile(profile: str) -> str:
    try:
        load_client_config(profile)
    except ClientConfigError as e:
        raise AdminError(f"Analysis profile: {e}") from None
    return profile


def _check_concurrency(value: int) -> int:
    if not 1 <= value <= 32:
        raise AdminError("--max-concurrency must be from 1 to 32.")
    return value


def _require_tenant(conn, tenant_id: str) -> repo.TenantRecord:
    tenant = repo.get_tenant(conn, tenant_id)
    if tenant is None:
        raise AdminError(f"No tenant '{tenant_id}'.")
    return tenant


def _require_user(conn, tenant_id: str, email: str) -> repo.UserRecord:
    user = repo.get_user_by_email(conn, email)
    if user is None or user.tenant_id != tenant_id:
        raise AdminError(f"No user '{repo.normalize_email(email)}' in tenant '{tenant_id}'.")
    return user


def cmd_migrate(conn, args, settings) -> None:
    applied = migrate(conn)
    print(f"Migrações aplicadas: {', '.join(applied)}" if applied else "Banco já atualizado.")


def cmd_tenant_add(conn, args, settings) -> None:
    tenant_id = _tenant_id(args.tenant)
    try:
        provider = validate_llm(args.llm_provider, args.llm_model)
    except LLMConfigError as e:
        raise AdminError(str(e)) from None
    tenant = repo.TenantRecord(
        id=tenant_id,
        name=args.name.strip(),
        mcp_url=_check_url(args.mcp_url),
        analysis_profile=_check_profile(args.analysis_profile or tenant_id),
        llm_provider=provider,
        llm_model=args.llm_model.strip(),
        llm_base_url=args.llm_base_url,
        max_concurrency=_check_concurrency(args.max_concurrency),
    )
    try:
        repo.insert_tenant(conn, tenant)
    except psycopg.errors.UniqueViolation:
        raise AdminError(f"Tenant '{tenant_id}' already exists.") from None
    print(f"Cliente '{tenant_id}' cadastrado.")


def cmd_tenant_list(conn, args, settings) -> None:
    tenants = repo.list_tenants(conn)
    for t in tenants:
        llm_key = "própria" if t.llm_key_ref else "plataforma"
        state = "ativo" if t.active else "INATIVO"
        print(
            f"{t.id:16} {state:8} {t.name}  regras={t.analysis_profile}  "
            f"llm={t.llm_provider}/{t.llm_model} (chave {llm_key})  "
            f"concorrência={t.max_concurrency}"
        )
    print(f"\n{len(tenants)} cliente(s).")


def cmd_tenant_update(conn, args, settings) -> None:
    tenant = _require_tenant(conn, _tenant_id(args.tenant))
    fields = {}
    if args.name is not None:
        fields["name"] = args.name.strip()
    if args.mcp_url is not None:
        fields["mcp_url"] = _check_url(args.mcp_url)
    if args.llm_provider is not None or args.llm_model is not None:
        provider = args.llm_provider if args.llm_provider is not None else tenant.llm_provider
        model = args.llm_model if args.llm_model is not None else tenant.llm_model
        try:
            fields["llm_provider"] = validate_llm(provider, model)
        except LLMConfigError as e:
            raise AdminError(str(e)) from None
        fields["llm_model"] = model.strip()
    if args.llm_base_url is not None:
        fields["llm_base_url"] = args.llm_base_url
    if args.analysis_profile is not None:
        fields["analysis_profile"] = _check_profile(args.analysis_profile)
    if args.max_concurrency is not None:
        fields["max_concurrency"] = _check_concurrency(args.max_concurrency)
    if args.active is not None:
        fields["active"] = args.active
    if not fields:
        raise AdminError("Nothing to update.")
    repo.update_tenant(conn, tenant.id, **fields)
    print(f"Cliente '{tenant.id}' atualizado: {', '.join(sorted(fields))}.")


def _read_secret(prompt: str) -> SecretStr:
    value = getpass.getpass(prompt).strip()
    if not value:
        raise AdminError("Empty key: nothing saved.")
    return SecretStr(value)


def _store_secret(
    settings: Settings, ref: str | None, name: str, value: SecretStr, description: str
) -> str:
    """Troca a versão do segredo que já existe ou cria um novo; devolve o OCID."""
    store = create_secret_store(settings)
    if ref:
        asyncio.run(store.update(ref, value))
        return ref
    return asyncio.run(store.create(name, value, description))


def cmd_tenant_set_llm_key(conn, args, settings) -> None:
    tenant = _require_tenant(conn, _tenant_id(args.tenant))
    value = _read_secret(f"Chave de LLM do cliente {tenant.id} (não aparece): ")
    ref = _store_secret(
        settings,
        tenant.llm_key_ref,
        f"maximo-agents-{tenant.id}-llm",
        value,
        f"LLM API key of tenant {tenant.id}",
    )
    if ref != tenant.llm_key_ref:
        repo.update_tenant(conn, tenant.id, llm_key_ref=ref)
    print(f"Chave de LLM do cliente '{tenant.id}' gravada no Vault.")


def cmd_user_add(conn, args, settings) -> None:
    tenant = _require_tenant(conn, _tenant_id(args.tenant))
    try:
        user = repo.insert_user(conn, tenant.id, args.email, args.name, args.maximo_user)
    except psycopg.errors.UniqueViolation:
        raise AdminError("E-mail already registered (in this or another tenant).") from None
    except psycopg.errors.CheckViolation:
        raise AdminError("Invalid e-mail or name.") from None
    print(f"Gerente {user.email} cadastrado em '{tenant.id}' (id {user.id}).")
    print("Próximo passo: user-set-maximo-key.")


def cmd_user_list(conn, args, settings) -> None:
    tenant = _require_tenant(conn, _tenant_id(args.tenant))
    users = repo.list_users(conn, tenant.id)
    for u in users:
        key = "com chave" if u.maximo_key_ref else "SEM CHAVE"
        state = "ativo" if u.active else "INATIVO"
        print(f"{u.email:36} {state:8} {key:9} maximo={u.maximo_user or '-'}  {u.display_name}")
    print(f"\n{len(users)} gerente(s) em '{tenant.id}'.")


def cmd_user_set_maximo_key(conn, args, settings) -> None:
    tenant_id = _tenant_id(args.tenant)
    user = _require_user(conn, tenant_id, args.email)
    value = _read_secret(f"Chave de API do Maximo de {user.email} (não aparece): ")
    ref = _store_secret(
        settings,
        user.maximo_key_ref,
        f"maximo-agents-{tenant_id}-maximo-{user.id}",
        value,
        f"Maximo API key of a manager of tenant {tenant_id}",
    )
    if ref != user.maximo_key_ref:
        repo.update_user(conn, user.id, maximo_key_ref=ref)
    print(f"Chave do Maximo de {user.email} gravada no Vault.")


def cmd_user_disable(conn, args, settings) -> None:
    tenant_id = _tenant_id(args.tenant)
    user = _require_user(conn, tenant_id, args.email)
    repo.update_user(conn, user.id, active=False)
    print(f"Gerente {user.email} desativado (a chave segue no Vault; revogar no Maximo).")


COMMANDS = {
    "migrate": cmd_migrate,
    "tenant-add": cmd_tenant_add,
    "tenant-list": cmd_tenant_list,
    "tenant-update": cmd_tenant_update,
    "tenant-set-llm-key": cmd_tenant_set_llm_key,
    "user-add": cmd_user_add,
    "user-list": cmd_user_list,
    "user-set-maximo-key": cmd_user_set_maximo_key,
    "user-disable": cmd_user_disable,
}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = parse_args(sys.argv[1:] if argv is None else argv)
    settings = get_settings()
    try:
        with admin_connection(settings.database_admin_url) as conn:
            COMMANDS[args.command](conn, args, settings)
    except (AdminError, DatabaseError, VaultError) as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
