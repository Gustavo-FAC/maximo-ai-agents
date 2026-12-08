---
title: Multi-cliente (cadastro no Postgres com RLS, chaves no OCI Vault)
type: concept
sources: []
related: [[vm-oci]], [[chave-api-por-usuario]], [[estado-do-projeto]], [[allowlist-somente-leitura]]
created: 2026-12-08
updated: 2026-12-08
---

# Multi-cliente

Decisão do usuário (2026-12-08): camada de cliente + **Postgres com RLS** + **OCI Vault
já**, antes do portal. Código feito e testado em 2026-12-08; falta criar banco e Vault
na OCI (ver "Para ligar em produção").

## Como funciona

- **`TenantContext`** (`tenancy/context.py`): tudo que uma pergunta precisa: regras do
  cliente (`ClientConfig`), URL do MCP, chave do Maximo **do gerente**, LLM do cliente,
  limite de concorrência e auditoria. Análises, ferramentas e grafos recebem o contexto
  pronto e nunca escolhem o cliente.
- **Produção:** `TenantResolver.context(tenant_id, user_id)` (`tenancy/resolve.py`) lê
  cadastro sob RLS do próprio cliente e as chaves no Vault. Os dois ids virão da sessão
  do portal (nunca de parâmetro). Acesso negado = mensagem genérica "Access denied."
- **Desenvolvimento:** `context_from_settings` usa o `.env` como antes (Claude Code,
  servidor `analises`, CLIs sem `--tenant`).
- CLIs (`analysis`, `evals`, `mcp.check_connection`) aceitam `--tenant X --user email`
  para usar cadastro + Vault; sem eles, `.env`.

## Banco (`src/maximo_agents/db/`)

- `bootstrap.sql` (uma vez, superusuário): papéis `maximo_agents_owner` (dono; migração
  e admin; não passa pela RLS) e `maximo_agents_app` (aplicação; sem BYPASSRLS).
- Migração `0001_multi_tenant.sql`: `tenants` (URL do MCP, regras, LLM, `llm_key_ref`,
  `max_concurrency`, ativo), `users` (e-mail único na plataforma, `maximo_user`,
  `maximo_key_ref`, ativo), `audit_events` (ferramenta, **nomes** dos argumentos, ok,
  erro, duração; sem valores nem resposta).
- RLS: `app_tenant()` lê `app.tenant_id`, posto por `SET LOCAL` em cada transação
  (`Database.tenant`). Sem o parâmetro a aplicação não vê nada. Aplicação só tem
  SELECT no cadastro e SELECT/INSERT na auditoria.
- Driver **síncrono** (psycopg 3 + pool) via `asyncio.to_thread`: o assíncrono não roda
  no loop padrão do Windows.
- Regras de análise seguem em `analysis/clients/<perfil>.toml` (versionadas); o
  cadastro aponta o perfil (`analysis_profile`).

## Cofre (`src/maximo_agents/vault/`)

- Banco guarda só o **OCID** do segredo; valor só em memória, cache de 5 min
  (`SECRET_CACHE_SECONDS`). Erros sem valor de segredo.
- `OCI_AUTH=config_file` (dev, `~/.oci/config`) ou `instance_principal` (VM).
- Nomes: `maximo-agents-<cliente>-maximo-<id do gerente>` e `maximo-agents-<cliente>-llm`.
- LLM: cliente sem chave própria usa a chave da plataforma (`ANTHROPIC_API_KEY`).

## CLI do operador

`uv run python -m maximo_agents.tenancy.admin` com `migrate`, `tenant-add`,
`tenant-list`, `tenant-update`, `tenant-set-llm-key`, `user-add`, `user-list`,
`user-set-maximo-key`, `user-disable`. Chaves digitadas sem eco (getpass), direto
para o Vault. Rodar num terminal próprio.

## Testes

- `tests/isolation/` (23): Postgres real; pulados sem `TEST_DATABASE_ADMIN_URL` e
  `TEST_DATABASE_URL`. Validado em 2026-12-08 num cluster temporário (initdb, porta
  55432) com o `bootstrap.sql` do repo: cliente só vê o próprio cadastro, nada sem
  cliente, sem vazamento no pool, app não altera cadastro, auditoria presa ao cliente
  (RLS + FK), gerente de outro cliente negado, inativos negados, CLI de admin.
- `tests/unit/test_vault.py`, `test_tenancy.py` (27): cofre com cliente OCI falso,
  cache, allowlist/limite/auditoria da sessão, contexto `.env`, LLM por cliente.

## Para ligar em produção (pendente, usuário)

1. **Postgres na VM** (Ubuntu): instalar, rodar `bootstrap.sql`, senhas com
   `\password`, `DATABASE_URL`/`DATABASE_ADMIN_URL` no `.env` da VM, `admin migrate`.
2. **OCI Vault**: criar Vault e chave mestra (AES) no compartimento; dynamic group com a
   VM; policies: `read secret-bundles` para a VM; `manage secret-family` + `use keys`
   para quem grava (admin). Preencher `OCI_*` no `.env`.
3. Cadastrar Itambé (`tenant-add`), gerente(s) (`user-add`) e chaves
   (`user-set-maximo-key`); conferir com `check_connection --tenant itambe --user ...`.
4. Na máquina de dev, `config_file` precisa de `~/.oci/config` (não existe hoje).

## Ainda não feito

- Login/portal (Argon2id, MFA, sessão) cria o contexto a partir da sessão: próximo passo.
- Limite de chamadas por dia/cliente (hoje só concorrência).
- Backup `pg_dump` para Object Storage.
