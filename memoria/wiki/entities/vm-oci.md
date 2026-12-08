---
title: VM na Oracle Cloud (produção, multi-cliente)
type: entity
sources: []
related: [[estado-do-projeto]], [[chave-api-por-usuario]], [[mas-mcp-server]], [[teste-consumo-tokens]]
created: 2026-12-04
updated: 2026-12-08
---

# VM na Oracle Cloud (OCI)

Criada em 2026-12-04 pelo usuário, no free tier (Always Free) da OCI.

## Configuração (decisão do usuário, 2026-12-04)

- Nome `maximo-agents-prod`, shape VM.Standard.A1.Flex (Ampere, ARM/aarch64).
- **2 OCPU, 12 GB de RAM, 50 GB de boot volume.** "Se precisar de mais, aumentamos"
  (o free tier ainda tem margem; disco só cresce, nunca diminui).
- Ubuntu 26.04.1 LTS, fuso America/Sao_Paulo, unattended-upgrades.
- **Sem VM de homologação** (decisão do usuário).
- **Serve vários clientes, não só a Itambé** (decisão do usuário, 2026-12-04).

## Acesso

- SSH com chave gerada pelo console da OCI (privada só na máquina do usuário).
- Código: clone por **deploy key só de leitura** (`maximo-agents-prod (OCI VM,
  read-only)`, cadastrada em 2026-12-04 pela conta dona do repositório).
- `.env` na VM com `chmod 600`, preenchido à mão na VM (nunca colado no chat).

## Validado em 2026-12-04

- VM alcança o MCP do Maximo da Itambé (GET sem chave → 405: rota responde, sem
  bloqueio de IP).
- uv 0.13.13, Python 3.12.16 (uv); `uv sync` ok em ARM; **562 testes passam**.
- `.env` criado (Itambé, sem LLM). `check_connection`: 10 ferramentas (9 `script_*` +
  `apischema`). `analysis backlog` com dados reais: 7165 abertas, lidas em 25 s.
  Idades contadas até a data real (homologação é cópia de ~abr/2026: idades infladas).

## Conta e rede (2026-12-04)

- Conta em **Pay As You Go** com alerta de orçamento (evita recuperar VM ociosa;
  recursos Always Free seguem grátis).
- **IP público reservado** (cliente pode liberar o IP da VM na rota do Maximo).
- **SSH aberto para qualquer IP** (decisão do usuário: colegas futuros vão acessar).
  Compensação: chaves bem guardadas, uma chave por pessoa em `authorized_keys`
  (remover ao sair), login por senha desligado, fail2ban.
- Conferido em 2026-12-04: `sshd -T` com `passwordauthentication no`,
  `kbdinteractiveauthentication no`, `permitrootlogin prohibit-password`. fail2ban
  ativo, jail `sshd` em `/etc/fail2ban/jail.local` (`backend = systemd`, 5 erros em
  10 min = 1 h de bloqueio). Desbloquear: `sudo fail2ban-client set sshd unbanip <IP>`.
- 80/443 só quando o portal existir (abrir também no `iptables` da imagem Ubuntu da
  Oracle).

## Cuidados

- Backup diário do Postgres no Object Storage desde 2026-12-08 (timer systemd 03:15,
  retenção 30 dias; ver [[multi-cliente]]).
- VM única com vários clientes concentra risco: chaves no OCI Vault, nunca em disco;
  auditoria; logs sem dado de cliente nem segredo.

## Multi-cliente (código pronto em 2026-12-08, ver [[multi-cliente]])

| Item | Antes | Agora (código) |
|---|---|---|
| Cliente atual | `TENANT_ID` do `.env` | `TenantContext` do cadastro (portal: da sessão) |
| URL do MCP | `.env` | Tabela `tenants` |
| Chave do Maximo | `.env` | Por gerente, OCID em `users`, valor no OCI Vault |
| Regras de análise | `itambe.toml` fixo | `analysis_profile` do cliente |
| LLM | Global | Por cliente (chave própria no Vault ou da plataforma) |
| Banco | Não existia | Postgres com RLS (`tenants`, `users`, `audit_events`) |
| Uso | Sem limite | Concorrência por cliente; limite diário ainda não |

**Ligado em 2026-12-08:** Postgres 18.7 local (127.0.0.1), migração 0001, OCI Vault com
instance principal (compartimento `maximo-agents`), Itambé e 1 gerente cadastrados;
`check_connection --tenant itambe` ok (11 ferramentas). Passos em [[multi-cliente]].
`.env` da VM **sem** `MAXIMO_MCP_URL`/`MAXIMO_API_KEY` (2026-12-08, decisão do usuário):
na VM só modo `--tenant`; sem ele o comando para pedindo as variáveis.
