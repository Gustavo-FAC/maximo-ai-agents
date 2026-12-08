---
title: Estado do projeto
type: synthesis
sources: []
related: [[mas-mcp-server]], [[allowlist-somente-leitura]], [[automation-scripts-como-ferramentas]], [[chave-api-por-usuario]], [[doc-mcp-server]], [[guia-automation-scripts]]
created: 2026-10-21
updated: 2026-12-08
---

# Estado do projeto

Ler no início de cada sessão. Atualizar no fim.

## Onde paramos (2026-12-08, fim do dia): multi-cliente e backup ligados na VM

- Commits `ef955d1` (código) e `dee2c34` (docs) na `main`.
- **VM:** Postgres 18.7 (só 127.0.0.1), `bootstrap.sql`, senhas geradas sem eco direto
  no `.env`, migração 0001. **OCI:** compartimento `maximo-agents`, vault e chave HSM
  AES nele, dynamic group `maximo-agents-vm`, policy no root, `OCI_AUTH=instance_principal`.
- Itambé cadastrada (`anthropic`/`claude-sonnet-5-5`), 1 gerente (o usuário) com chave
  no Vault; `check_connection --tenant itambe --user ...`: **11 ferramentas** via
  cadastro + Vault. `analysis backlog --tenant itambe`: 7165 abertas em 26 s (igual ao
  modo `.env`); `audit_events` grava ferramenta, nomes dos argumentos, ok e duração.
- Tropeço: chave mestra criada fora do compartimento do vault → `HTTP 404
  NotAuthorizedOrNotFound` ao gravar; recriada no `maximo-agents`.
- `maximo_user` corrigido por SQL (CLI não tem `user-update`; fazer se precisar de novo).
- `MAXIMO_MCP_URL` e `MAXIMO_API_KEY` removidas do `.env` da VM (decisão do usuário):
  cadastro + Vault são a única fonte; `check_connection --tenant itambe` ok depois.
- **Backup** (2026-12-08): `db/backup.py` + timer systemd diário, bucket
  `maximo-agents-backup` (VM só cria objetos; retenção 30 dias); envio e restauração
  conferidos na VM. 650 testes. Commit `6b08402`.
- Dependabot: 30 alertas (todos `filelock` < 4.3.0, só dev via pre-commit) resolvidos com
  `filelock` 4.3.3 (`930757e`); PR #1 fechado (base antiga do `uv.lock`). 0 alertas.
- **Parou em:** backup validado; docs desta sessão na wiki e `CLAUDE.md`.

### Pendências consolidadas (2026-12-08)

**Produção / plataforma**
1. Cadastrar os demais gerentes da Itambé (`user-add` + `user-set-maximo-key`, chave
   criada por cada um no Maximo).
2. Alerta de falha do backup (hoje só `journalctl` ou olhar o bucket).
3. **Login do portal** (Argon2id, MFA TOTP, sessão) criando o `TenantContext` da sessão:
   próximo passo grande.
4. Limite diário de chamadas por cliente (hoje só concorrência).
5. CLI `user-update` (hoje alterar `maximo_user` exige SQL).
6. `~/.oci/config` na máquina de dev (só se for usar Vault/backup fora da VM).
7. `.mcp.json` do Claude Code: `${MAXIMO_MCP_URL}` vem do ambiente do shell, não do
   `.env` (MCP `maximo` falha ao abrir).

**LLM**
8. Conta da Anthropic sem crédito: rodar evals (`tests/evals/`) e o grafo real; LLM real
   na VM.
9. Decidir prompt caching no gateway e enxugar descrições das ferramentas
   ([[teste-consumo-tokens]]).

**Maximo / ferramentas**
10. `QUERYINSPECTIONS`: Log Level `ERROR` no Maximo; decidir saída de `DORMANT_TOOLS`.
11. Log Level `ERROR` nos demais scripts.

**Consultor funcional:** perguntas abertas em [[perguntas-consultor]] (OS preventivas sem
`pmnum`, PMs vencidas desde 2007, APROG fora do cumprimento, leitura de emitidas ×
executadas, regra `Mel/Imp/Imi` → `Prio`).

## Onde paramos (2026-12-08, manhã): multi-cliente (código pronto)

- Decisão do usuário: camada de cliente + **Postgres com RLS** + **OCI Vault já**.
  Detalhes em [[multi-cliente]].
- Feito: `TenantContext`/`TenantResolver` (`tenancy/`), banco (`db/`: bootstrap,
  migração 0001, pool com `SET LOCAL app.tenant_id`), cofre (`vault/`: OCI Vault +
  cache), sessão do Maximo com limite por cliente e auditoria (só nomes dos argumentos),
  LLM por cliente (`LLMConfig`), CLI de admin (`tenancy.admin`), `--tenant/--user` nas
  CLIs `analysis`, `evals` e `check_connection`. Modo `.env` inalterado (dev).
- Testes: **637 passam** (23 de isolamento em Postgres real temporário, 27 de unidade
  novos). Modo `.env` conferido com o Maximo real (`check_connection` 11 ferramentas,
  `reliability --asset MOI0001`).
- **Pendente (usuário):** Postgres na VM; Vault, chave, dynamic group e policies na OCI;
  `~/.oci/config` na máquina de dev; cadastrar Itambé e gerentes; commitar.
- MCP `maximo` do Claude Code falhou ao abrir (2026-12-08): `.mcp.json` usa
  `${MAXIMO_MCP_URL}` do ambiente do shell, não do `.env`.

## Onde paramos (2026-12-07): ferramenta de inspeções (análise)

- Viabilidade de `QUERYINSPECTIONS` em [[ferramenta-inspecoes]]: módulo Inspections
  existe (`MXAPIINSPFORM`/`MXAPIINSPRESULT`); rotas INSP da PRODUCAO em teste desde
  27/11/2026 (planos `PTINSP*` sem tarefas) e OS `CPG` "NÃO CONFORME" como follow-up.
- Escopo do usuário: **resultados dos formulários e respostas às perguntas**. Script
  `QUERYINSPECTIONS` escrito (16 parâmetros: datas ou `wonums`/`resultnums`, form,
  status, ativo, location, nome do form, `action_required`, `include_answers`),
  allowlist em `DORMANT_TOOLS`, README e INSTALACAO, 18 testes novos (587 no total),
  Ruff ok. **Não instalado, não commitado.**
- **Instalado e testado via MCP (2026-12-07):** 422 resultados no último ano (83 desde
  20/11); datas, `date_field=statusdate`, `resultnums`, `wonums` (rota 1633980: 29
  filhas, 28 PENDENTE, 1 EMAND), `siteid`, `status`, `assetnum`, `location`, `text`
  (nome do form), paginação, `fields`, `include_answers` e `action_required` ok; erros
  `required`, `range_too_large`, `invalid_date_field`, `unknown_field` ok. Respostas com
  pergunta, campo, valor; não conformes com `actionrequired` e `fupobjectid` = **OS `CPG`
  "NÃO CONFORME: <pergunta>"** (AGENV): ciclo confirmado. Form RG02 traz campos
  equipe, melhoria?, risco parada/ambiente/acidente?, motivo (texto) e foto.
- **Erro de instalação:** variável criada como **`inspformum`** (falta `n`); servidor
  recusa `inspformnum`. Recriar no Maximo como `inspformnum` e testar o filtro.
  Retestado em 2026-12-07 (2ª vez): MCP ainda expõe `inspformum`; com
  `inspformum=1138` o script ignora (`filters` vazio, total 83 igual).
  **Corrigido e validado em 2026-12-07 (3º teste):** MCP expõe `inspformnum`; último ano
  422 resultados sem filtro, `inspformnum=1138` → 5 (todos RG02 - Regueira, `filters`
  preenchido), `XYZ999` → 0.
  `fields=form_name` dá `unknown_field` (nome vem sempre, não é campo): aceitar em
  silêncio se o LLM pedir.
- Resultado EMAND (1515, MOI0012) sem respostas: provável preenchimento não
  sincronizado do Mobile; conferir quando concluir.
- **Pendente:** Log Level `ERROR`, commitar; decidir se sai de
  `DORMANT_TOOLS` (só dado de teste até a Itambé usar em produção).

## Onde paramos (2026-12-04): VM na Oracle Cloud

- Usuário criou `maximo-agents-prod` na OCI (free tier, ARM): **2 OCPU, 12 GB, 50 GB**,
  Ubuntu 26.04; aumentar se precisar. Sem homologação. **Serve vários clientes.**
- Repo clonado por deploy key só de leitura; `uv sync` ok em ARM, 562 testes passam;
  VM alcança o MCP da Itambé. Detalhes em [[vm-oci]].
- `.env` na VM; `check_connection` (10 ferramentas) e `analysis backlog` ok com dados
  reais. Conta em Pay As You Go com alerta; IP público reservado; SSH aberto (decisão
  do usuário, colegas futuros), compensado com chave por pessoa e fail2ban.
- **Pendente:** código multi-cliente (tabela em [[vm-oci]]) antes do 2º cliente; LLM
  real na VM quando houver crédito; portal (usuário ainda não pediu para começar).

## Onde paramos (2026-12-04): teste de consumo de tokens

- Claude Code simulou o LLM no grafo real (37 perguntas, 16 ferramentas, Maximo real).
  Resultado em [[teste-consumo-tokens]]: ~US$ 0,15/pergunta no Opus 5.5 sem cache,
  ~US$ 0,03 com cache quente; definições das ferramentas = ~85% da entrada.
- Usuário da chave do Maximo voltou para PT (BMXAA10147E); corrigido pelo usuário.
- **Pendente:** decidir prompt caching no gateway e enxugar descrições das
  ferramentas; com crédito, rodar evals gravando uso real (calibrar a estimativa).

## Onde paramos (2026-11-25): `laborcode` com designações validado e commitado

**Feito nesta sessão:**
- Usuário recolou `QUERYWORKORDERS`. Teste via MCP do Claude Code (MCP `maximo` abriu):
  `laborcode=003120` → 70 OS em mai/2024–abr/2025 (antes 59: +11 das designações,
  OS sem tipo, ex. 1129691, 1115295) e 7 em mai/2025–abr/2026 (antes 0: inspeções MS de
  painel CLP/SDCD em EMAND, ex. 1553920). 1 ano responde rápido.
- OS 1553920 conferida à mão pelo usuário na aba Designações.
- 562 testes, Ruff ok. Código e docs commitados.

**Próxima fase (usuário, 2026-11-25): LLM real e portal no ar.**
1. **LLM real:** conta da Anthropic ainda sem crédito. Quando tiver: pôr
   `LLM_PROVIDER=anthropic` e `LLM_MODEL` no `.env` (hoje só tem `ANTHROPIC_API_KEY`),
   1 chamada curta de teste, depois `uv run python -m maximo_agents.evals --today <data>`.
