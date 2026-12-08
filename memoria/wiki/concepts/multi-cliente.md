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

## Produção (ligada na VM em 2026-12-08)

1. **Postgres 18.7** na VM (apt; escuta só 127.0.0.1):
   `sudo -u postgres psql -v ON_ERROR_STOP=1 < src/maximo_agents/db/bootstrap.sql`;
   senhas com `openssl rand -hex 24` em variáveis do shell, `ALTER ROLE ... PASSWORD`
   via stdin e URLs anexadas ao `.env` por `printf` (nada na tela nem no histórico);
   `admin migrate`.
2. **OCI:** compartimento próprio `maximo-agents` (limite das policies, sem `where`);
   vault (não "virtual private") e chave mestra HSM AES-256 **no mesmo compartimento**;
   dynamic group `maximo-agents-vm` (`instance.id = '<OCID da VM>'`, domínio Default);
   policy no root:
   ```
   Allow dynamic-group maximo-agents-vm to manage secret-family in compartment maximo-agents
   Allow dynamic-group maximo-agents-vm to use vaults in compartment maximo-agents
   Allow dynamic-group maximo-agents-vm to use keys in compartment maximo-agents
   ```
   A VM também grava segredos: o CLI de admin roda nela (banco só local). Criar segredo
   pede `use vaults` (VAULT_CREATE_SECRET) e `use keys` (KEY_ENCRYPT).
   `.env`: `OCI_AUTH=instance_principal`, `OCI_COMPARTMENT_ID`, `OCI_VAULT_ID`, `OCI_KEY_ID`.
3. Itambé (`tenant-add itambe ... --llm-provider anthropic --llm-model
   claude-sonnet-5-5`), gerente e chave cadastrados; `check_connection --tenant itambe
   --user ...` lista as 11 ferramentas.
4. Na máquina de dev, `config_file` precisa de `~/.oci/config` (não existe hoje).

**Erro visto:** `Vault create failed (HTTP 404, NotAuthorizedOrNotFound)` com vault e
segredos acessíveis = chave mestra em outro compartimento (o console sugere o
compartimento atual na criação). Diagnóstico: `get_vault`, `get_key` (endpoint de
gerenciamento do vault) e `list_keys(compartimento)` com o instance principal.

## Backup (ligado em 2026-12-08)

- `uv run python -m maximo_agents.db.backup` (`db/backup.py`): `pg_dump -Fc` com o papel
  dono (vê todos os clientes; senha por `PGPASSWORD`), envio ao bucket
  `OCI_BACKUP_BUCKET` com a autenticação do Vault (`config/oci.py`). Nome
  `postgres/maximo_agents-AAAAMMDDTHHMMSSZ.dump` (UTC), `if-none-match: *`. `--local DIR`
  só gera o arquivo.
- OCI: bucket privado `maximo-agents-backup` **no compartimento `maximo-agents`**, chave
  da Oracle, regra de ciclo de vida "excluir após 30 dias" no prefixo `postgres/`.
  Policy `maximo-agents-backup` (root):
  ```
  Allow dynamic-group maximo-agents-vm to manage objects in compartment maximo-agents where all {target.bucket.name = 'maximo-agents-backup', any {request.permission = 'OBJECT_CREATE', request.permission = 'OBJECT_INSPECT'}}
  Allow service objectstorage-sa-saopaulo-1 to manage object-family in compartment maximo-agents
  ```
  A VM só cria objetos: não lê, não apaga, não sobrescreve (VM tomada não destrói backup).
  A 2ª linha é do próprio serviço, exigida pela regra de ciclo de vida
  (`InsufficientServicePermissions` com o bucket fora do compartimento).
- systemd: `deploy/systemd/maximo-agents-backup.{service,timer}`, todo dia 03:15 (+ até
  10 min), `Persistent=true`. Log: `journalctl -u maximo-agents-backup.service`.
- Validado em 2026-12-08: 14 KB enviados (manual e pelo systemd); restauração num banco
  à parte (`createdb ... maximo_agents_restore` + `pg_restore`) com 1 cliente, 1
  gerente, 58 linhas de auditoria. Restaurar de verdade: baixar o objeto pelo console
  (a VM não lê o bucket), `scp`, `pg_restore` (comandos no docstring de `db/backup.py`).
- Sem alerta de falha ainda: conferir o log ou o bucket de vez em quando.

## Ainda não feito

- Login/portal (Argon2id, MFA, sessão) cria o contexto a partir da sessão: próximo passo.
- Limite de chamadas por dia/cliente (hoje só concorrência).