2. **Portal:** não existe ainda (`api/`, `auth/`, `audit/` vazios). Usuário pediu para
   **não começar** por enquanto. Sugestão dada: MVP local (FastAPI + Jinja/HTMX, login
   com convite, Argon2id, MFA TOTP, sessão no servidor, chat ligado ao roteador).

**Pendente:**
1. Busca de mão de obra pelo nome continua sem ferramenta (agente pede o código).
2. Demais pendências: seções abaixo (consultor; perguntas do guia sem ferramenta).

## Onde paramos (2026-11-24): `laborcode` com designações (pergunta 6)

**Validado via MCP** (pela sessão do repo; MCP `maximo` do Claude Code não abriu:
`'url' is not a valid URL`). Antes, chave voltou para PT (BMXAA10147E), corrigida
pelo usuário.
- Filtro `laborcode` (WPLABOR) certo: `003120` = 59 OS (mai/2024–abr/2025, 52 de
  nov/2024, MS de calibração externa, INSTRUM); OS 1100135 conferida à mão pelo
  usuário. `3120` = 0 (zeros à esquerda contam). Outros 12 códigos do cadastro = 0
  em 2023–2026; nada em WPLABOR depois de nov/2024 (planejam só a categoria, ex.
  `MEC`).
- **Usuário: a Itambé designa na aba Designações (ASSIGNMENT).** Substitui a resposta
  do consultor ("mão de obra planejada").
- Feito (**não instalado, não commitado**): `laborcode` lê WPLABOR **e** ASSIGNMENT,
  na OS ou numa tarefa (4 `exists`, binds `ASSIGNMENT.LABORCODE`); 18 parâmetros,
  schema igual. Allowlist e receita (regra 15: designações; zeros à esquerda);
  subagente regenerado; README, INSTALACAO (seção 2026-11-24). 562 testes, Ruff ok.

**Pendente:**
1. Usuário recolar `QUERYWORKORDERS` (roteiro em INSTALACAO, seção 2026-11-24) e
   mandar uma OS com alguém na aba Designações + código; testar 1 ano (tempo).
2. Conferido: commitar código + docs.
3. Arrumar o `.mcp.json` / variável `MAXIMO_MCP_URL` para o MCP `maximo` abrir no
   Claude Code.
4. Busca de mão de obra pelo nome continua sem ferramenta (agente pede o código).

## Onde paramos (2026-11-19, fim do dia): `QUERYMETERREADINGS`

**Feito nesta sessão:**
- Reteste após recolar `key_fields`: `fields=reading` traz `pointnum` e `points`
  completo (antes vazio). jan–abr/2026 = 1425 leituras em MEASUREMENT.
  `fields_unavailable=["delta"]` no padrão de measurement é esperado.
- Achado: limites **não** são todos 0 (como se anotou antes). MCE393/MCE394 (escova
  do `MCA0617`): lowerwarning 30, loweraction 24, upper 0. Maximo grava 0 = sem limite.
- Correção `clear_zero_limits` (limite 0 → `null`), teste novo, 561 testes, commit
  `6ed9b57` na `main` (**sem push**).

**Reteste 2026-11-23:** `clear_zero_limits` recolado e **funcionando via MCP**.
`assetnum=MCA0617` (mai/2025–abr/2026, 414 leituras): pontos 2987 (MCE393) e 2988
(MCE394) com upper `null`, lowerwarning 30, loweraction 24. Atenção: MCE393/MCE394
são `metername`; `pointnum` é 2987/2988.

**Pendente:**
1. ~~Recolar e retestar limite 0 → `null`.~~ Feito em 2026-11-23.
2. Checklist do README ainda aberto: índices de MEASUREMENT/METERREADING; `total` de
   um ano igual ao app; `location` com `continuous` dá `not_supported`; sem datas dá
   `required`.
3. Ferramenta continua em `DORMANT_TOOLS`: perguntar ao consultor se algum gerente
   precisa de leituras (são aferição/checklist, poucos pontos com faixa).
4. Fila geral (sem mudança): código real de mão de obra (`laborcode`); manutenção
   externa (15-17); respostas do consultor; evals com LLM real (conta sem crédito).

## 2026-11-19 (antes): instalação e validação das perguntas 6, 10, 13-14

Usuário reinstalou `QUERYWORKORDERS`/`QUERYASSETS` e instalou `QUERYSRS`. Código
commitado (`c5b36cb`, `a675bfe`), docs neste commit. 531 testes, Ruff limpo.
- **Q10 spec: funcionando via MCP.** `POTENCIA` 45–55 CV e 33,1–40,45 kW devolvem
  os mesmos 40 motores (valores cadastrados em CV).
- **Q6 `laborcode`:** roda (código inventado = 0 OS); **falta código real** do usuário.
- **Q13-14 `QUERYSRS`:** busca, `ticketids`, limite de 366 dias e
  `include_workorders` ok (SR 10200 → OS 1632462). Homologação quase sem SR (54 desde
  abr/2026, testes; nenhuma mai/2025–abr/2026); status NOVO, AGAPROV, CANCELADO,
  FECHADO. `ticketid` pula muito (sequência partilhada com outros tickets?).
- `include_history` falhava: **BMXAA4176E, TKSTATUS sem `OWNER`**. Corrigido: campos
  do histórico conferidos no dicionário de dados (`available_fields`).
- **`ownergroup` vazio em todas as SR:** a Itambé usa o campo próprio
  `ITCOWNERGROUP` (apischema MXAPISR: "para o status não mudar sozinho para
  QUEUED"). `QUERYSRS` agora lê o primeiro de (`itcownergroup`, `ownergroup`) que
  existir; nome na resposta continua `ownergroup` (sem mudança de schema/agentes).

- **Recolado e conferido (2026-11-19): `QUERYSRS` funcionando via MCP.** Histórico
  da SR 10200: NOVO → AGAPROV → EMAND → SOLUC ("Concluído pelo Mobile") → FECHADO;
  TKSTATUS só com status, changedate, changeby, memo. `ownergroup` (de
  `itcownergroup`): DEM-PCM, DEE-PCM, DRB-PCM, DPROD-PCM, DPROD-CL; filtro DEM-PCM +
  NOVO/AGAPROV/EMAND = 27 (igual à mão). Pendentes da pergunta 13: provavelmente
  NOVO, AGAPROV, EMAND (e SOLUC?): confirmar com o consultor.

**Próximo, nesta ordem:**
1. Código real de mão de obra para validar `laborcode`.
2. ~~Testar o subagente `analise-os` com as ferramentas novas.~~ Feito em 2026-11-19:
   6 perguntas (atraso 2049; emitidas × executadas out/2026 546 / 24,0%, por equipe e
   modalidade; cumprimento mar/2026 63,3%; SS pendentes 38 por grupo + SS 10200;
   motores 50 CV 38 e 30–40 kW 44; "OS do João" pede o código). Números conferidos.
   Correções na receita: regra 16 (unidade da spec é por ativo: o agente dizia "POTENCIA
   em kW", mas 33 dos 44 estão em CV) e regra 17 (mostrar a base do percentual:
   canceladas ao lado). Retestes ok.
3. **Leituras de medidores (`QUERYMETERREADINGS`, 2026-11-19, pedido do usuário):**
   script no código, 12 parâmetros; `reading_type` measurement (MEASUREMENT: indicador,
   característica, pontos de Monitoramento de Condições) ou continuous (METERREADING:
   horímetro, `delta`); resposta traz `meters` (unidade) e `points` (limites de
   alerta/ação). Campos conferidos no dicionário de dados (`fields_unavailable`).
   **Instalado e funcionando via MCP (2026-11-19)** após duas correções na instalação:
   usuário da chave com idioma EN (`BMXAA10147E` derrubava todos os scripts) e
   variável criada como `matername` (typo) trocada por `metername`. Conferido:
   filtro `metername` com 1 e 2 valores, nome inexistente = 0, limite de 366 dias.
   **Dados da Itambé (mai/2025–abr/2026):** 3581 leituras em MEASUREMENT, **zero em
   METERREADING** (sem horímetro/contador). Medidores vistos tipo `CALIBRE`: aferição
   de balança (`AFERFIN*`, kg, `ENS0001`, FABRICA) e resistência ôhmica de rotor
   (`MROR60`, ohm, MINERACAO), lançados por inspetor (checklist).
   Correção 1 (mesmo dia): `fields` sem `pointnum` deixava `points` vazio; agora cada
   tipo tem `key_fields` (measurement inclui `pointnum`). **Recolada e conferida.**
   Correção 2 (mesmo dia): limites quase todos 0, mas MCE393/MCE394 (escova do
   `MCA0617`, mm) têm lowerwarning 30 e loweraction 24 com upper 0; Maximo grava 0 para
   "sem limite" (upper 0 daria alarme falso). `clear_zero_limits` (0 → `null`), commit
   `6ed9b57`. **Falta recolar** (ver "Onde paramos").
   **Continua fora dos agentes** (`DORMANT_TOOLS`): leituras são de aferição/checklist,
   não de condição; levar ao consultor se algum gerente precisa disso.
4. Depois: manutenção externa (15-17) pela ordem de compra; busca de mão de obra por
   nome; respostas pendentes do consultor; evals com LLM real (conta sem crédito).

## 2026-11-18: designação, especificação e SS (perguntas 6, 10, 13-14)

Pedido do usuário ("Faça essas coisas"). 527 testes, Ruff limpo. **Nada instalado
ainda:** o usuário reinstala no Maximo e reinicia o Claude Code.
- **Q6** `QUERYWORKORDERS` filtro `laborcode` (18 parâmetros): `exists` em WPLABOR na
  OS ou numa tarefa dela. Sem ferramenta para achar o código da mão de obra pelo nome
  (receita manda pedir o código).
- **Q10** `QUERYASSETS` filtro `spec_attribute` (até 5), `spec_min`, `spec_max`,
  `spec_unit` (18 parâmetros): `exists` em ASSETSPEC; potência (KW, W, MW, CV, HP) e
  tensão (V, KV) convertidas no SQL (`case upper(measureunitid)`), limites em
  milésimos inteiros (SqlFormat lê decimal pela localidade). Atributo da Itambé:
  `POTENCIA` (motores, classe 54), `POT.NOM` (acoplamentos); muitos valores vazios.
- **Q13-14** script novo `QUERYSRS` (SR, app SR/READ, 18 parâmetros): datas
  obrigatórias salvo `ticketids`; filtros `ownergroup`, `owner`, `status`...;
  `include_history` (TKSTATUS pela SR dona) e `include_workorders` (OS com
  `origrecordid`, com autorização por site). SR sem site não volta (conferir).
  Na allowlist, receita (regras 14-16) e subagente regenerado. Q15-17 (manutenção
  externa, fornecedor na ordem de compra): 2º passo.
- Evals g06, g10, g13, g14 viraram chamadas esperadas; g15-17 continuam lacuna.
- **Não commitado** (decisão do usuário: instalar antes). Árvore com as mudanças acima.

**Roteiro dado para 2026-11-19 (cumprido em parte, ver acima):**
1. Usuário reinstala `QUERYWORKORDERS` (1 variável nova `laborcode`) e `QUERYASSETS`
   (4 variáveis `spec_*`) e instala `QUERYSRS` (18 variáveis, schema, MCP Tool).
   Roteiro: seção 2026-11-18 de cada `INSTALACAO.md`. Antes: idioma EN no usuário da
   chave (BMXAA10147E) e READ no app SR.
2. Reiniciar o Claude Code (carrega `script_querysrs` e as análises novas no servidor
   `analises`, que estava só com as 5 antigas).
3. Validar via MCP: `laborcode` com um código real de mão de obra (pegar no Maximo,
   aba Plans → Labor); spec com um motor de `POTENCIA` preenchida, pedindo em KW e
   em CV (mesmo motor nos dois); ~50 CV (45-55); SR de um mês (status e `ownergroup`
   em uso → quais status são "pendentes" para a pergunta 13) e uma SR com
   `include_history` e `include_workorders`; ver se há SR sem site.
4. Marcar os checklists dos READMEs, ajustar o que falhar, commitar código + docs.
5. Testar o subagente `analise-os` com as ferramentas novas (atraso, emitidas ×
   executadas, modalidade, cumprimento, SS, spec, laborcode).
6. Depois: manutenção externa (15-17) pela ordem de compra; busca de mão de obra por
   nome (se o gerente precisar); respostas pendentes do consultor (15-23, tolerância,
   período do cumprimento, origem das HH); evals com LLM real (conta sem crédito).

## 2026-11-18 (madrugada): cumprimento de preventivas

8ª análise (pedido do usuário, destravada pelas respostas do consultor). 501 testes,
Ruff limpo. **Validado com dados reais** (jan–mar/2026, 8268 OS em 37 s, depois de
o usuário voltar o idioma da chave para EN; `BMXAA10147E` antes). Cumprimento: jan
92,7% (quase tudo MS), fev 61,7%, mar 63,3%. Conferido no Maximo pelo `total`: mar
988 concluídas; ELETRICA 452 pendentes (14,6%).
**Levar ao consultor:** em mar/2026, 3043 preventivas fora da conta (APROG 2818),
contra 1562 dentro: a fórmula do guia esconde as não programadas. COMP e POSEXEC
(executadas) também ficam fora: contam como concluídas?
- `analysis/preventive_compliance.py`: OS dos tipos preventivos emitidas no mês
  (`reportdate`), `compliance_pct` = concluídas ÷ (concluídas + pendentes), status de
  hoje; outros status fora da conta (`excluded_by_status`). Por equipe, tipo ou
  modalidade. Config `[preventive_compliance] done_statuses` (Itambé CONCL, FECHAR) e
  `pending_statuses` (AGINSP, AGEXEC, EMAND); padrão = classes executed+closed / open.
- `fetch_preventive_work_orders` (filtro `worktype` = tipos preventivos). Ferramenta
  `analyze_preventive_compliance` (`month`, `months`, `group_by`) na receita; CLI
  `... analysis preventive-compliance`. Eval novo `i07`. 34 casos.
- Suposições nossas (no TOML): mês = abertura; base pelos tipos, não por `pmnum`.

## 2026-11-18 (fim da noite): respostas do consultor

Consultor respondeu 1 a 14 no doc ([[perguntas-consultor]], tabela "Respostas
recebidas"); 15 a 22 em aberto, mais tolerância (2), período do cumprimento (7) e
origem das HH (10). 491 testes. Commits `5777ec2` e `60d33d1`.
- Aplicado: `targstartdate` confirmado; modalidade = campo; medida principal de
  emitidas × executadas configurável (`[issued_executed] measure`, Itambé
  `pct_executed_now`, **suposição nossa**), sai em `rule.primary_measure` e a
  descrição da ferramenta manda começar por ela.
- **Base:** cópia de produção de ~abr/2026; dados depois disso são teste. MS em EMAND
  e PMs vencidas = processo antigo, que não fechava; processo novo entrando em produção.
- **Destravado:** cumprimento de preventivas (fórmula concluídas ÷ (concluídas +
  pendentes), pelos tipos preventivos, não por `pmnum`: suposição nossa).
- **Novos trabalhos:** designação (Q6) = mão de obra planejada (filtro WPLABOR no
  script); SS (Q13) = app SR padrão, `ownergroup`; fornecedor na ordem de compra;
  especificação (Q10) em CV ou kW conforme a classificação; "setor" (Q4) não existe.

## 2026-11-18 (fim da noite): modalidade e perguntas ao consultor

Pedido do usuário: itens 1 (pergunta 8) e 2 (lista do consultor). 489 testes, Ruff
limpo.
- **Modalidade (Q8):** `modality_field` opcional na config do cliente (Itambé:
  `modalidade`, validado na config), buscado em `fetch_issued_and_finished` e
  `group_by=modality` em `analyze_issued_vs_executed` (recusa se o cliente não tem o
  campo). CLI `--group-by modality`. Evals: `g08` sem `gap` (espera `group_by=modality`
  e aviso de OS sem modalidade). Dado real: campo vazio em 49% das OS de 12 meses
  (quase todas MS) e em 64% de out/2026; valores CORRET, PREVENT, ASSIST, IRO, SIG,
  PF1/2/3, PREDIT, BLOQ / DESBLOQ, ...-GRC, ISO...
- **Correção:** homologação tem volume alto de nov/2025 a mar/2026 (2 a 6 mil OS/mês);
  só mai–ago/2026 quase vazio (202 OS). Nota abaixo ("poucas OS antes de set") estava
  errada.
- **Perguntas ao consultor consolidadas** (22, priorizadas) em [[perguntas-consultor]]
  e num doc para enviar (claude.ai; respostas 1-14 vieram nele). Doc apagado depois;
  usuário não quis recriar (2026-11-18). Fonte única: [[perguntas-consultor]].

## 2026-11-18 (noite): OS emitidas × executadas

Pergunta 7 do [[guia-levantamento-fase1]] (pedido do usuário). 484 testes, Ruff limpo.
Commits `aee2375` e `06a43d7`. **Validado com dados reais** (set–nov 2026, 987 OS emitidas +
324 terminadas, 5 s); outubro conferido contra consulta direta: 546 emitidas, 5
canceladas, 411 abertas, 130 executadas (24,0%), 118 terminadas no próprio mês, fluxo
164 terminadas em outubro (46 emitidas em setembro).
- `analysis/issued_executed.py`, por mês calendário e por equipe (`crewid`) ou tipo
  de trabalho. **Duas leituras** (guia não diz qual): **coorte** (das emitidas no mês
  pelo `reportdate`, quantas executadas hoje e quantas com `actfinish` no próprio mês)
  e **fluxo** (terminadas no mês pelo `actfinish`, de qualquer mês de emissão, contra as
  emitidas; pode passar de 100%). Executada = classe executed ou closed hoje.
  Canceladas fora do percentual: **PREVCAN e CANCEL têm `actfinish`** (dado real), por
  isso a classe decide, não a data.
- Busca: `fetch_issued_and_finished` (2 buscas por site, `date_field` reportdate e
  actfinish). Ferramenta `analyze_issued_vs_executed` (`month` AAAA-MM, padrão mês
  anterior completo; `months` 1-12; `group_by` crew|worktype); mês corrente sai
  `partial`. CLI `... analysis issued-executed [--month] [--months] [--group-by]`.
  Subagente regerado. Evals: `g07` sem `gap`, caso novo `g07b`. 32 casos.
- Homologação: poucas OS antes de set/2026 (202 em jun–ago), então "emitidas antes"
  = 0 em setembro. Volume real ~500/mês (guia diz ~3000 em produção).
- **Levar ao consultor:** qual leitura o Power BI usa (coorte ou fluxo; mês de
  emissão)? 126 OS de outubro sem `crewid`, todas abertas (APROG/AGENV sem equipe
  ainda?): contam para qual equipe?

## 2026-11-18 (fim da tarde): análise de OS atrasadas

Pergunta 4 do [[guia-levantamento-fase1]] (pedido do usuário). 473 testes, Ruff limpo.
**Validado com dados reais** (2026-11-18; idioma do usuário da chave voltou a EN após
recusa `BMXAA10147E`, ver [[mas-mcp-server]]). 2336 OS nos 3 status, lidas em 8 s:
224 sem data, 62 no prazo, **2049 atrasadas (87,7%)**, 2031 além de 7 dias; mediana
288 dias, máximo 1331. EMAND = 2008; tipo MS = 1823; equipe ELETRICA = 1443. Conferido
à mão: OS 949366 (previsão 2023-03-28, 1331 d) e 1002188 (2024-01-18, 1035 d).
Campo: `targstartdate` preenchido em 90% (sem data 224); `schedstart` só em 42% (sem
data 1349, 973 atrasadas); `targcompdate` 386 sem data. Mantido `targstartdate`.
**Levar ao consultor:** 87,7% atrasadas, quase tudo MS em EMAND há meses: OS de MS
nunca fechadas na homologação ou processo real? (Pode inflar o indicador.)
- `analysis/overdue.py`: OS nos status da regra com data de previsão antes de hoje.
  Sem data não conta (contada à parte). Dá **as duas leituras do guia**: total
  atrasado (seção 7, sem tolerância) e `beyond_tolerance` (seção 4, 7 dias). Por faixa
  de dias de atraso, equipe (`crewid`), status, tipo, prioridade, site, top ativos e
  locations (cada um com atrasadas, além da tolerância, maior atraso), mais atrasadas.
- Busca pelo `reportdate` desde `history_start` (`fetch_overdue_candidates`), não pela
  data de previsão: assim as OS sem previsão aparecem na contagem.
- Config `[overdue]` no `itambe.toml`: `statuses` (AGINSP, AGEXEC, EMAND; padrão =
  todos os abertos), `date_field` (`targstartdate`, a confirmar), `tolerance_days` 7.
- Ferramenta `analyze_overdue_work_orders` (`tolerance_days`, `top`) na receita
  `analise-os`; descrição do backlog manda "atraso" para ela. CLI
  `... analysis overdue [--tolerance-days N]`. Subagente regerado.
- Evals: `g04` sem `gap` (espera a ferramenta e citar a tolerância) e caso novo `g04b`
  (sem tolerância → `tolerance_days=0`). 31 casos.
- "Setor" da pergunta 4 continua dúvida do consultor (sem campo).

## 2026-11-18: `tests/evals/`

Evals montados (pedido do usuário; item 4 da lista abaixo). 450 testes, Ruff limpo.
Commits `4a087ef` (código) e `0fb84ad` (docs); push pendente (usuário).
- Motor em `src/maximo_agents/evals/` (`cases.py`, `checks.py`, `runner.py`, CLI
  `uv run python -m maximo_agents.evals [--list] [--only ...] [--agent ...] [--today ...]`).
  Roda o grafo real (LLM do gateway + MCP), grava chamadas e resposta pelo `astream`
  com subgrafos (pega também as chamadas do especialista no roteador) e confere sem
  LLM-juiz: ferramenta e argumentos (com padrão da ferramenta), argumentos proibidos
  (`status=ACTIVE` no `QUERYPMS`), `no_tools`, especialista, regex na resposta e
  **números ancorados** (todo número da resposta tem que vir da pergunta, argumentos
  ou resultados; pega conta feita pelo LLM). Relatório JSON em `tests/evals/reports/`
  (no `.gitignore`).
- `tests/evals/cases.toml`: **30 casos**: p33-p40 de [[prompts-de-teste]], g01-g17 do
  [[guia-levantamento-fase1]] (9 com `gap` = sem ferramenta, esperado não inventar
  número) e r01-r05 do roteador. Sem números fixos (homologação muda).
- `default` nos schemas das análises (`days`, `top`, `repeat_days`): o LLM vê o padrão
  e o eval resolve argumento omitido.
- **1º run real (2026-11-18, tarde), bloqueado por crédito:** `ANTHROPIC_API_KEY`
  preenchida e autentica, mas a conta está **sem crédito** (400 `credit balance is too
  low`). Rodado com `LLM_PROVIDER=anthropic LLM_MODEL=claude-sonnet-5-5` por variável
  de ambiente (o `.env` ainda não tem essas linhas). MCP do Maximo ok
  (`check_connection`, 7 `script_*`). Achado e corrigido: `claude-sonnet-5-5` recusa
  `temperature` fixa; `llm_temperature` agora é opcional (`None` = não envia;
  `LLM_TEMPERATURE` no `.env` para fixar). 450 testes.
  **Próximo:** usuário comprar crédito, pôr `LLM_PROVIDER`/`LLM_MODEL` no `.env` e rodar
  `uv run python -m maximo_agents.evals --today <data>`.
- Pontos a calibrar no 1º run real: expectativas rígidas (g01 `due_from` = domingo;
  g05 `date_field=actfinish`) e falso alarme do `grounded_numbers` (limite de inteiros
  pequenos = 12).

## Onde paramos (fim de 2026-11-17)

Preventivas (MP) **funcionando via MCP e commitadas** (`f9e2391` código, `624b49d`
docs; push feito pelo usuário, `main` = `origin/main`). 416 testes, Ruff limpo.
Árvore limpa. Último passo: usuário escolher o próximo trabalho.

**Pendente:**
1. **Consultor (bloqueia cumprimento de preventivas):** por que OS preventivas vêm
   quase todas sem `pmnum`; 4138 PMs ativas vencidas (algumas 2007-2012): abandonadas,
   homologação velha ou geração fora do Maximo; regra `Mel/Imp/Imi` → `Prio` do
   checklist (inferida, ver abaixo); as 10 dúvidas do [[guia-levantamento-fase1]].
2. **Análise de cumprimento de preventivas** em `analysis/` (depois do item 1).
3. **Perguntas do guia ainda sem ferramenta:** ~~atraso (4)~~ (feito 2026-11-18, falta
   dado real), designação (6), ~~emitidas × executadas (7)~~ (feito 2026-11-18),
   filtro por spec (10), SS e manutenção externa (13-17; OS tem
   `fornecedor`).
4. ~~`tests/evals/` com as perguntas reais do guia~~ Feito em 2026-11-18 (falta rodar
   com LLM real).
5. Risco: LLM mandar `status=ACTIVE` no `QUERYPMS` (código do cliente é `ATIVO`).
6. Com a chave do Claude: rodar o grafo real (agente e roteador).

## 2026-11-17, noite: preventivas (MP)

Pedido do usuário após o guia (perguntas 1-3). 416 testes, Ruff limpo.
- `QUERYWORKORDERS`: filtro `pmnum` (variável nova, **17 parâmetros**) e campos
  `pmnum`, `pmduedate`, `jpnum`. Campo do cliente `modalidade` (OS e PM têm o
  atributo, visto no `apischema` MXAPIWO/MXAPIPM): lista curada `CLIENT_FIELDS`,
  conferida em execução no dicionário de dados (`getMaximoDD`); cliente sem o atributo
  recebe `unknown_field`; nunca no padrão. Extensão por cliente prevista em
  [[ferramentas-maximo]] ("só atributos padrão", salvo campo explicado pelo guia).
- `QUERYPMS` novo (15 parâmetros): cadastro de PM, status padrão ACTIVE
  (synonymdomain PMSTATUS), `due_from`/`due_to` opcionais e independentes sobre
  `coalesce(extdate, nextdate)`, `due_date` em cada item, site explícito, `text`,
  longdescription (máx 50). Fora: PMMETER, PMSEQUENCE, PMFORECAST, paradas de rota.
- Allowlist (`QUERY_PMS` nos agentes), receita regra 13 (PM × OS da PM; semana do
  cliente), contexto do cliente com `preventive_worktypes` (MPV, MPR, INSP, IL, MS) e
  `week_start` (domingo) em `itambe.toml`; subagente regenerado.
- Achado no `apischema`: OS tem `fornecedor` (próprio), útil para manutenção externa
  (perguntas 15-17); e `estlabhrs` para backlog em HH.
- **Teste via MCP (2026-11-17):** `QUERYPMS` **funcionando** (15 parâmetros; 7037 PMs
  ativas; `due_from`/`due_to`, só `due_to`, `assetnum` VAP0010 = 3 PMs, `location`,
  `modalidade` preenchida (ex.: `IRO`), `invalid_status` e `invalid_range` ok).
  `QUERYWORKORDERS` **funcionando via MCP** com 17 parâmetros (reteste 2026-11-17):
  `pmnum=MSA0_100` traz só a OS 1633892 (`pmduedate` 17/11, `jpnum` PTCTS7,
  `modalidade` PF); lista de PMs ok; PM inexistente = 0; sem datas = `required`;
  corretivas (CO/EM) com `pmnum` nulo.
- **Achado (dados):** OS preventivas recentes (MPV, INSP) quase todas **sem `pmnum`**,
  mesmo com `jpnum` (ex.: 4 de 5 MPV PTCTS7 de 17/11). Cumprimento de preventivas por
  PM × OS só cobre parte; perguntar ao consultor como essas OS nascem (rota, geração
  manual, app de checklist?).
- `QUERYPMS`: `status` explícito compara o código do cliente (Itambé: `ATIVO`), então
  `status=ACTIVE` retorna 0; o padrão (sem `status`) usa o valor interno e funciona.
  Mesmo comportamento das outras ferramentas; risco de o LLM mandar `ACTIVE`.
- **Achado (dados):** 4138 das 7037 PMs ativas com vencimento ≤ ontem, várias com
  `nextdate` de 2007-2012 (ex.: MSFAB_20 com `lastcompdate` 2025 e `nextdate` 2012);
  nenhuma vence na semana 16-22/11. Perguntar ao consultor: homologação desatualizada,
  PMs abandonadas ativas ou geração fora do Maximo? "MPs vencidas" fica inútil sem isso.

## 2026-11-17, noite: guia de levantamento recebido

Guia da Fase 1 preenchido pelo cliente ([[guia-levantamento-fase1]]). 17 perguntas:
5 e 9 já cobertas; 11-12 parciais; faltam preventivas (1-3: `QUERYPMS` + `pmnum`),
atraso (4), designação (6), emitidas × executadas (7), modalidade (8, campo
`MODALIDADE`), filtro por spec (10) e SS / manutenção externa (13-17). Fecha a escala
de prioridade (1 Urgente 1 d ... 4 Baixo 30 d). Abre 10 dúvidas (backlog com CONCL
"Sim", tolerância de atraso, campo do início previsto, fórmula do cumprimento,
tipos CO/MS/MP fora da tabela...). Próximo: decidir ordem com o usuário.

## 2026-11-17, tarde: descrição longa da OS no `QUERYWORKORDERS`

Pedido do usuário: o script de OS também trazer a long description. Feito no código
(sem commit ainda): campo `description_longdescription` aceito em `fields` (fora do
padrão), `page_size` máx 50 com ele (padrão cai para 50), mesmo padrão do
`QUERYJOBPLANS`. Sem variável nova e sem mudança no `response_schema.json` (items é
objeto genérico): reinstalar só o código (`INSTALACAO.md`, seção 2026-11-17).
Allowlist (`fields`, `page_size`), teste `test_long_description_caps_page`, README.
389 testes, Ruff limpo. **Instalado e funcionando via MCP** (2026-11-17, após
BMXAA10147E: usuário da chave voltou para PT de novo, trocado para EN): CO de 1 ano
= 812 OS, página padrão 50; OS sem texto → `null`; busca por `wonums` ok;
`page_size=51` → `out_of_range`; sem o campo, 500 aceito.

Achado nos dados: a descrição longa das OS de checklist (`NÃO CONFORME: ...`) traz as
respostas do inspetor em formato fixo: `[EQUIPE=...]`, melhoria, impacto na parada,
iminente e `| Mel=SIM/NAO Imp=SIM/NAO Imi=SIM/NAO Prio=1..4`. Parece ser a regra da
**escala de prioridade** (pendente com o consultor): Imp+Imi = 1, Imp sem Imi = 2,
sem impacto = 3, melhoria = 4 (inferido das amostras, confirmar). Há resposta fora
do padrão (1631537: `IMINENTE...=Elétrica`). As OS "FOLLOW UP WORK ORDER FOR
INSPECTION" e "... = SIM" vêm sem descrição longa.

## 2026-11-17, manhã: `specs_truncated` resolvido

Retestado via MCP com MCA6477 (motor SIEMENS 1LA9083-4HB90, 23 specs, location
`N1M09M1`): `"specs_truncated": false` agora chega. Recolar o `response_schema.json`
na MCP Tool resolveu; confirma que o MCP só repassa chaves declaradas no schema
([[mas-mcp-server]]). Pendência 1 abaixo fechada; 2 (troca da chave) segue aberta.

## 2026-11-16, tarde: `include_specs` no `QUERYASSETS` (dados de placa)

Pedido da Itambé: dados de placa do motor (ficha técnica, ASSETSPEC). Feito e com push:
- `7eff378`: parâmetro `include_specs` (Y/N, padrão N; 14 parâmetros). Cada ativo
  traz `specs` (`attribute`, `description`, `section`, `value`, `unit`; `value` null se
  vazio); `assetuid` volta junto; página até 50; até 3000 specs por chamada, acima
  disso `specs_truncated` = true. Allowlist, testes, README e INSTALACAO.
- `46ba17c`: `specs_truncated` declarado no `response_schema.json` (+ teste).

**Validado via MCP (2026-11-16):** MCA0957 → 24 specs (BROWN BOVERI, RSOM 630 HA6,
2380 CV, 6600 V, rolamentos), unidades e nulos certos; página de 50 ativos ok (resposta
rápida, tempo não medido); `page_size=51` → `out_of_range`; sem `include_specs` não vem
`assetuid` nem `specs` (página 100).

**Onde paramos / pendente:**
1. ~~**`specs_truncated` não chega pelo MCP**~~ Resolvido em 2026-11-17 (schema
   recolado). Histórico: (ausente nas respostas com `include_specs=Y`).
   O script instalado emite o campo (já em `7eff378`); o MCP parece montar a resposta
   pelo response schema instalado e descartar chave não declarada. Hipótese: schema da
   MCP Tool QUERYASSETS no Maximo ainda é o anterior a `46ba17c`. **Ação do usuário:**
   colar o `response_schema.json` atual na ferramenta e retestar (esperado
   `"specs_truncated": false`). Se já colado: log do MCP/Manage de uma chamada
   `script_queryassets` (com `apikey` apagada) para ver se o campo sai do Maximo.
   Não dá para conferir pelo `apischema` (ver [[mas-mcp-server]]).
2. **Trocar a chave de API**: apareceu de novo em log do MCP colado na conversa
   (2026-11-16). Recomendado gerar nova, revogar e atualizar `.env`; usuário não
   confirmou.
3. Usuário da chave voltou para PT (BMXAA10147E) no meio dos testes; corrigido para EN.
4. Checklist do README do QUERYASSETS: marcados os 2 itens de `include_specs`;
   `specs_truncated` via MCP marcado em 2026-11-17.

## Hoje (2026-11-16): `crewid` no `QUERYWORKORDERS` (feedback da Itambé)

Cliente, testando o MCP direto no claude.ai, pediu OS das equipes ELETRICA, INSTRUM e
PCM-ELE: a equipe na Itambé fica em **`WORKORDER.crewid`**, não em `persongroup`
(vazio). A consulta recusou `crewid` ("campo desconhecido"). Feito no repo:
- `crewid` em `FIELD_TYPES`, no padrão de `fields` e como filtro de lista
  (`LIST_FILTERS`, até 20 valores, bind); 16 parâmetros.
- Allowlist com `crewid`; `persongroup` descrito como grupo de trabalho.
- Teste `test_crewid_filter_and_field` (374 testes). `README.md` e `INSTALACAO.md`.

**Validado via MCP em 2026-11-16** (reinstalado em homologação; antes, usuário da chave
tinha voltado para PT, BMXAA10147E, e a variável só apareceu no pod depois do reload).
FABRICA, 01/08-16/11/2026: 3 equipes = 188 OS (ELETRICA 142, INSTRUM 32, PCM-ELE 14);
minúsculo igual; inexistente = 0; 21 valores = `too_many_values`; com
`text=LUBRIFICAÇÃO` = 9. Cliente pode refazer a pergunta (status "em aberto" da Itambé
ainda com o consultor). 

**Backlog por equipe (feito, 2026-11-16):** `crew_field` por cliente em
`analysis/clients/*.toml` (`persongroup` padrão ou `crewid`; Itambé `crewid`). Relatório
com `crew_field` e `by_crew` (era `by_persongroup`); texto "Equipe (crewid)". Real:
7.045 abertas, equipes somam 7.045 (ELETRICA 2.348, LUBRIFIC 1.135, CLINQUER 997,
CIMENTO 863, OFICINA 627, INSTRUM 363, vazio 218...). Existe equipe **LUBRIFIC**:
perguntar ao cliente se a pergunta de lubrificação deveria incluí-la. 376 testes.
**Aberto:** `QUERYWOSTATUS` e `QUERYMATUSAGE` só filtram `persongroup` (sem `crewid`).

## Pendente de desenvolvimento (levantamento de 2026-11-10)

5 análises e agente `analise-os` prontos (commits `19e8ec2`, `8761e50`, com push).

**Sem dependência (dá para fazer já):**
1. `tests/evals/` com as perguntas 33-40 de [[prompts-de-teste]] (ferramenta e
   período certos, números da ferramenta, recusas 36-38). Roda sem chave.
2. CLI `call_tool` no repo (sondas do scratchpad somem a cada sessão).
3. ~~Assistente Geral (roteador)~~: feito em 2026-11-13 ([[assistente-geral-roteador]]),
   testado com modelo falso e simulado no Claude Code (9 perguntas, números batem); falta rodar com LLM real.
4. Plataforma SaaS: `api/`, `auth/`, `audit/` só com `__init__.py`.
   - `auth/`: convite, Argon2id, MFA TOTP, sessão no servidor (cookie
     HttpOnly/Secure/SameSite), limite de tentativas.
   - Multi-tenant: tenant da sessão, isolamento por cliente.
   - Cofre: chave do Maximo por gerente, ligada ao login
     ([[chave-api-por-usuario]]).
   - `api/` + portal web: chat do gerente com o agente.
   - `audit/`: quem perguntou o quê, ferramentas chamadas, sem chaves.

**Bloqueado:**
- Usuário: chave do Claude (grafo real, evals, regra 9); chave de gerente no lugar
  da MAXADMIN (antes, mitigar `apikey` no log do MCP Server); Log Level ERROR nos
  scripts.
- Consultor: escala de prioridade; significado de tipos e status; `actstart` e
  horas apontadas no MTTR; guia da Fase 1 (perguntas reais, novos scripts, evals).

**Recomendação dada:** evals (1) primeiro (usuário preferiu o roteador em 2026-11-13); depois plataforma (4) começando por
`auth/` + multi-tenant. Usuário ainda não escolheu.

## Hoje (2026-11-10): 5ª análise, MTBF e MTTR

**Decisão do usuário:** duas bases, separadas, nunca misturadas; reparo pela OS =
`actstart` → `actfinish`.

- `analysis/reliability.py`:
  - **Base OS corretivas:** falha = OS CO/EM pelo reportdate, canceladas fora.
    Por ativo e por location: MTBF em dias (dias do período / falhas, tempo de
    calendário), MTTR em horas (média de actstart→actfinish, só OS com as duas
    datas). Dois rankings: por falhas e por horas de reparo. O relatório conta as
    OS sem datas e as com fim antes do início.
  - **Base paradas (ASSETSTATUS):** parada = queda até o retorno seguinte, pelas
    datas; o `downtime` gravado vai à parte. Pares repetidos contam uma vez. A
    parada é cortada no período. MTTR = média das paradas começadas e terminadas
    no período. MTBF = (horas do período − horas paradas) / paradas. Também dá a
    disponibilidade e quem está parado no fim.
  - MTBF e disponibilidade só por objeto. Não há valor da frota: falta a lista de
    todos os ativos.
- `fetch.fetch_downtime_histories`: busca as mudanças no período e depois o
  histórico completo por `assetnums`, em lotes de 50 por site, para pegar a queda
  anterior ao período. Limitação: ativo parado o período todo, sem mudança no
  período, não aparece.
- `fetch_corrective_work_orders`: ganhou `actstart` e filtros `assetnums` e
  `locations`.
- CLI: `uv run python -m maximo_agents.analysis reliability [--days 365]
  [--asset X] [--location Y]`.
- Ferramenta `analyze_reliability` na receita `analise-os`. Subagente gerado de
  novo.
- Pergunta 37 de [[prompts-de-teste]] agora tem análise. 367 testes, Ruff limpo.
- **Validado com dados reais** (idioma da chave corrigido para EN pelo usuário):
  - 1 ano (2025-11-11 a 2026-11-10): 907 corretivas em 3 s, igual à reincidência
    (156 sem ativo). 794 com tempo de reparo e 113 sem as datas.
  - MTTR geral: média 21,4 h, mediana 1,03 h, p90 8,45 h.
  - MOI0001 conferido à mão nas 22 OS: MTBF 16,6 d, MTTR 1,25 h, mediana 1,0 h.
  - Base de paradas: 0 no último ano. Em 2023, ACI1020 com 1 parada de 0,67 h
    (código PCE), igual ao `downtime` gravado; 8 linhas repetidas removidas.
- **Achado:** na Itambé o `actstart` fica quase igual ao `reportdate` e algumas
  OS fecham semanas depois. Ex.: OS 1567877 (BMB0364, "FABRICAR TUBULAÇÃO"):
  818 h de relógio, 2 h de mão de obra apontada. Isso puxa a média para cima. A
  descrição da ferramenta manda dar a mediana junto. **Perguntar ao consultor:**
  o `actstart` é preenchido sozinho na abertura? O reparo deve ser medido pelas
  horas apontadas?
- Pergunta 37 testada no subagente após reiniciar (2026-11-10): números iguais à
  conferência manual (22 CO, MTBF 16,6 d, MTTR média 1,25 h, mediana 1,0 h, p90
  1,95 h). Sem paradas → disse que o site pode não registrar, não que o ativo nunca
  parou. Hipótese (sem corretiva de abril a novembro/2026) marcada como hipótese.
  367 testes ok.

## Fim do dia (2026-11-06)

**Onde paramos:** agente `analise-os` estável nas perguntas 33-40 de
[[prompts-de-teste]] no subagente do Claude Code. Regras 1-12 na receita; 10-12
retestadas (35 e 40) com números iguais à CLI. Último commit `1d7deac`, com push
(usuário). `main` sincronizada, árvore limpa. 355 testes.

**Próximo passo sugerido (não iniciado):** montar `tests/evals/` com as perguntas
33-40 e as respostas esperadas de [[prompts-de-teste]]: ferramenta e período certos,
números vindos da ferramenta, recusas nas 36-38. Pronto para rodar no grafo quando
houver chave; perguntas reais da Itambé entram depois. Usuário ainda não confirmou.

**Pendente com o usuário:**
- Chave do Claude (rodar o grafo real, evals, validar regra 9 de não falar de
  implementação interna, que o subagente não testa por herdar `CLAUDE.md`).
- Log Level ERROR nos scripts no Maximo.
- Chave de gerente no lugar da MAXADMIN (e mitigação do log da `apikey`).

**Pendente com o consultor funcional:**
- Escala de prioridade (backlog dizer o que é "crítico").
- Significado dos tipos de trabalho (`MP`, `MS`, `MPR`, `FAB`) e dos status (ex.:
  EMAND, AGINSP, AGEXEC) para o contexto do cliente.
- Guia de levantamento da Fase 1 (perguntas reais → novos scripts e evals).

**Ideia em aberto:** 5ª análise MTBF/MTTR (pergunta 37 hoje recusa); homologação
quase sem dados de parada.

## Onde paramos (2026-11-06, agente)

- **1º agente (Análise de OS) começado sem chave de API** (pergunta do usuário):
  ver [[agente-sem-chave-de-api]]. `agents/tools.py` (4 análises como ferramentas
  `analyze_*` + `script_*` com `clean_arguments`), `agents/recipes.py` (receita
  `analise-os`, contexto do cliente do TOML), `agents/graph.py` (LangGraph 1.2,
  5 rodadas), `agents/mcp_server.py` (servidor local `analises` em `.mcp.json`),
  `agents/claude_agent.py` (gera `.claude/agents/analise-os.md`). 355 testes.
  Teste real do servidor por stdio OK (0,6 s).
- **Teste com perguntas de gerente feito (2026-11-06):** 6 perguntas no subagente
  `analise-os` (backlog, reincidência, material, pedido de escrita, MTBF, prompt
  injection). Números conferidos contra a CLI: todos batem; recusas certas. Ver
  [[agente-sem-chave-de-api]] e perguntas 33-38 em [[prompts-de-teste]].
- **Próximo:** ajustes do teste: escala de prioridade, significado de EMAND e dos
  tipos de trabalho (`MP`, `MS`, `MPR`, `FAB`) no contexto do cliente (confirmar com o
  consultor). Moeda (`currency = "BRL"`) no contexto feita em 2026-11-06. Status × idade no backlog
  feito (`by_status[status].by_age_days`; AAPROV > 365 d = 37). Regras na receita (não falar de implementação interna; tratar por
  "você") feitas; a de implementação interna só valida no grafo (o subagente herda
  `CLAUDE.md`). Regras 10 a 12 (medida pelo nome, sem deduzir códigos, sem causa
  nem comparação sem dado) feitas e retestadas em 2026-11-06 (perguntas 35 e 40
  ok). Chave do Claude ainda a confirmar (agente real no
  grafo, evals).
- **Reteste (2026-11-06):** backlog, status × idade (pergunta 39) e injection:
  números batem com CLI e Maximo; injection sem detalhe interno. 2 desvios
  ("média (mediana)"; máximo de dias no status atribuído a uma OS) corrigidos pela
  regra 10 da receita. Ver [[agente-sem-chave-de-api]].
- **Reteste da regra 10 (2026-11-06):** perguntas 33, 39 e 40 (nova, lead time em
  90 dias). Números iguais à CLI; mediana chamada de mediana; mediana/máximo de grupo
  não atribuídos a OS. Desvio novo: tipo `MP` chamado de "melhoria" (pelas
  descrições) → **regra 11** (não deduzir significado de código que o contexto do
  cliente não explica), ainda sem reteste. Significado dos status (ex.: EMAND = em
  andamento) ainda fora do contexto do cliente.
- **Reteste da regra 12 (2026-11-06):** perguntas 35 e 40, números iguais à CLI.
  Sem "parada programada" nem comparação de cabeça; hipóteses (baixa concentrada
  em 09/10; sem consumo de jul. a nov./2026) marcadas como hipótese. Regras 10 a 12
  ok. Ver [[agente-sem-chave-de-api]].

## Antes: análises (2026-11-04 a 2026-11-06)

- **Decisão do usuário: antes dos agentes, scripts de análise (`analysis/`).** Primeira
  análise escolhida: **backlog de OS** (abertas por idade, status, tipo, prioridade,
  equipe, ativo/location). Outras opções oferecidas e não escolhidas ainda: tempo em
  status, reincidência de corretivas, consumo/custo de material.
- **Arquitetura proposta para `analysis/`** (sem objeção do usuário): dados pelo MCP
  com as ferramentas atuais (todas as páginas, com limite), contas em pandas
  (funções puras, testadas com dados sintéticos), CLI
  `uv run python -m maximo_agents.analysis ...` para o usuário conferir números contra
  o Maximo; depois o agente chama as mesmas funções. Nada escrito ainda.
- **Sondagem (18152 OS, `reportdate` 2025-11-05 a 2026-11-04):** status próprios da
  Itambé (ver [[itambe-cimentos]]). Script devolve o valor externo, então
  "aberta/fechada/cancelada" vira **configuração por cliente** no repo.
  **Classificação decidida (2026-11-06):** pelo valor interno do domínio SYNONYM
  (padrão do Maximo) com exceções por cliente; Itambé: POSEXEC como classe própria
  "executada" (fora do backlog aberto), PREVCAN como cancelada. Tabela em
  [[itambe-cimentos]]. Falta só o valor interno do APROG (aberta de qualquer jeito).
  Worktypes com hipóteses pelas descrições (`MS` parece ter virado `MPV`); confirmar
  com o consultor.
- **Backlog de OS feito (2026-11-06)**, branch `feat/analysis-backlog`, 307 testes:
  `analysis/config.py` + `clients/itambe.toml` (status → classe pelo valor interno,
  sites, `history_start` 2006-01-01), `analysis/fetch.py` (janelas de 366 dias, todas
  as páginas, limite 50 mil, só ferramentas da allowlist), `analysis/backlog.py`
  (pandas: idade pelo `reportdate`, decisão do usuário; dias no status pelo
  `statusdate`; por status, tipo, prioridade, equipe, site, location; 10 mais antigas),
  `mcp/session.py` (sessão MCP reutilizável), CLI `uv run python -m
  maximo_agents.analysis backlog [--as-of] [--since] [--json]`. 27 s na homologação.
- **Números da homologação (2026-11-06):** **6989 abertas** (mediana 232 dias):
  0-30 d 328, 31-90 d 264, 91-180 d 67, **181-365 d 5610**, >365 d 720. APROG 4271,
  EMAND 2282, AAPROV 239. Tipo **MS 5799** (lote de preventivas de rotina geradas
  ~mar/2026 e não executadas?), sem tipo 384, MPV 318. **`persongroup` vazio em
  todas** (Itambé não usa equipe na OS). Prioridade vazia 2730. FABRICA 6867,
  MINERACAO 122. Mais antigas: testes de interface de 2009 em AAPROV.
- **POSEXEC = acúmulo histórico:** **109420 OS** desde 2007, 4 a 8 mil por ano
  (~22% das OS); 106894 com mais de 1 ano. Executadas só **contadas** por faixa de
  idade (total do script), sem baixar as OS.
- **Usuário (2026-11-06):** POSEXEC **não** é fim de processo; as OS do backlog da
  homologação são lixo do processo antigo da Itambé, que não fechava as OS.
  **Homologação é ambiente só de testes e desenvolvimento:** os números servem para
  validar o código, não descrevem o backlog real (só em produção). **Sem data de
  corte** do processo novo (usuário não sabe e não precisa definir).
- **Reincidência de corretivas feita (2026-11-06)**, branch
  `feat/analysis-recurrence`, 313 testes: `analysis/recurrence.py` (canceladas fora;
  por ativo e por location, chave site + código; falhas, reincidências em até 30
  dias, intervalo mediano, última OS; por tipo, status e mês), `corrective_worktypes`
  no TOML (Itambé: CO, EM), `fetch_corrective_work_orders`, CLI `uv run python -m
  maximo_agents.analysis recurrence [--days 365] [--repeat-days 30] [--top 20]`. 2 s.
- **Homologação (2025-11-07 a 2026-11-06):** 964 corretivas (CO 931, EM 33); 165 sem
  ativo, 1 sem location; buraco abr-jun/2026. 358 ativos com corretiva, 144 com 2+,
  355 reincidências. Top: MOI0001 22 (mediana 5,2 d), BMB0126 18, CTS0032 16,
  FOR0001 16. Achado: muitas CO são "INSPEÇÃO ." e itens de checklist ("HÁ
  VAZAMENTO...? = SIM", "NÃO CONFORME:") ou testes ("TESTE EM"); várias OS no mesmo
  instante (mediana 0 d). Em produção, conferir se CO = falha real.
- **Tempo em status feito (2026-11-06)**, branch `feat/analysis-status-time`, 318
  testes: `analysis/status_time.py`. Coorte = OS cuja **1ª conclusão** (status da
  classe closed) caiu no período; histórico **completo** de cada uma por `wonums`
  (lotes de 50 por site, sem censura de início). Vida da OS = 1ª mudança registrada
  até a 1ª conclusão (fechar depois de concluir não conta). Relatório: lead time
  (mediana, p90, média), dias por classe e por status (% do tempo total, mediana,
  p90, máx), transições, OS mais demoradas com o caminho, quem concluiu, por mês.
  `fetch_completed_histories` + `fetch_all_pages` (paginação comum). CLI `uv run
  python -m maximo_agents.analysis status-time [--days 90] [--worktype CO,EM]
  [--top 20]`.
- **Homologação:** 90 dias → 230 OS, 873 mudanças, 4 s (fechamento em massa
  MAXADMIN em 09/10, ciclos de horas: dado de teste). 365 dias → 13608 OS, 41078
  mudanças, **155 s**; lead time mediana 35,9 d, p90 280 d; EMAND 47% do tempo, APROG
  32%, POSEXEC 12%. Status `AMATER` (fora do domínio atual) = aguardando material
  antigo, confirmado pelo usuário; configurado como aberto (ver [[itambe-cimentos]]).
  Perto do limite de 50 mil registros com 1 ano; períodos maiores pedem
  `--max-records`.
- **Consumo de material feito (2026-11-06)**, branch `feat/analysis-material`, 324
  testes: `analysis/material.py`. Transações do `QUERYMATUSAGE` no período
  (`actualdate`, sites do cliente, com ou sem OS) + OS delas pelo `QUERYWORKORDERS`
  por `wonums` (tipo, ativo, location, descrição; lotes de 50 por site,
  `wonum_batches` comum). Custo líquido = soma(`linecost`), devolução pelo sinal da
  quantidade (não pelo rótulo do `issuetype`, que é PT). Ativo/location da transação
  ou, se vazio, da OS. Relatório: totais, por tipo da OS (`(sem OS)`, `(OS não
  encontrada)` = tarefa), almoxarifado, mês, Pareto 80%, itens, ativos, locations
  (com item de maior custo) e OS. CLI `uv run python -m maximo_agents.analysis
  material [--days 365] [--top 20]`. **18 s** em 1 ano. Números em [[itambe-cimentos]].
- **As 4 análises planejadas estão feitas.** Próximo: primeiro agente.
- **Lentidão do `QUERYWORKORDERS`: encerrada, não é problema** (usuário, 2026-11-06):
  são alguns segundos por página e não afetam o funcionamento. Histórico: 1 ano pelo
  MCP levou 202 s (37 páginas de 500, ~5,5 s cada). Script passou a pôr os sites
  autorizados explícitos (`siteid in (...)`, como no `QUERYWOSTATUS`), recolado no
  Maximo. Medição 2026-11-06 (pág. 1 de 500): sem `siteid` (MAXADMIN, todos os
  sites) ~4 s; `FABRICA,MINERACAO` ~1,5 s; os mesmos 2 + 18 sites falsos ~4 s. Lista
  longa faz o banco largar o índice; gerente com 1 a 3 sites deve ficar perto de 1,5 s
  (medir quando houver chave de gerente). Sem índice novo no banco.
- **Itambé tem 2 sites com OS:** `FABRICA` (17418 OS no ano) e **`MINERACAO`** (734).
  `siteid=FABRICA` sozinho perde 4% das OS: em `analysis/`, não passar só FABRICA.
  Backlog segue buscando só status abertos, por janelas de 366 dias.
- Sondas no scratchpad (`call_tool.py`, `probe_status.py`) somem com a sessão; reforça
  o CLI `call_tool` no repo.

### Antes, no mesmo dia: gateway de LLM

- **Gateway de LLM decidido e feito** (usuário: LangChain como gateway). Commit
  `0cc4b0f` na `main`: `llm/gateway.py` (`create_chat_model`, provedores
  `anthropic`/`ollama` por `LLM_PROVIDER`/`LLM_MODEL`, erro sem segredo), campos `llm_*`
  no `Settings`, `.env.example`. Dependências `langchain-core`, `langchain-anthropic`,
  `langchain-ollama`. 268 testes.
- **Chave do Claude:** usuário vai confirmar. Máquina de dev sem Ollama e sem GPU
  (Ollama em CPU só para montar código, não para avaliar qualidade).
- Agente (LangGraph, cliente MCP + allowlist, 5 voltas, testes com
  `GenericFakeChatModel`) fica **depois** das análises (decisão do usuário).

### Antes, no mesmo dia: material

- **Material em 2 scripts** (commit `4bc978a` na `main`):
  - `QUERYMATUSAGE` (MATUSETRANS) **funcionando via MCP**: 5241 transações em 366
    dias, 0,4 s; `issuetype`, `wonums` (ligação por `wogroup`), `worktype`, todos os
    campos e erros conferidos. Achado: `linecost` tem sinal oposto ao de `quantity`
    (allowlist, README, schema e comentário corrigidos; **usuário recolar script e
    schema** para ficarem iguais ao repo, sem urgência).
  - `QUERYWOMATERIALS` (WPMATERIAL + saldo INVBALANCES) instalado; erros/limites ok,
    mas **WPMATERIAL vazio em homologação**: dados, `taskid`, saldo e campos não
    validados. Validar quando houver material planejado (produção ou OS de teste).
    Description corrigida pelo usuário (tinha "materails").
  - 255 testes. Cliente de teste avulso refeito no scratchpad (`call_tool.py`).
- **Itambé não planeja material no Maximo** (usuário): `QUERYWOMATERIALS` fora dos
  agentes (`DORMANT_TOOLS`; decisão do usuário), fica no repo para outros clientes.
  MCP Tool desativada no Maximo da Itambé pelo usuário. 256 testes.

### Antes, no mesmo dia: QUERYASSETDOWNTIME

- **`QUERYASSETDOWNTIME` funcionando via MCP** (commit `34fe200` na `main`, push
  pendente). ASSETSTATUS: uma linha por queda/retorno do ativo; datas em
  `changedate` (máx 366 dias) ou `assetnums`/`wonums`; `event=down|up` (SQL fixo);
  READ em ASSET; site explícito. 194 testes. Colunas do `apischema`
  (`MXAPIASSETSTATUS`). Regra confirmada: queda `isrunning` falso e `downtime` 0;
  retorno `isrunning` verdadeiro com as horas. Cerca de 2 s em 366 dias.
- **Dados de parada na Itambé (homologação):** quase nada (~120 linhas; 4 em 2025,
  0 em 2026). `downtime` gravado nem sempre bate com as datas (MCC2213: 2h56 → 2.0);
  pares repetidos (ACI1020, 5 iguais); linha de cadastro sem queda. Deduplicar no
  `analysis/`. **Perguntar ao consultor** se registram paradas em produção antes de
  prometer MTTR/disponibilidade.
- **Pendente do usuário no Maximo:** Description do `QUERYASSETDOWNTIME` com
  `YYYY-NN-DD` (corrigir para `YYYY-MM-DD`); Log Level ERROR nos scripts.
- **Próximo passo:** usuário decide. Opções: `QUERYWOMATERIALS`, CLI `call_tool` no
  repo, primeiras análises em `analysis/` (tempo em status, horas paradas), gateway
  de LLM (aguarda decisão).

### Antes, no mesmo dia: QUERYWOSTATUS

- **`QUERYWOSTATUS` funcionando via MCP** (`feat/querywostatus` integrada na `main`
  por fast-forward, branch apagada; push feito, `2a9dd24`). Decisão do usuário: histórico de status em 2 scripts novos
  (`QUERYWOSTATUS` agora, `QUERYASSETDOWNTIME` depois), não opção das atuais.
  Uma linha por mudança (WOSTATUS); datas em `changedate` (máx 366 dias) ou
  `wonums`; filtros da OS por subconsulta. 163 testes. Detalhes em
  `maximo_scripts/querywostatus/README.md`.
- **Lição de desempenho:** índice por data da WOSTATUS é `SITEID, CHANGEDATE,
  WONUM`; sem site na consulta o banco varria a tabela (outubro: 196 s). Script
  agora lê os sites autorizados e põe `siteid in (...)` explícito: 4 s no mês, 4 s em
  366 dias (50204 mudanças). Conferir índices antes de cada script de movimento
  (ver [[automation-scripts-como-ferramentas]]).
- WOSTATUS não tem estrutura de objeto no `apischema` (HTTP 500 `mosInfo`); colunas
  confirmadas na 1ª chamada. ASSETSTATUS tem (MXAPIASSETSTATUS).
- Cliente de teste avulso refeito no scratchpad (`call_tool.py`); some com a sessão.
  Reforça o item "CLI `call_tool`" de "Falta".
- Achado: `QUERYWORKORDERS` dá 0 OS em 1 a 5/set/2026 (homologação); conferir se é
  buraco de dados.
- Description do `QUERYWOSTATUS` corrigida depois (MCP mostra o texto certo).

### Antes, no mesmo dia

- **Ligação plano–ativo respondida:** Itambé liga plano à **location**, não ao
  ativo (usuário). `QUERYJOBPLANS` com `location=L3T05M1` → 8 planos; `assetnum` dos
  3 ativos dela → 0. Filtro `location` validado; `assetnum` usa a mesma subconsulta
  (só muda a coluna), sem caso positivo na Itambé. Descrição do `assetnum` na
  allowlist ganhou dica: se vier vazio, buscar a location do ativo com
  `script_queryassets` e filtrar por location. 134 testes. Commit na `main`.
- **Pendente:** Title das MCP Tools `QUERYASSETS` e `QUERYJOBPLANS` com `u200b`
  (cosmético); Log Level do `QUERYJOBPLANS` e do `QUERYWORKORDERS` para ERROR.
- **Perguntar ao consultor:** códigos na descrição longa dos planos (ex.: `PS1486`).
- **Próximo passo:** usuário decide. Opções: CLI `call_tool` no repo; histórico de
  status (WOSTATUS/ASSETSTATUS); `QUERYWOMATERIALS`; gateway de LLM em espera.
- MCP do `.mcp.json` não conectou de novo (Claude Code aberto sem as variáveis);
  testes pelo conector `maximo` do claude.ai.

## Antes (2026-11-03)

- **`QUERYJOBPLANS` funcionando via MCP** em homologação (`feat/queryjobplans`
  integrada na `main`, com push; branch apagada). 2025 planos ACTIVE (Itambé
  grava o sinônimo ATIVO), 2102 com `status=ALL`, 203 sem site (nível sistema),
  tarefas, texto longo, filtros e erros ok. 1ª instalação: `include_tasks` dava
  NullPointerException (JOBTASK sem JOBPLAN dono); corrigido lendo as tarefas por
  relação temporária do plano. 134 testes. Detalhes em
  `maximo_scripts/queryjobplans/README.md` e [[ferramentas-maximo]].
- **Pendente:** ativo com plano ligado (JPASSETSPLINK) para validar `assetnum`, ou
  confirmar se a Itambé liga plano a ativo só pela PM; Title das MCP Tools
  `QUERYASSETS` e `QUERYJOBPLANS` com `u200b` (cosmético, redigitar); Log Level do
  `QUERYJOBPLANS` e do `QUERYWORKORDERS` de volta para ERROR.
- **Perguntar ao consultor:** o que são os códigos na descrição longa dos planos
  (ex.: `PS1486`; talvez procedimento de segurança) e se plano é ligado a ativo
  pela aba Job Plan do ativo ou só pela PM.
- Cliente avulso de teste ficou no scratchpad da sessão (`call_tool.py`: lista
  ferramentas, confere `u200b` e chama as da allowlist via `clean_arguments`);
  **some com a sessão**. Vale virar o CLI `call_tool` de "Falta" (item 4).
- **Próximo passo:** usuário decide ao retomar. Opções: CLI `call_tool` no repo;
  histórico de status (WOSTATUS/ASSETSTATUS); `QUERYWOMATERIALS` (ler filhos pelo
  dono, lição do JOBTASK); gateway de LLM segue em espera.

## Antes (2026-10-30)

- **Roteiro de testes:** 32 prompts de OS e ativos em [[prompts-de-teste]] para o
  usuário testar no Claude Code; semente de `tests/evals/`.
- **`.mcp.json` não conectou** nesta sessão (`'url' is not a valid URL`): Claude
  Code aberto sem `MAXIMO_MCP_URL`/`MAXIMO_API_KEY` no ambiente. Abrir por
  `scripts/claude-maximo.ps1`. Conector `maximo` do claude.ai seguiu ativo
  (`script_queryworkorders`, `script_queryassets`).
- Push da `main` feito (sincronizada com `origin/main`).
- `virtualenv` 21.15.1 no `uv.lock` (alerta do Dependabot); commit na `main`.
- **`QUERYFAILUREREPORTS` cancelado:** Itambé não usa classe de falha (consultor
  funcional). Ver [[ferramentas-maximo]].
- **`text` no `QUERYWORKORDERS` funcionando via MCP** (bloco comum, 15 parâmetros,
  sem `u200b`). "vazamento" → 92 OS em 12 meses; "vazamento oleo" → 3; erros ok;
  sem `text` igual a antes (18337). `QUERYASSETS` reinstalado com o bloco novo,
  mesmo resultado de 2026-10-29. Branch `feat/queryworkorders-text` integrada na
  `main` (sem push).
- **Achados nos dados (perguntar ao consultor):** tipo de trabalho corretivo é
  **CO** (não CM); 34 de 92 OS com "vazamento" **sem `worktype`**; muitas OS são
  itens de checklist ("NÃO CONFORME: HÁ VAZAMENTO NA TUBULAÇÃO?"). Contagem de
  falhas por palavra mistura inspeção com falha real. Ver [[itambe-cimentos]].
- **Pendente do usuário no Maximo:** Log Level do `QUERYWORKORDERS` de volta para
  ERROR; Description do script difere do `INSTALACAO.md` (antiga, sem "or wonums";
  não afeta o agente).
- **Próximo passo:** usuário decide ao retomar (gateway de LLM segue em espera;
  opções de script: histórico de status, `QUERYJOBPLANS`).

## Antes (2026-10-29, fim)

- **Novas ferramentas antes do gateway** (decisão do usuário): plano em
  [[ferramentas-maximo]]. `QUERYASSETS` na `main`, **instalado e
  validado via MCP** (14709 ativos, filtros, `text`, hierarquia, paginação, erros).
  Achado: `ancestor` trazia o próprio ativo (linha dele com ele mesmo em
  ASSETANCESTOR); corrigido no SQL, reinstalado e conferido (CCM2.1 → 21).
  **Próximo passo (sessão de 2026-10-30):** `QUERYFAILUREREPORTS` (FAILUREREPORT +
  WORKORDER, datas obrigatórias, WOTRACK/READ, bloco comum copiado), em branch nova;
  depois `text` no `QUERYWORKORDERS` (que então recebe o bloco comum).
- Teste sem reiniciar o Claude Code: cliente avulso no scratchpad chama ferramentas
  da allowlist (o Claude Code só vê ferramentas registradas antes do início da
  sessão). Item "CLI `call_tool`" de "Falta" ganha motivo.
- **`QUERYWORKORDERS` funcionando via MCP** em homologação (Claude Code → MCP Server
  → script): dados reais, paginação, filtros, validações e busca por `wonums` sem
  datas conferidos. Detalhes em [[automation-scripts-como-ferramentas]].
- **Allowlist pronta para o agente:** descrições próprias para o LLM,
  `input_schema` fechado e `clean_arguments` ([[allowlist-somente-leitura]]).
- 101 testes, Ruff e pre-commit ok.
- **Gateway de LLM em espera:** usuário ainda analisando a abordagem. Não começar
  sem decisão dele. Por isso o 1º agente também espera.

## Git

GitHub `Gustavo-FAC/maximo-ai-agents` (privado). 2026-11-06 (fim): `1d7deac` (reteste da regra 12) na `main`, com push (usuário); só a `main`, sincronizada.
2026-11-04 (fim): `4bc978a`
(materiais), `0cc4b0f` (gateway) e `936399c` (wiki do fim do dia) na `main`, **com
push**; `main` sincronizada com `origin/main`. Branches `feat/querywomaterials` e
`feat/llm-gateway` apagadas. Só a `main`. 2026-11-03:
`feat/queryjobplans` integrada na `main` por fast-forward, com push. Branches locais
`feat/queryjobplans` e `feat/queryworkorders-text` apagadas. Só a `main`, sincronizada.
2026-10-30:
`feat/queryworkorders-text` integrada na `main` por fast-forward, com push
(`main` sincronizada). Branch ainda existe localmente. `chore/esqueleto-inicial` foi
integrada por fast-forward e apagada (local e remoto) em 2026-10-29.
`feat/queryassets` integrada na `main` por fast-forward em 2026-10-29, com push
(feito pelo usuário). Branch apagada. Só a `main`, sincronizada. Trabalho novo: branch nova a partir da `main`.

## Feito

- 2026-10-21: esqueleto do repo, `uv sync`, pre-commit (gitleaks + Ruff), testes.
- 2026-10-21: `check_connection` corrigido (SDK mcp 2.3, UTF-8) e rodado contra
  homologação Itambé: conexão OK, só `apischema`.
- 2026-10-21: memória do projeto em `memoria/` (este wiki).
- 2026-10-22: ingest de [[doc-mcp-server]] e [[guia-automation-scripts]].
- 2026-10-22: `maximo_scripts/queryworkorders/`: script Jython 2.7, response schema,
  README (especificação), `INSTALACAO.md` e testes da lógica pura.
  - Filtros só por bind; colunas de listas fixas; limites no script (366 dias,
    50 wonum, 20 por lista, 500 por página); `total` sempre devolvido.
  - Permissão WOTRACK/READ e sites autorizados checados no código.
- 2026-10-22: 1ª instalação → OAS revelou U+200B colado em nomes,
  `authapp`/`authsigoption` expostos como parâmetros, descrições cortadas em 100.
  Corrigido.
- Ruff: `maximo_scripts/**` ignora `UP`, `B904`, `S608` (Jython 2.7).
- 2026-10-29: Claude Code ligado ao MCP do Maximo: `.mcp.json` (URL e chave por
  variável de ambiente), `scripts/claude-maximo.ps1`, allowlist de nomes exatos e
  hook `claude_code_guard.py` (fail-closed); settings negam as 7 ferramentas padrão
  de escrita.
- 2026-10-29: `QUERYWORKORDERS` posto para rodar no Maximo. Sequência de erros e
  correções (detalhes em [[automation-scripts-como-ferramentas]]):
  1. BMXAA10147E com usuário da chave em PT → usuário em EN (observação em
     [[mas-mcp-server]], não pré-requisito).
  2. `No module named datetime` → classe `Day` própria (Jython sem biblioteca padrão).
  3. Resposta toda `null` → `OslcUtils.jsonToBytes` e variáveis implícitas lidas do
     escopo.
  4. HTTP 500 BMXAA1649E → `StackOverflowError` por `_scope = globals()` no topo;
     lógica movida para `_main`.
  5. `internal_error` → `ScriptService` sem `isLoggingEnabled`; removido.
- 2026-10-29: datas opcionais quando `wonums` vem preenchido (decisão do usuário),
  reinstalado e validado.
- 2026-10-29: allowlist com descrições próprias, `input_schema` e
  `clean_arguments`; `apischema` só no Claude Code, fora dos agentes.
- 2026-10-29: merge na `main`, push, branch antiga apagada.
- 2026-10-29: `QUERYASSETS` escrito, instalado, validado via MCP; `ancestor` sem o
  próprio ativo. `feat/queryassets` integrada na `main`, com push.
- 2026-10-30: `virtualenv` 21.14.12 → 21.15.1 (Dependabot, alta); 92 testes e
  pre-commit ok.
- 2026-10-30: `QUERYFAILUREREPORTS` cancelado (Itambé não usa classe de falha).
- 2026-10-30: `text` no `QUERYWORKORDERS`; `QUERYWORKORDERS` no bloco comum
  (`parse_text`/`add_text_filter` passaram para o bloco). Antigo e novo comparados
  com as mesmas entradas: mesmo SQL, binds e erros. 101 testes. Validado via MCP.
- 2026-11-03: `QUERYJOBPLANS` escrito (JOBPLAN + JOBTASK + JPASSETSPLINK), allowlist
  e testes. Instalado e validado via MCP; tarefas corrigidas (JOBTASK pelo dono).
  134 testes.
- 2026-11-04: filtro `location` do `QUERYJOBPLANS` validado (`L3T05M1` → 8);
  Itambé liga plano à location; dica na descrição do `assetnum` (allowlist).
- 2026-11-04: `QUERYWOSTATUS` escrito, instalado e validado via MCP; site explícito
  pelo índice `SITEID, CHANGEDATE, WONUM` (196 s → 4 s). 163 testes.

## Falta (ordem sugerida)

1. ~~Backlog de OS e reincidência de corretivas em `analysis/`.~~ Feitos em 2026-11-06 (branches
   `feat/analysis-backlog` e `feat/analysis-recurrence`). Homologação = base de teste (lixo do processo antigo);
   números reais só em produção. Sem data de corte do processo novo (usuário).
2. ~~Lentidão do `QUERYWORKORDERS`.~~ Encerrada (usuário, 2026-11-06: alguns
   segundos, não afeta). Sites explícitos no script (branch
   `perf/queryworkorders-explicit-sites`), recolado e conferido (total 18152).
3. ~~Tempo em status e consumo de material.~~ Feitos em 2026-11-06
   (`feat/analysis-status-time`, `feat/analysis-material`). `AMATER` confirmado.
   MTTR/paradas: pouco dado na homologação.
4. Primeiro agente: camadas 1-3 feitas em 2026-11-06 ([[agente-sem-chave-de-api]]).
   Testado no subagente `analise-os` (perguntas 33-40, regras 1-12). Falta montar
   `tests/evals/` (dá para começar sem chave) e, com a chave do Claude, rodar o
   grafo real.
5. CLI `call_tool` no repo (sondas do scratchpad somem a cada sessão).
6. Pendências do usuário no Maximo: Log Level ERROR nos scripts. (Recolar
   `QUERYMATUSAGE.py` e schema e Description do `QUERYASSETDOWNTIME`: feitos,
   usuário, 2026-11-06.)
7. Linha DEBUG `implicit vars` do log do Manage. Só registro; não bloqueia nada.
8. Quando o guia da Itambé voltar: novos scripts/filtros/campos e `tests/evals/`.
9. Trocar a chave MAXADMIN por chave de gerente e testar com usuário **sem** acesso
   a um site (checklist do README do script).

## Riscos ativos

- Chave MAXADMIN em homologação: ver [[chave-api-por-usuario]].
- BMXAA10147E: voltou em 2026-10-29 com usuário em PT e sumiu com EN (2ª vez).
  Usuário da chave precisa estar em EN; afeta a chave por gerente. Ver
  [[chave-api-por-usuario]] e [[mas-mcp-server]].
- **MCP Server loga a `apikey` em texto puro (INFO).** Chave MAXADMIN de
  homologação exposta em 2026-10-29. Nova chave no `.env`; usuário **decidiu não
  revogar** a antiga (risco aceito: escrita total em homologação para quem lê os
  logs do pod). Mitigação necessária antes de chave de gerente. Ver
  [[mas-mcp-server]].
- Confirmado em runtime (2026-10-29): `SqlFormat.setTimestamp`, identidade do
  chamador via MCP, paginação com `getMbo(i)` (página 2). Não testado: páginas
  profundas (ex.: 700+) e desempenho.
