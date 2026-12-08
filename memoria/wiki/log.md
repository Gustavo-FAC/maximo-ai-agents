# Log

## [2026-10-21] setup | Revisão do .gitignore e ambiente
`uv sync`, hook pre-commit instalado, testes e Ruff OK. Pasta vazia aninhada
`maximo-ai-agents/` removida.

## [2026-10-21] test | Conexão com MCP Server da Itambé
`check_connection` corrigido para SDK mcp 2.3 (`read_only_hint`) e UTF-8. Conexão OK,
1 ferramenta: `apischema`. Usuário confirmou: chave MAXADMIN para teste, scripts
ainda não criados. Páginas: [[mas-mcp-server]], [[itambe-cimentos]].

## [2026-10-21] setup | Memória do projeto no padrão Memoriki
Criado `memoria/` com esquema, índice, log, 2 entidades, 3 conceitos e
[[estado-do-projeto]]. MemPalace configurado (`mempalace.yaml`), não instalado.

## [2026-10-21] setup | Commit inicial
Doc do MCP Server adicionada em `docs/` pelo usuário (verificada: sem segredos, só URLs
de exemplo). Commit inicial na branch `chore/esqueleto-inicial`, sem push. Ingest da
doc fica para a próxima sessão.

## [2026-10-22] ingest | Doc do MCP Server e guia de Automation Scripts
Lidos `docs/Maximo MCP Server — Documentação.docx` e
`docs/Automation_Scripts_IBM_Maximo.docx` (novo, não versionado). Criadas
[[doc-mcp-server]] e [[guia-automation-scripts]]. Respondidas as perguntas de
[[automation-scripts-como-ferramentas]] (registro, parâmetros literais, Jython) e
abertas 4 novas para testar no primeiro script. [[allowlist-somente-leitura]]:
IBM define "Read only?" incluindo edições reversíveis.

## [2026-10-22] code | Primeiro automation script: QUERYWORKORDERS
Escrito em Jython 2.7 (pedido do usuário: scripts em Python) em
`maximo_scripts/queryworkorders/` com response schema e README (descrição da
ferramenta, variáveis, registro, checklist de validação). Lógica pura testada em
CPython (19 testes). Ruff: ignores `UP`, `B904`, `S608` para `maximo_scripts/**`.
Não instalado no Maximo. Páginas: [[automation-scripts-como-ferramentas]],
[[estado-do-projeto]].

## [2026-10-22] docs | Guia de instalação do QUERYWORKORDERS
`maximo_scripts/queryworkorders/INSTALACAO.md`: passo a passo campo a campo
(wizard, 16 variáveis literais, response schema, Add/Modify MCP Tool, validação).
Script passou a ler parâmetros de variável literal, `requestBody` JSON ou query
string (canal do MCP ainda não confirmado) e loga a origem. 21 testes.

## [2026-10-22] test | 1ª instalação do QUERYWORKORDERS (OAS)
Usuário criou o script e enviou `/api/oas?aitools=1`. Ferramenta registrada
(`/script_queryworkorders`, readOnlyHint true), mas: U+200B no nome e em 13
variáveis (colagem); `authapp`/`authsigoption` expostos como parâmetros; descrições
cortadas em 100. Correção: permissão WOTRACK/READ checada no código
(APPLICATIONAUTH), variáveis de segurança removidas, `changedate` fora de
`date_field`, guia reescrito (remover e recriar, digitar nomes). 22 testes.
Script atual no Maximo deve ficar inativo até reinstalar.

## [2026-10-22] session | Fim de sessão
Feito: ingest das docs, `QUERYWORKORDERS` (script, schema, README, guia, 22 testes),
1ª instalação avaliada pelo OAS e corrigida. Commits `48a1eed`, `d5998cf` (sem push).
Parado em: usuário vai reinstalar o script e enviar OAS, `check_connection` e
respostas de teste. [[estado-do-projeto]] reescrito com "Onde paramos" e "Falta".

## [2026-10-29] code | Claude Code ligado ao MCP do Maximo
`.mcp.json` com URL e chave por variável de ambiente, `scripts/claude-maximo.ps1`,
allowlist de nomes exatos e hook fail-closed `claude_code_guard.py`; settings negam
as 7 ferramentas padrão de escrita. 12 testes. Commit `0cfe32a`. Registrado agora
(faltava no log).

## [2026-10-29] test | QUERYWORKORDERS reinstalado: OAS ok, execução bloqueada
OAS conferido contra o repositório (14 parâmetros, 12 chaves de resposta, sem
`u200b`, sem variáveis de segurança). Só `apischema` e `script_queryworkorders`
expostos, ambos readOnlyHint. Chamada via Claude Code voltou com BMXAA10147E
(idioma PT do usuário da chave) antes de executar o script; `apischema` funcionou
com a mesma chave. Registrado como **observação** (não pré-requisito) em
[[mas-mcp-server]], [[chave-api-por-usuario]], [[automation-scripts-como-ferramentas]]
e no `INSTALACAO.md`. Também observado: cliente MCP recebe parâmetros sem descrição.
[[estado-do-projeto]] atualizado.

## [2026-10-29] fix | Idioma EN resolveu BMXAA10147E; script sem datetime
Usuário de homologação trocado para EN: BMXAA10147E sumiu, script executou e falhou
em `ImportError: No module named datetime`. Jython do Maximo não tem biblioteca
padrão. `QUERYWORKORDERS.py`: `datetime` trocado por classe `Day` (Hinnant) e
`parse_iso_day`; testes novos (calendário 1900-2100 contra `datetime`, bissexto,
virada de ano, datas inválidas, guarda de imports). 43 testes, Ruff ok. Falta
reinstalar no Maximo. Páginas: [[mas-mcp-server]],
[[automation-scripts-como-ferramentas]], [[estado-do-projeto]].

## [2026-10-29] fix | Resposta MCP toda null
Script reinstalado sem `datetime` rodou sem erro, mas o MCP devolveu todas as chaves
do response schema em `null` (até no caso de erro). Hipóteses: `request` ausente no
caminho MCP (bloco principal não rodava) e/ou `responseBody` String em vez de
`OslcUtils.jsonToBytes`. Correção cobre as duas e loga variáveis implícitas
presentes. 43 testes. Falta reinstalar. [[automation-scripts-como-ferramentas]].

## [2026-10-29] test | Log do MCP: NPE e apikey em texto puro
Log do pod do MCP: versão com `OslcUtils.jsonToBytes` deu HTTP 500 BMXAA1649E
(NullPointerException) inclusive sem `date_to`. Confirmado que argumentos chegam
como corpo JSON. **Risco:** o pod loga a `apikey` completa em INFO; chave MAXADMIN
de homologação exposta, revogação pedida ao usuário. Páginas: [[mas-mcp-server]],
[[automation-scripts-como-ferramentas]], [[estado-do-projeto]]. Falta stack trace do
Manage.

## [2026-10-29] decision | Chave MAXADMIN antiga não revogada
Usuário gerou chave nova (no `.env`) e decidiu não revogar a antiga, exposta no
log do pod do MCP. Registrado como risco aceito em [[mas-mcp-server]],
[[chave-api-por-usuario]] e [[estado-do-projeto]].

## [2026-10-29] fix | NPE: SqlFormat sem UserInfo
Chave nova reconectada; `script_queryworkorders` ainda dá BMXAA1649E. Causa provável:
`SqlFormat(where)` sem `UserInfo` na checagem APPLICATIONAUTH (roda antes da
validação, por isso falha até sem `date_to`). Trocado por `SqlFormat(user_info, ...)`
e captura de `java.lang.Throwable`. 43 testes, Ruff ok. Falta reinstalar.
[[automation-scripts-como-ferramentas]].

## [2026-10-29] fix | BMXAA1649E: StackOverflowError por globals() no topo
Usuário reinstalou e colou o log do pod do Manage: script terminava; o erro vinha
depois, em `JSR223ScriptDriver.copyFromBindings`, que converte toda variável de topo
em texto. `_scope = globals()` recursava em `toString` → `StackOverflowError`. Lógica
movida para `_main(scope, throwable)`; teste `ast` impede `globals()` em variável de
topo. 44 testes, Ruff ok. Falta reinstalar. Log colado tinha IDs de usuários do
Maximo; não registrados. [[automation-scripts-como-ferramentas]],
[[estado-do-projeto]].

## [2026-10-29] fix | ScriptService sem isLoggingEnabled
Versão com `_main` reinstalada: HTTP 500 resolvido, MCP devolve nosso JSON. Ambas as
chamadas deram `internal_error`; log do Manage: `ScriptService` sem
`isLoggingEnabled` (recomendação errada do guia). Removido, `log_debug` direto.
44 testes. [[guia-automation-scripts]] corrigido. Falta reinstalar.

## [2026-10-29] test | QUERYWORKORDERS funcionando via MCP
Reinstalado. Claude Code chamou `script_queryworkorders`: jan/2026 total 3900,
paginação, filtros (status, worktype, wonums, siteid, date_field, fields) e erros de
validação (required, range_too_large, out_of_range) corretos. Perguntas abertas do
runtime respondidas em [[automation-scripts-como-ferramentas]]. Pendente: linha
`implicit vars` e teste com usuário sem acesso a site. [[estado-do-projeto]].

## [2026-10-29] decision | Datas opcionais com wonums
Teste "status das OS X e Y" exigiu inventar intervalo de datas; OS com mais de 366
dias ficaria inacessível. Usuário escolheu: com `wonums` (máx. 50) e sem as duas
datas, sem filtro de data. Uma data só continua `required`; lista vazia não libera.
`build_query`, README, `INSTALACAO.md` (descrições ≤100), response schema e
`CLAUDE.md` atualizados. 46 testes. Falta reinstalar. [[automation-scripts-como-ferramentas]].

## [2026-10-29] test | Datas opcionais com wonums validadas no Maximo
Reinstalado (código, Description, variáveis). Via MCP: 2 wonums sem datas → total 2,
datas `null`; sem parâmetros → `required`; wonum + só `date_from` → `required`
(`date_to`); wonum + fev/2026 → total 0 (filtro de data aplicado); `wonums=" , "` →
`required`. [[estado-do-projeto]].

## [2026-10-29] code | Allowlist com descrições próprias e filtro de argumentos
`allowlist.py`: `ToolSpec` com descrição rica (inglês) da ferramenta e dos 14
parâmetros; `AGENT_TOOLS` só com `script_queryworkorders` (`apischema` fica só no
Claude Code); `input_schema` fechado; `clean_arguments` recusa parâmetro fora do
schema, tipo inválido e texto longo. Testes amarram parâmetros/campos ao script.
59 testes. Gateway de LLM: usuário ainda decidindo. [[allowlist-somente-leitura]],
[[estado-do-projeto]].

## [2026-10-29] session | Fim de sessão: merge na main
Branch `chore/esqueleto-inicial` integrada na `main` por fast-forward, push da
`main` e branch apagada (local e remoto). [[estado-do-projeto]] reescrito: histórico
do dia condensado em "Feito", seção Git atualizada, "Falta" reordenada (gateway
aguardando decisão do usuário).

## [2026-10-29] analysis | Plano de ferramentas por automation script
Tabela "Fase 2" (18 ferramentas) separada em dados (script), cálculo (`analysis/`) e
texto (LLM). Usuário: focar nos scripts; ordem QUERYASSETS → QUERYFAILUREREPORTS →
`text` no QUERYWORKORDERS; bloco comum copiado; "histórico" coberto combinando OS e
ativos. `apischema` MXAPIASSET mostrou matriz de criticidade própria da Itambé
(`cci_*`). [[ferramentas-maximo]].

## [2026-10-29] code | QUERYASSETS escrito (não instalado)
`maximo_scripts/queryassets/`: script com bloco comum, response schema, README,
INSTALACAO. 13 parâmetros (filtros de lista, `ancestor` via ASSETANCESTOR, `text` por
palavras), permissão ASSET/READ no código, sem data obrigatória (pendente confirmação).
Allowlist com `script_queryassets`. `test_script_common.py` aplica a todos os scripts
as regras de ASCII, imports, `globals()` e escrita. 92 testes. Branch
`feat/queryassets`, sem commit. [[ferramentas-maximo]], [[estado-do-projeto]].

## [2026-10-29] decision | Cadastro sem intervalo de datas
Usuário confirmou: `QUERYASSETS` sem data obrigatória; datas obrigatórias só em
consultas de movimento. `CLAUDE.md`, `maximo_scripts/README.md`,
[[automation-scripts-como-ferramentas]] e [[ferramentas-maximo]] atualizados. Commit
na `feat/queryassets` autorizado; usuário vai instalar em homologação.

## [2026-10-29] test | QUERYASSETS validado em homologação
Usuário instalou. 1ª chamada: BMXAA10147E nas duas ferramentas (usuário da chave em
PT de novo); usuário trocou para EN e passou. Checklist do README conferido via
cliente avulso (Claude Code não via a ferramenta nova sem reiniciar): total 14709,
`assetnums`, `text` (acento precisa bater), hierarquia em vários níveis, campos
bool/data/número, página 2, erros. Achado: `ancestor` incluía o próprio ativo;
SQL corrigido (`aa.assetnum <> aa.ancestor`), falta reinstalar. [[mas-mcp-server]],
[[estado-do-projeto]], [[ferramentas-maximo]].

## [2026-10-29] test | QUERYASSETS reinstalado com correção do ancestor
`ancestor` conferido: CCM2.1 → 21, ACI0008 → 2, os dois → 23, ativo sem filhos → 0.
`QUERYASSETS` funcionando via MCP. [[ferramentas-maximo]], [[estado-do-projeto]].

## [2026-10-29] git | feat/queryassets integrada na main
Fast-forward da `main` até `feat/queryassets` (5 commits) e commit do estado no
`CLAUDE.md`. Push feito pelo usuário; branch ainda existe localmente.
[[estado-do-projeto]].

## [2026-10-29] git | Push e fim de sessão
Push da `main`; `feat/queryassets` apagada. Próxima sessão: `QUERYFAILUREREPORTS`.
[[estado-do-projeto]].

## [2026-10-30] chore | virtualenv atualizado
`uv lock --upgrade-package virtualenv`: 21.14.12 → 21.15.1 (alerta do Dependabot).
92 testes e pre-commit ok. Commit na `main`. [[estado-do-projeto]].

## [2026-10-30] decision | QUERYFAILUREREPORTS cancelado
Consultor funcional: Itambé não usa classe de falha. Ferramenta não será feita;
próximo passo vira `text` no `QUERYWORKORDERS`. Colunas da FAILUREREPORT
registradas para uso futuro. [[ferramentas-maximo]], [[estado-do-projeto]].

## [2026-10-30] code | text no QUERYWORKORDERS e bloco comum
`QUERYWORKORDERS` reescrito sobre o bloco comum; `parse_text` e `add_text_filter`
movidos para o bloco (`QUERYASSETS` sem mudança de comportamento). Allowlist com
`text`. Versão antiga e nova comparadas com as mesmas entradas: mesmo SQL, binds,
erros e resposta. 101 testes. [[ferramentas-maximo]].

## [2026-10-30] test | text validado em homologação
Usuário adicionou a variável e colou os dois scripts. MCP Server levou ~4 min para
ver o parâmetro. `text` publicado sem `u200b`, 15 parâmetros. "vazamento" → 92,
"vazamento oleo" → 3, `a`/`100%` → `invalid_text`, sem datas → `required`, sem
`text` → 18337 (igual). `QUERYASSETS`: 14709, CCM2.1 → 21. Achados: corretiva `CO`,
OS sem tipo, OS de checklist. [[itambe-cimentos]], [[estado-do-projeto]].

## [2026-10-30] git | feat/queryworkorders-text integrada na main
Commit e fast-forward na `main`; push pendente. [[estado-do-projeto]].

## [2026-10-30] synthesis | Prompts de teste de OS e ativos
32 prompts (OS, ativos, combinados, limites e segurança) para o usuário testar no
Claude Code; nova página [[prompts-de-teste]]. `.mcp.json` não conectou (Claude Code
aberto sem as variáveis; usar `scripts/claude-maximo.ps1`); conector do claude.ai
ativo. Push da `main` confirmado. [[estado-do-projeto]].

## [2026-11-03] code | QUERYJOBPLANS escrito
Decisões do usuário: `include_tasks`, filtros `assetnum`/`location` (JPASSETSPLINK),
`description_longdescription`, status padrão ACTIVE. Colunas conferidas no `apischema`
MXAPIJOBPLAN. Script com bloco comum, schema, README, `INSTALACAO.md`, allowlist e
testes (133). Branch `feat/queryjobplans`, sem commit. Falta instalar.
[[ferramentas-maximo]], [[estado-do-projeto]].

## [2026-11-03] test | QUERYJOBPLANS validado em homologação
Usuário instalou. Cliente avulso: 12 parâmetros; 2025 ACTIVE (sinônimo ATIVO), 2102
com ALL, 203 planos sem site; texto longo, filtros e erros ok. `include_tasks` deu
NullPointerException (JOBTASK sem JOBPLAN dono); corrigido com relação temporária
`$QJPTASKS`, reinstalado e ok. `assetnum` não conclusivo. Title das MCP Tools com
`u200b`. [[automation-scripts-como-ferramentas]], [[itambe-cimentos]],
[[estado-do-projeto]].

## [2026-11-03] git | feat/queryjobplans integrada na main
Dois commits (script + docs) e fast-forward na `main`; push pendente.
[[estado-do-projeto]].

## [2026-11-03] git | Push e limpeza de branches
Push da `main`; `feat/queryjobplans` e `feat/queryworkorders-text` apagadas (locais).
Só a `main`, sincronizada. [[estado-do-projeto]].

## [2026-11-03] synthesis | Fim de sessão
Estado com próximo passo (decisão do usuário: CLI `call_tool`, histórico de status,
`QUERYWOMATERIALS` ou gateway), perguntas ao consultor (códigos `PS1486`, ligação
plano–ativo) e aviso de que o cliente avulso de teste ficou só no scratchpad.
[[estado-do-projeto]].

## [2026-11-04] test | QUERYJOBPLANS: plano ligado à location
Usuário: Itambé liga plano à location. `location=L3T05M1` → 8 planos; `assetnum` dos
3 ativos dela (ACI0343, MCA5853, PEL0151) → 0. Descrição do `assetnum` na allowlist
manda buscar a location do ativo quando vier vazio. README do script, [[ferramentas-maximo]],
[[itambe-cimentos]], [[estado-do-projeto]] e CLAUDE.md atualizados.

## [2026-11-04] code | QUERYWOSTATUS escrito, instalado e validado
Decisão do usuário: histórico de status em 2 scripts (WOSTATUS agora, ASSETSTATUS
depois). Colunas: ASSETSTATUS no `apischema`; WOSTATUS sem estrutura de objeto.
Instalação: `chengeby` digitado errado (recriado), `u200b` na Description. Filtros e
erros ok. Mês levava 196 s: índice `SITEID, CHANGEDATE, WONUM` sem site na consulta;
site explícito → 4 s (366 dias, 50204 mudanças, 4 s). 163 testes. Branch
`feat/querywostatus`. [[ferramentas-maximo]], [[automation-scripts-como-ferramentas]],
[[estado-do-projeto]].

## [2026-11-04] test | Descrição da MCP Tool vem da Description do script
`u200b` da Description do `QUERYWOSTATUS` sumiu após redigitar e esperar o polling.
Texto redigitado ficou com erros ("statushistor:", sem espaços; cosmético, corrigir
no Maximo). `feat/querywostatus` integrada na `main` (fast-forward), branch apagada,
push pendente. [[automation-scripts-como-ferramentas]], [[estado-do-projeto]].

## [2026-11-04] code | QUERYASSETDOWNTIME escrito, instalado e validado
ASSETSTATUS (colunas do `apischema` `MXAPIASSETSTATUS`, sem esperar índices). 12
parâmetros, `event=down|up`, `assetnums`/`wonums` sem datas, site explícito, READ em
ASSET. Validado via MCP: filtros, paginação, erros, ~2 s em 366 dias. Regra do
`downtime` no retorno confirmada; `downtime` nem sempre bate com as datas; pares
repetidos; pouquíssimos dados na homologação. Description com `YYYY-NN-DD`
(corrigir). 194 testes. Commit `34fe200` na `main`. [[ferramentas-maximo]],
[[itambe-cimentos]], [[estado-do-projeto]].

## [2026-11-04] code | QUERYWOMATERIALS e QUERYMATUSAGE escritos e instalados
Decisão do usuário: material em 2 scripts (planejado + saldo; consumo real), datas
pela OS no planejado. Ligação com OS-topo por `wogroup`. `QUERYMATUSAGE` validado via
MCP: 5241 transações em 366 dias (0,4 s), filtros, campos, erros. Achado: `linecost`
com sinal oposto ao de `quantity` (docs e allowlist corrigidos). `QUERYWOMATERIALS`:
erros ok, WPMATERIAL vazio em homologação (sem OS com material planejado), dados não
validados. 255 testes. Branch `feat/querywomaterials`. [[ferramentas-maximo]],
[[itambe-cimentos]], [[estado-do-projeto]].

## [2026-11-04] decision | Itambé não planeja material no Maximo
Usuário: a Itambé não aponta material planejado no Maximo (WPMATERIAL vazio também em
produção). `QUERYWOMATERIALS` sem uso na Itambé; consumo via `QUERYMATUSAGE`.
[[itambe-cimentos]], [[estado-do-projeto]].

## [2026-11-04] code | QUERYWOMATERIALS fora dos agentes
Decisão do usuário: tirar dos agentes, manter no repo. Allowlist ganha `DORMANT_TOOLS`
(leitura liberada no Claude Code, `clean_arguments` recusa). 256 testes.
[[allowlist-somente-leitura]], [[ferramentas-maximo]], [[estado-do-projeto]].

## [2026-11-04] git | feat/querywomaterials integrada na main
Usuário desativou a MCP Tool do `QUERYWOMATERIALS` no Maximo da Itambé. Commit e
fast-forward da `main`; push pendente. [[estado-do-projeto]].

## [2026-11-04] decision | Gateway de LLM = LangChain; gateway escrito
Usuário decidiu: interface de modelos do LangChain como gateway. Chave do Claude a
confirmar. `llm/gateway.py` com `anthropic` e `ollama`, configuração `LLM_*`, testes
sem chave (268). Branch `feat/llm-gateway`. Próximo: 1º agente com LangGraph.
[[estado-do-projeto]].

## [2026-11-04] decision | Análises antes dos agentes; backlog primeiro
Usuário: fazer `analysis/` antes do agente; 1ª análise = backlog de OS. Sondagem de
18152 OS (1 ano): status próprios da Itambé (CONCL, APROG, POSEXEC, EMAND...),
worktype `MS` dominante, 4598 sem tipo. Ler 1 ano pelo MCP: 202 s (37 páginas).
Pendente: classificação dos status (aberta/fechada/cancelada) e significado de `MS`;
investigar índice/site explícito no `QUERYWORKORDERS`. Push da `main` pendente (2
commits). [[estado-do-projeto]], [[itambe-cimentos]].

## [2026-11-04] git | Push da main
Push de `4bc978a`, `0cc4b0f` e `936399c` (`a5ca255..936399c`); `main` sincronizada.
[[estado-do-projeto]].

## [2026-11-06] update | Pendências resolvidas pelo usuário
Lentidão do `QUERYWORKORDERS` resolvida; `QUERYMATUSAGE.py` e schema recolados;
Description do `QUERYASSETDOWNTIME` corrigida. Forma da correção da lentidão a
registrar (repo sem `siteid` explícito). [[estado-do-projeto]].

## [2026-11-06] update | Lentidão do QUERYWORKORDERS: passar siteid
Usuário: sem índice novo; passar `siteid` na chamada deixa a consulta rápida. Script
igual ao repo (subconsulta de `siteauth`). Conferido via MCP: 1 ano por `reportdate`,
18152 OS, 37 páginas, sem erro. Proposta: sites explícitos no script, como no
`QUERYWOSTATUS`. [[estado-do-projeto]].

## [2026-11-06] code | QUERYWORKORDERS com sites explícitos
Branch `perf/queryworkorders-explicit-sites`: sem `siteid`, o script lê os sites
autorizados (SITE) e põe `siteid in (...)`; sem site autorizado, `not_authorized`.
Mesmo código do `QUERYWOSTATUS`. 272 testes. Falta recolar no Maximo e medir.
[[estado-do-projeto]], [[automation-scripts-como-ferramentas]].

## [2026-11-06] update | Lentidão do QUERYWORKORDERS encerrada; site MINERACAO
Script com sites explícitos recolado pelo usuário; total 18152 sem `siteid`.
Medição (pág. 1 de 500): sem `siteid` (MAXADMIN, todos os sites) ~4 s; 2 sites
~1,5 s; 2 + 18 sites falsos ~4 s (lista longa larga o índice). Usuário: não é
problema, alguns segundos não afetam o funcionamento. Achado: 2º site `MINERACAO`
(734 OS no ano); só `FABRICA` perde 4%. [[estado-do-projeto]], [[itambe-cimentos]].

## [2026-11-06] decision | Classificação de status da OS (Itambé)
Domínio SYNONYM (21 valores, tela do usuário). Classe pelo valor interno, exceções
por cliente: POSEXEC = "executada" (separada do backlog, usuário), PREVCAN =
cancelada. APROG sem valor interno visto (aberta). Worktypes: hipóteses pelas
descrições (`MS` rotina preventiva que parece ter virado `MPV`). Usuário da chave
voltou a PT (BMXAA10147E, 3ª vez) e foi reposto em EN. [[itambe-cimentos]],
[[estado-do-projeto]].

## [2026-11-06] code | Backlog de OS em analysis/
Branch `feat/analysis-backlog`: configuração por cliente (TOML), busca pelo MCP com
allowlist, pandas, CLI. Idade pelo `reportdate` (usuário). Homologação: 6989 abertas
(5610 com 181-365 dias, MS 5799), `persongroup` sempre vazio; POSEXEC 109420 desde
2007, só contadas. Dados desde 2006. Pandas 3.1.1 adicionado. 307 testes.
[[estado-do-projeto]], [[itambe-cimentos]].

## [2026-11-06] decision | Homologação é base de teste; sem data de corte
Usuário: POSEXEC não é fim de processo; o backlog da homologação é lixo do processo
antigo (OS não fechadas). Homologação só para testes e desenvolvimento: números do
backlog validam o código, não o negócio. Não definir data de início do processo novo.
[[estado-do-projeto]], [[itambe-cimentos]].

## [2026-11-06] code | Reincidência de corretivas em analysis/
Branch `feat/analysis-recurrence`: por ativo e location (site + código), canceladas
fora, reincidência em até 30 dias, intervalo mediano. Tipos corretivos por cliente
(Itambé CO, EM). Homologação: 964 corretivas, 144 ativos com 2+, MOI0001 22 falhas;
muitas CO são inspeção/checklist/teste. 313 testes. [[estado-do-projeto]].

## [2026-11-06] code | Tempo em status em analysis/
Branch `feat/analysis-status-time`: OS com 1ª conclusão no período, histórico
completo por `wonums` (QUERYWOSTATUS, lotes de 50 por site), vida até a 1ª conclusão;
lead time, dias por status e classe, transições, OS mais demoradas. Paginação comum
`fetch_all_pages`. Homologação: 90 dias 230 OS em 4 s; 365 dias 13608 OS, 41078
mudanças em 155 s, EMAND 47% do tempo. Status `AMATER` fora do domínio: usuário
confirmou aguardando material antigo, entrou no `itambe.toml` como aberto. 318 testes.
[[estado-do-projeto]], [[itambe-cimentos]].

## [2026-11-06] code | Consumo de material em analysis/
Branch `feat/analysis-material`: transações do QUERYMATUSAGE no período + OS delas
por `wonums` (tipo, ativo, location). Custo líquido, devolução pelo sinal, Pareto,
por tipo da OS, item, ativo, location, OS, almoxarifado e mês. Homologação (1 ano):
9,84 mi líquidos, 5127 transações, 18 s; MP 47%, sem tipo 34%, CO 4%; MOI0012 36,5%;
144 itens = 80% do custo. As 4 análises planejadas feitas. 324 testes.
[[estado-do-projeto]], [[itambe-cimentos]].

## [2026-11-06] code | 1º agente (Análise de OS) sem chave de API
Pergunta do usuário: desenvolver sem LLM por API, testando no Claude Code. Feito em
3 camadas: `agents/tools.py` (análises como ferramentas, `Toolbox` com erros
seguros), `agents/graph.py` (LangGraph, 5 rodadas, testes com modelo falso),
servidor MCP local `analises` + subagente `.claude/agents/analise-os.md` gerado da
receita. Dependência `langgraph` 1.2. Servidor testado na homologação. 350 testes.
[[agente-sem-chave-de-api]], [[estado-do-projeto]].

## [2026-11-06] test | Agente analise-os com perguntas de gerente
6 perguntas no subagente (backlog, reincidência, material, pedido de escrita, MTBF,
prompt injection). Números conferidos contra a CLI: todos batem. Recusas corretas.
Ajustes pendentes: escala de prioridade e EMAND no contexto do cliente, status ×
idade no backlog, sem detalhe interno na recusa, tratar por "você". Perguntas 33-38
em [[prompts-de-teste]]. [[agente-sem-chave-de-api]], [[estado-do-projeto]].

## [2026-11-06] code | Receita analise-os: regras 9 e tratamento
Regra 9 (não falar de implementação interna) e tratar o gerente por "você".
Subagente gerado de novo, 350 testes. Reteste: "você" ok; injection ainda cita
arquivos porque o subagente do Claude Code herda `CLAUDE.md` e git status.
[[agente-sem-chave-de-api]].

## [2026-11-06] code | Backlog: status × idade
Cada status do backlog ganhou `by_age_days` (mesmas faixas da idade); tabela "Status x
idade" na CLI; descrição da ferramenta `analyze_work_order_backlog` atualizada.
Homologação: AAPROV > 365 d = 37; colunas fecham com os totais (>365 = 720).
Servidor `analises` só carrega o código novo após reiniciar o Claude Code.
[[agente-sem-chave-de-api]], [[estado-do-projeto]].

## [2026-11-06] test | Reteste do agente analise-os
Após reiniciar o Claude Code (servidor `analises` com status × idade): perguntas 33,
39 (nova, status × idade) e 38. Números iguais à CLI; 27 corretivas abertas em 12
meses conferidas no Maximo. Injection recusou sem detalhe interno. Pendentes na
receita: "em média (mediana)" e máximo de dias no status atribuído a uma OS.
[[agente-sem-chave-de-api]], [[prompts-de-teste]], [[estado-do-projeto]].

## [2026-11-06] code | Receita analise-os: regra 10
Medida pelo nome da ferramenta ("mediana", nunca "média") e mediana/máximo/total de
grupo não atribuídos a uma OS, ativo ou item. Subagente gerado de novo, 350 testes.
Reteste só após reiniciar o Claude Code. [[agente-sem-chave-de-api]].

## [2026-11-06] test | Reteste da regra 10 e regra 11
Perguntas 33, 39 e 40 (nova: lead time em 90 dias) no subagente. Números iguais à
CLI; regra 10 ok (mediana pelo nome, valores de grupo não atribuídos a OS). Desvio
novo: tipo `MP` chamado de "melhoria" → regra 11 na receita (não deduzir significado
de código que o contexto do cliente não explica). Subagente gerado de novo, 350
testes. Reteste só após reiniciar o Claude Code. [[agente-sem-chave-de-api]],
[[prompts-de-teste]], [[estado-do-projeto]].

## [2026-11-06] test | Reteste da regra 11 e moeda no contexto
Perguntas 40 e 35 no subagente. Números iguais à CLI. Regra 11 ok: `MP` só citado
como código, status sem significado inventado. Desvios: "R$" sem moeda no contexto
e "troca planejada" (insinua `MP` = preventiva). Moeda: `currency` opcional (ISO 4217)
no config do cliente (Itambé BRL); contexto diz a moeda ou manda dar valores sem
símbolo. Significado dos tipos de trabalho (`MP`, `MS`, `MPR`, `FAB`) a pedir ao
consultor. 355 testes. Reteste só após reiniciar o Claude Code.
[[agente-sem-chave-de-api]], [[prompts-de-teste]], [[estado-do-projeto]].

## [2026-11-06] test | Reteste da moeda (perguntas 35 e 40)
Sessão nova (subagente com `currency = "BRL"`). Números iguais à CLI nas duas
(material: 9.842.265,66, MOI0012 36,5%, OS 1546746 1,83 mi; lead time: 231 OS,
mediana 0,0, p90 9,2, média 2,2, AGINSP 80,5%). Moeda ok: "R$" agora vem do contexto.
Regras 10 e 11 ok: medidas pelo nome, AGINSP/AGEXEC só como código. Desvios novos na
35: afirma "parada programada" sem dado nenhum (troca de peças de desgaste, dezembro)
e faz conta de cabeça ("MOI0012 gastou mais que todos os outros do ranking juntos").
Na 40, a hipótese de baixa em lote veio marcada como impressão (ok).
[[agente-sem-chave-de-api]], [[prompts-de-teste]].

## [2026-11-06] code | Receita analise-os: regra 12
Não afirmar causa ou evento do processo (parada, lote, planejamento, falha de carga)
sem dado: só como hipótese. Comparações ("mais que todos juntos") só com número da
ferramenta. Subagente gerado de novo, 355 testes. Reteste (pergunta 35) só após
reiniciar o Claude Code. [[agente-sem-chave-de-api]].

## [2026-11-06] test | Reteste da regra 12 (perguntas 35 e 40)
Números iguais à CLI nas duas (material 9.842.265,66, MOI0012 36,5%, OS 1546746
1,83 mi; lead time 231 OS, média 2,2, mediana 0,0, p90 9,2, AGINSP 80,5%). Regra 12
ok: nenhuma causa afirmada sem dado, nenhuma comparação de cabeça; hipóteses (baixa
concentrada em 09/10; sem consumo de jul. a nov./2026) marcadas. Regras 10 e 11 ok.
[[agente-sem-chave-de-api]], [[estado-do-projeto]].

## [2026-11-06] fim | Fim de sessão
Reteste da regra 12 commitado (`1d7deac`) e com push (usuário). Estado: agente
`analise-os` estável nas perguntas 33-40. Próximo sugerido: `tests/evals/` com 33-40
(não iniciado). Pendentes: chave do Claude e chave de gerente (usuário); prioridade,
significado de tipos e status, guia da Fase 1 (consultor). [[estado-do-projeto]].

## [2026-11-10] code | 5ª análise: MTBF e MTTR
Decisão do usuário: duas bases separadas (OS corretivas e paradas da ASSETSTATUS);
reparo pela OS = actstart → actfinish. `analysis/reliability.py`,
`fetch_downtime_histories` (período + histórico por assetnums), CLI `reliability`,
ferramenta `analyze_reliability` na receita. 367 testes. Validação real bloqueada:
BMXAA10147E (usuário da chave voltou a idioma PT). [[estado-do-projeto]],
[[prompts-de-teste]].

## [2026-11-10] test | MTBF/MTTR com dados reais
Idioma da chave corrigido (EN). 1 ano: 907 corretivas (igual à reincidência), MTTR
média 21,4 h × mediana 1,03 h; MOI0001 conferido à mão (MTBF 16,6 d, MTTR 1,25 h).
Paradas: 0 no último ano; 2023 ACI1020 0,67 h PCE (bate com o gravado), 8
repetidas removidas. Achado: actstart ≈ reportdate e OS fechadas semanas depois
inflam a média (OS 1567877: 818 h de relógio, 2 h apontadas): descrição da
ferramenta pede mediana junto; pergunta ao consultor. [[estado-do-projeto]].

## [2026-11-10] test | Pergunta 37 no subagente (MTBF/MTTR do MOI0001)
Após reiniciar o Claude Code. analyze_reliability com assetnum=MOI0001: 22 CO,
MTBF 16,6 d, MTTR média 1,25 h, mediana 1,0 h, p90 1,95 h (igual à conferência
manual). Bases separadas; sem paradas → "site pode não registrar", certo. Falhas só
de nov./2025 a mar./2026, motivo dado como hipótese (regra 12 ok). 367 testes.
[[prompts-de-teste]], [[estado-do-projeto]].

## [2026-11-10] query | Pendências de desenvolvimento
Levantamento salvo no topo de [[estado-do-projeto]]: sem dependência (evals 33-40,
CLI `call_tool`, Assistente Geral, plataforma SaaS: auth, multi-tenant, cofre, api e
portal, audit) e bloqueado (chaves e Log Level com o usuário; prioridade, tipos,
status, MTTR e guia da Fase 1 com o consultor). Recomendação: evals, depois auth +
multi-tenant.

## [2026-11-13] code | Assistente Geral (roteador)
Usuário pediu o roteador antes dos evals. `agents/router.py` (grafo LangGraph, `handoff`
para os especialistas, resposta direta sem dados, histórico limpo) e receita
`GENERAL_ASSISTANT` em `recipes.py`. 6 testes novos (373 no total). Página
[[assistente-geral-roteador]]; [[estado-do-projeto]] atualizado.

## [2026-11-13] test | Assistente Geral simulado no Claude Code
Sem chave de API: sessão principal como roteador (prompt real), `handoff` = subagente
`analise-os`. 9 perguntas: 6 diretas (cumprimento, conceito, escrita, fora do escopo,
ambígua, injection) e 3 com dados (reincidência, pedido misto, continuação de MTTR),
números conferidos com a CLI. Histórico limpo validado. Tabela em
[[assistente-geral-roteador]].

## [2026-11-16] code | `crewid` no QUERYWORKORDERS
Feedback da Itambé (teste no claude.ai): equipe fica em `WORKORDER.crewid`
(ELETRICA, INSTRUM, PCM-ELE), não em `persongroup`. Script ganhou campo `crewid`
(também no padrão) e filtro de lista; allowlist, teste novo (374), README e
INSTALACAO (16 variáveis). Falta reinstalar em homologação e validar via MCP.
[[estado-do-projeto]], [[ferramentas-maximo]].

## [2026-11-16] test | `crewid` validado via MCP
Reinstalado em homologação. Primeiro BMXAA10147E (usuário da chave voltou para PT) e
filtro recusado pelo pod (schema antigo, 15 parâmetros) até o reload. Depois: 16
parâmetros; 3 equipes = 188 OS (142/32/14), minúsculo igual, inexistente 0, 21 valores
`too_many_values`, `text=LUBRIFICAÇÃO` + equipes = 9. [[estado-do-projeto]],
[[ferramentas-maximo]].

## [2026-11-16] code | Backlog agrupa equipe por `crew_field`
`crew_field` por cliente (`persongroup` padrão, Itambé `crewid`); relatório `by_crew` +
`crew_field`; descrição de `analyze_work_order_backlog` ajustada. Rodado com dados
reais: 7.045 abertas, soma das equipes bate; equipe LUBRIFIC com 1.135 (levar ao
cliente). 376 testes. [[estado-do-projeto]].

## [2026-11-16] test | `include_specs` do QUERYASSETS via MCP
Dados de placa (ASSETSPEC) com `include_specs=Y` (commits `7eff378`, `46ba17c`).
MCA0957 → 24 specs com unidade e nulos; página de 50 ok; `page_size=51` →
`out_of_range`; sem a opção, sem `assetuid`/`specs`. **Pendente:** `specs_truncated`
não chega (schema da MCP Tool no Maximo provavelmente anterior a `46ba17c`; recolar e
retestar). `apischema` com nome `ROUTERESP_*` dá 500 (`mosInfo` null): só aceita
estrutura de objeto. Usuário da chave voltou para PT (BMXAA10147E), corrigido. Chave
apareceu de novo em log colado: troca recomendada, não confirmada. README do script
(checklist), [[estado-do-projeto]], [[ferramentas-maximo]], [[mas-mcp-server]].


## [2026-11-17] test | `specs_truncated` chega via MCP
`script_queryassets` com MCA6477 e `include_specs=Y`: 23 specs (SIEMENS
1LA9083-4HB90, 1710 rpm, 1,6 A, IP55, rolamentos 6004 ZZ C3) e `"specs_truncated":
false`. Schema recolado resolveu; confirmada a filtragem pelo response schema
([[mas-mcp-server]]). Pendência fechada em CLAUDE.md, [[estado-do-projeto]],
[[ferramentas-maximo]] e README do script.

## [2026-11-17] code | Descrição longa da OS no QUERYWORKORDERS
Pedido do usuário. `description_longdescription` aceito em `fields` (fora do padrão);
com ele `page_size` máx 50, igual ao `QUERYJOBPLANS`. Sem variável nova nem mudança
de schema. Allowlist, teste, README e INSTALACAO (seção de atualização). 389 testes.
Falta instalar e testar via MCP. [[estado-do-projeto]], [[ferramentas-maximo]].

## [2026-11-17] test | Descrição longa da OS via MCP
Reinstalado em homologação (antes, BMXAA10147E: usuário da chave em PT de novo,
trocado para EN). CO de 1 ano = 812 OS, página padrão 50, texto com acento ok, OS sem
texto `null`; `wonums` sem datas ok; `page_size=51` → `out_of_range`. Achado: texto
das OS de checklist traz `Mel/Imp/Imi/Prio`, provável regra da escala de prioridade
(confirmar com o consultor). [[estado-do-projeto]], [[ferramentas-maximo]].

## [2026-11-17] ingest | Guia de levantamento da Fase 1 (Itambé)
Original em `raw/guia-levantamento-fase1-itambe-2026-11-16.docx`. Resumo e cobertura
das 17 perguntas em [[guia-levantamento-fase1]]; ponteiro em [[itambe-cimentos]];
[[estado-do-projeto]]. Preventivas (perguntas 1-3) confirmam `QUERYPMS` + `pmnum`.

## [2026-11-17] code | Preventivas: QUERYPMS e pmnum no QUERYWORKORDERS
`QUERYPMS` novo (cadastro de PM, vencimento por `coalesce(extdate, nextdate)`, ativas
por padrão); `QUERYWORKORDERS` com filtro `pmnum` (17 parâmetros), campos `pmnum`,
`pmduedate`, `jpnum` e campo do cliente `modalidade` (checado no dicionário de dados).
Config do cliente: `preventive_worktypes`, `week_start`. Receita regra 13. 416 testes.
Falta instalar. [[estado-do-projeto]], [[ferramentas-maximo]].


## [2026-11-17] test | Preventivas via MCP
`QUERYPMS` funcionando (15 parâmetros, filtros, vencimento por `coalesce(extdate,
nextdate)`, `modalidade`, erros `invalid_status`/`invalid_range`). `QUERYWORKORDERS`
devolve `pmnum`, `pmduedate`, `jpnum`, `modalidade`, mas o MCP ainda lista 16
parâmetros, sem o filtro `pmnum`. Achado: 4138 de 7037 PMs ativas vencidas (nextdate
desde 2007); confirmar com consultor. [[estado-do-projeto]].

## [2026-11-17] test | Filtro `pmnum` do QUERYWORKORDERS via MCP
Reteste: ferramenta com 17 parâmetros. `pmnum=MSA0_100` traz só a OS 1633892
(`pmduedate`, `jpnum` PTCTS7, `modalidade` PF); lista, PM inexistente e falta de datas
ok; corretivas com `pmnum` nulo. Achado: OS preventivas recentes quase todas sem
`pmnum`. `QUERYPMS` com `status=ACTIVE` explícito = 0 (código do cliente é `ATIVO`).
Páginas: [[estado-do-projeto]], [[ferramentas-maximo]].

## [2026-11-17] commit | Preventivas commitadas e fim de sessão
`f9e2391` (QUERYPMS, filtro `pmnum`, allowlist, receita, config, testes) e `624b49d`
(docs e wiki); push feito pelo usuário. [[estado-do-projeto]] ganhou seção "Onde
paramos" com a lista de pendências (consultor, cumprimento de preventivas, perguntas
do guia sem ferramenta, evals, grafo real).

## [2026-11-18] feature | `tests/evals/` e motor de evals
`src/maximo_agents/evals/` (casos TOML, conferência determinística, runner sobre o
grafo real, CLI) e `tests/evals/cases.toml` com 30 casos (p33-p40, guia 1-17, roteador).
Checagem de números ancorados nos resultados das ferramentas. `default` nos schemas das
análises. 449 testes. Falta rodar com LLM real. [[estado-do-projeto]],
[[prompts-de-teste]].

## [2026-11-18] test | 1º run real dos evals: sem crédito na Anthropic
Chave do Claude preenchida no `.env` e válida, mas conta sem crédito (400). Casos
`p33-backlog` e `g01-mps-semana` com `claude-sonnet-5-5`: 0/2 por isso. Antes, erro do
gateway: modelo recusa `temperature` fixa; `llm_temperature` virou opcional (`None` =
não envia). MCP do Maximo ok. 450 testes. [[estado-do-projeto]].

## [2026-11-18] feature | Análise de OS atrasadas (guia 4)
`analysis/overdue.py`, config `[overdue]` (status AGINSP/AGEXEC/EMAND, `targstartdate`
a confirmar, tolerância 7), ferramenta `analyze_overdue_work_orders`, CLI `overdue`,
evals `g04` e `g04b`. Dá total atrasado e além da tolerância (as duas leituras do
guia). 473 testes. Sem dado real: Maximo voltou a recusar com BMXAA10147E (idioma PT
do usuário da chave). [[estado-do-projeto]], [[guia-levantamento-fase1]].

## [2026-11-18] test | Atrasadas com dados reais
Idioma EN de volta. 2336 OS nos status AGINSP/AGEXEC/EMAND: 2049 atrasadas (87,7%),
2031 além de 7 dias, mediana 288 d. `targstartdate` 90% preenchido × `schedstart` 42%:
mantido `targstartdate`. OS 949366 e 1002188 conferidas à mão. Dúvida ao consultor:
MS em EMAND há meses. [[estado-do-projeto]].

## [2026-11-18] code | Análise de OS emitidas × executadas (pergunta 7 do guia)
`analysis/issued_executed.py` + `fetch_issued_and_finished` + ferramenta
`analyze_issued_vs_executed` + CLI `issued-executed`. Coorte (emitidas no mês pelo
`reportdate`: executadas hoje e no próprio mês) e fluxo (terminadas no mês pelo
`actfinish`), por equipe ou tipo. Canceladas fora (PREVCAN tem `actfinish`). Validado
com dado real (out/2026: 546 emitidas, 130 executadas, 24,0%). Evals `g07` e `g07b`.
484 testes. Dúvida ao consultor: qual leitura o BI usa. Ver [[estado-do-projeto]],
[[guia-levantamento-fase1]].

## [2026-11-18] code | Emitidas × executadas por modalidade (pergunta 8 do guia)
`modality_field` opcional na config do cliente (Itambé: `modalidade`), buscado junto
com as OS emitidas/terminadas; `group_by=modality` na ferramenta e na CLI. Dado real:
campo vazio em 49% das OS de 12 meses (quase todas MS), 64% em out/2026. Eval `g08`
sem `gap`. 489 testes. Correção: homologação só é quase vazia em mai–ago/2026.

## [2026-11-18] synthesis | Perguntas ao consultor consolidadas
Nova [[perguntas-consultor]]: 22 dúvidas (10 do guia + achados nos dados), em ordem do
que bloqueiam. Doc para enviar (claude.ai, privado até compartilhar) com coluna
Resposta. [[estado-do-projeto]], [[guia-levantamento-fase1]].

## [2026-11-18] decision | Respostas do consultor (itens 1 a 14)
Respostas no doc compartilhado, registradas em [[perguntas-consultor]]. Homologação =
cópia de produção de ~abr/2026; `targstartdate` confirmado; MS em EMAND e PMs vencidas
= processo antigo (fica no indicador); modalidade = campo; cumprimento de preventivas =
concluídas ÷ (concluídas + pendentes); "setor" não existe; designação = mão de obra
planejada; SR padrão com `ownergroup`; fornecedor na ordem de compra; specs em CV ou
kW. Suposições nossas (consultor não soube): emitidas × executadas pela coorte
(`[issued_executed] measure = "pct_executed_now"`) e cumprimento pelos tipos
preventivos, não por `pmnum`. Abertos: tolerância, período do cumprimento, origem das
HH, itens 15 a 22. 491 testes. [[estado-do-projeto]].

## [2026-11-18] code | Cumprimento de preventivas (8ª análise)
`analysis/preventive_compliance.py` + `fetch_preventive_work_orders` + ferramenta
`analyze_preventive_compliance` + CLI `preventive-compliance`. Tipos preventivos
emitidos no mês, concluídas ÷ (concluídas + pendentes), outros status fora; config
`[preventive_compliance]`. Eval `i07`. 501 testes. Validação real bloqueada:
`BMXAA10147E` (idioma do usuário da chave em PT). [[estado-do-projeto]].

## [2026-11-18] test | Cumprimento de preventivas validado com dados reais
Idioma da chave de volta em EN. Jan–mar/2026: 92,7%, 61,7%, 63,3%. Conferido no
Maximo: mar 988 concluídas; ELETRICA 452 pendentes. APROG (2818 em mar) fica fora da
fórmula: pergunta 23 nova ao consultor ([[perguntas-consultor]], também no doc).

## [2026-11-18] code | Designação, especificação e SS (perguntas 6, 10, 13-14)
`QUERYWORKORDERS` filtro `laborcode` (mão de obra planejada, WPLABOR). `QUERYASSETS`
filtro por especificação (`spec_attribute`, `spec_min`, `spec_max`, `spec_unit`) com
conversão CV/kW/HP/W/MW e V/kV no SQL. Script novo `QUERYSRS` (SR: status,
`ownergroup`, histórico de status, OS geradas). Allowlist, receita (regras 14-16),
subagente, evals (g06, g10, g13, g14). 527 testes. Falta instalar no Maximo.
[[estado-do-projeto]], [[ferramentas-maximo]], [[guia-levantamento-fase1]].

## [2026-11-18] session | Fim de sessão: instalação adiada para 2026-11-19
Usuário reinstala `QUERYWORKORDERS`/`QUERYASSETS` e instala `QUERYSRS` amanhã; depois
reiniciar o Claude Code, validar via MCP, commitar e testar o subagente. Roteiro em
"Onde paramos" de [[estado-do-projeto]]. Mudanças ainda não commitadas.

## [2026-11-19] test | Perguntas 6, 10, 13-14 instaladas e validadas via MCP
Spec em CV e kW: mesmos 40 motores (ok). `laborcode` roda, falta código real.
`QUERYSRS`: busca e OS geradas ok; `include_history` com BMXAA4176E (TKSTATUS sem
`OWNER`), corrigido conferindo campos no dicionário. `ownergroup` vazio: Itambé usa
`ITCOWNERGROUP`; script lê o primeiro existente, nome na resposta igual. Commits
`c5b36cb`, `a675bfe`. Falta recolar `QUERYSRS` e conferir. [[estado-do-projeto]].

## [2026-11-19] test | QUERYSRS recolado: histórico e itcownergroup ok
SR 10200: NOVO → AGAPROV → EMAND → SOLUC → FECHADO. TKSTATUS sem owner/ownergroup.
Grupos DEM-PCM, DEE-PCM, DRB-PCM, DPROD-PCM, DPROD-CL; filtro conferido à mão (27).
Status pendentes para a pergunta 13: confirmar com o consultor. [[estado-do-projeto]].

## [2026-11-19] test | Subagente analise-os com as ferramentas novas
6 perguntas de gerente (atraso, emitidas × executadas por equipe/modalidade,
cumprimento, SS, motores por potência, OS por colaborador): números conferidos com
o Maximo e à mão. Falhas: agente generalizava a unidade da POTENCIA ("em kW"; 33 de 44
em CV) e tabela de emitidas sem as canceladas (percentual não fechava). Receita: regra
16 reforçada e regra 17 nova; retestes ok. [[estado-do-projeto]].

## [2026-11-19] code | QUERYMETERREADINGS (medidores e Monitoramento de Condições)
Script novo (pedido do usuário): leituras de MEASUREMENT (padrão) ou METERREADING
(`reading_type=continuous`), datas obrigatórias, mesmos nomes de saída nos dois tipos,
`meters` (unidade) e `points` (limites) da página, campos conferidos no dicionário de
dados. Allowlist em `DORMANT_TOOLS` até confirmar uso na Itambé. Falta instalar.
[[ferramentas-maximo]], [[estado-do-projeto]].

## [2026-11-19] test | QUERYMETERREADINGS instalado e funcionando via MCP
Instalação: idioma EN no usuário da chave (`BMXAA10147E`) e variável `matername`
trocada por `metername`. Filtro `metername` ok (1, 2 valores, inexistente). Itambé:
3581 leituras/ano em MEASUREMENT (aferição de balança, resistência de rotor; tipo
`CALIBRE`; limites dos pontos 0), zero em METERREADING. Fica em `DORMANT_TOOLS`.
Correção: `fields` sem `pointnum` esvaziava `points`; `key_fields` por tipo de leitura
(measurement inclui `pointnum`). 560 testes, Ruff limpo. Falta recolar.
[[ferramentas-maximo]], [[estado-do-projeto]].

## [2026-11-19] test | QUERYMETERREADINGS recolado (key_fields)
`fields=reading` em measurement traz `pointnum` nos itens e `points` completo (antes
vazio). Total jan–abr/2026 = 1425. `fields_unavailable=["delta"]` no padrão (esperado).
Limites não são todos 0: MCE393/MCE394 (escova do MCA0617) com lowerwarning 30 e
loweraction 24, upper 0 (0 = sem limite, script não converte em null). Páginas:
[[estado-do-projeto]], [[ferramentas-maximo]].

## [2026-11-19] fix | QUERYMETERREADINGS: limite 0 vira null
Maximo grava 0 nos limites não configurados do MEASUREPOINT (MCE393: upper 0, lower
30). `clear_zero_limits` devolve `null`, como o schema e a allowlist já descreviam.
Teste novo; 561 testes. Falta recolar no Maximo. Páginas: [[estado-do-projeto]].

## [2026-11-19] sessão | Fim: estado registrado
"Onde paramos" do [[estado-do-projeto]] reescrito: reteste de `key_fields` ok,
limite 0 → `null` commitado (`6ed9b57`, sem push), pendente recolar e retestar MCE393.

## [2026-11-23] test | QUERYMETERREADINGS: limite 0 → null recolado e conferido
`assetnum=MCA0617`, mai/2025–abr/2026: 414 leituras; pontos 2987 (MCE393) e 2988
(MCE394) com `upperwarning`/`upperaction` `null`, `lowerwarning` 30, `loweraction` 24.
MCE393/MCE394 são `metername` (filtro `pointnum` usa 2987/2988). Páginas:
[[estado-do-projeto]].

## [2026-11-24] feat | laborcode: designações (ASSIGNMENT) além da mão de obra planejada
Teste via MCP com códigos reais: WPLABOR só tem `003120` (59 OS de 2024, OS 1100135
conferida à mão); `3120` = 0 (zeros à esquerda contam); nada depois de nov/2024.
Usuário: a Itambé designa na aba Designações. Filtro `laborcode` passa a ler WPLABOR e
ASSIGNMENT (OS ou tarefa, 4 `exists`); allowlist, receita (regra 15), subagente, README,
INSTALACAO. 562 testes. Falta recolar e commitar. Páginas: [[estado-do-projeto]],
[[perguntas-consultor]], [[guia-levantamento-fase1]].

## [2026-11-24] sessão | Fim: continuar amanhã
Estado no "Onde paramos" do [[estado-do-projeto]]. Retomar: usuário recola
`QUERYWORKORDERS` (INSTALACAO, seção 2026-11-24) e manda OS com alguém na aba
Designações + código; testar (e 1 ano, tempo); commitar. Teste via `mcp/session.py`
(`open_maximo_session`) se o MCP `maximo` do Claude Code seguir sem abrir.

## [2026-11-25] test | laborcode com designações (ASSIGNMENT) recolado e conferido
Via MCP: `laborcode=003120` → 70 OS em mai/2024–abr/2025 (59 WPLABOR + 11 designações)
e 7 em mai/2025–abr/2026 (antes 0; inspeções MS de painel CLP/SDCD). OS 1553920
conferida à mão pelo usuário na aba Designações. MCP `maximo` do Claude Code abriu.
Commitado. Páginas: [[estado-do-projeto]], [[ferramentas-maximo]],
[[perguntas-consultor]], [[guia-levantamento-fase1]].

## [2026-11-25] decisão | Próxima fase: LLM real e portal
Usuário: testar com LLM real e com o portal no ar. Conta da Anthropic ainda sem
crédito; `.env` sem `LLM_PROVIDER`/`LLM_MODEL`. Portal não existe (`api/`, `auth/`,
`audit/` vazios); usuário pediu para não começar ainda. Páginas: [[estado-do-projeto]].

## [2026-12-04] test | Consumo de tokens e custo (Claude Code como LLM)
Conta da Anthropic sem crédito (até `count_tokens` dá 400). Usuário pediu para o Claude
Code simular o LLM: grafo real com modelo roteirizado, 37 perguntas (33 evals + 4 para
ferramentas sem caso), 16 ferramentas com dados reais. Usuário da chave do Maximo voltou
para PT (BMXAA10147E) e foi corrigido pelo usuário. Estimativa: 1,29 M tokens de
entrada, 21 mil de saída; Opus 5.5 US$ 5,59 sem cache (US$ 0,15/pergunta), US$ 1,05
com cache quente. Prefixo fixo de ~19 mil tokens por pedido (ferramentas ~17,5 mil).
Páginas: [[teste-consumo-tokens]], [[estado-do-projeto]].

## [2026-12-04] infra | VM de produção na Oracle Cloud (multi-cliente)
Usuário criou `maximo-agents-prod` no free tier da OCI: 2 OCPU, 12 GB, 50 GB (ARM,
Ubuntu 26.04); aumentar se precisar. Sem VM de homologação. A VM vai servir vários
clientes, não só a Itambé. Deploy key só de leitura cadastrada; repo clonado, `uv sync`
ok, 562 testes passam; VM alcança o MCP da Itambé (405 sem chave). Pendências
multi-cliente listadas. Páginas: [[vm-oci]], [[estado-do-projeto]].

## [2026-12-04] infra | VM: `.env`, conexão com o Maximo e conta
`.env` criado na VM (Itambé, sem LLM, `chmod 600`). `check_connection`: 10
ferramentas; `analysis backlog`: 7165 OS abertas, lidas em 25 s. Conta em Pay As You
Go com alerta; IP público reservado; SSH aberto para qualquer IP por decisão do usuário
(colegas futuros), com chave por pessoa e fail2ban. Páginas: [[vm-oci]],
[[estado-do-projeto]].

## [2026-12-04] infra | VM: SSH conferido e fail2ban
`sshd -T`: só chave (senha e kbd-interactive desligados, root `prohibit-password`).
fail2ban instalado com jail `sshd` (backend systemd, 5 erros/10 min = 1 h). Usuário não
quer login por senha. Páginas: [[vm-oci]].

## [2026-12-07] query | Viabilidade de ferramenta de inspeções
Pedido do usuário. Via MCP: `MXAPIINSPFORM`/`MXAPIINSPRESULT` existem; rota INSP N5
(OS 1633980, PRODUCAO) com filhas por ativo desde 27/11/2026, planos `PTINSP*` sem
tarefas; OS `CPG` "NÃO CONFORME" como follow-up. Desenho `QUERYINSPECTIONS`, riscos e
alternativa pelas OS `CPG`. Nada escrito. Páginas: [[ferramenta-inspecoes]],
[[estado-do-projeto]].

## [2026-12-07] code | Script QUERYINSPECTIONS (resultados e respostas de inspeção)
Escopo do usuário: resultados dos formulários e respostas às perguntas. Script em
`maximo_scripts/queryinspections/` (INSPECTIONRESULT; respostas de INSPFIELDRESULT com
textos de INSPQUESTION/INSPFIELD; nome do INSPECTIONFORM), allowlist (`DORMANT_TOOLS`),
README, INSTALACAO, schema, testes (587). Não instalado, não commitado. Páginas:
[[ferramenta-inspecoes]], [[estado-do-projeto]].

## [2026-12-07] test | QUERYINSPECTIONS via MCP
Instalado pelo usuário. Filtros, `wonums` (rota 1633980), respostas, `action_required`,
paginação e erros ok; 422 resultados/ano. Não conformidade → `fupobjectid` = OS `CPG`
"NÃO CONFORME" (ciclo confirmado). Erro: variável `inspformum` (falta `n`) no Maximo,
filtro por formulário recusado; recriar. Páginas: [[ferramenta-inspecoes]],
[[estado-do-projeto]].

## [2026-12-07] teste | QUERYINSPECTIONS retestado: variável ainda `inspformum` no MCP, filtro por formulário ignorado; `fields=form_name` dá unknown_field

## [2026-12-07] teste | QUERYINSPECTIONS: filtro `inspformnum` validado via MCP
Variável recriada pelo usuário. Último ano: 422 resultados sem filtro; `inspformnum=1138`
→ 5 (RG02 - Regueira), `XYZ999` → 0. Falta Log Level `ERROR` e commit.
Página: [[estado-do-projeto]], [[ferramenta-inspecoes]].

## [2026-12-07] query | Inspeções por formulário e MB01 (1102)
425 resultados / 32 formulários em 2 anos; poucos com respostas. MB01: 34 resultados,
49 itens não conformes, 42 OS de acompanhamento. `actionrequired` não serve para contar
não conformidade (cai em campos de acompanhamento); usar Estado = "Não conforme".
Perguntas de acompanhamento explicam `Mel/Imp/Imi/Prio`. Página: [[ferramenta-inspecoes]].

## [2026-12-08] código | Multi-cliente: Postgres com RLS, OCI Vault e contexto do cliente
Decisão do usuário: camada + banco + Vault já. Criados `tenancy/`, `db/` (bootstrap,
migração 0001, RLS), `vault/`, CLI de admin; sessão do Maximo com limite e auditoria;
LLM por cliente; `--tenant/--user` nas CLIs. 637 testes (23 de isolamento em Postgres
temporário). Nova página [[multi-cliente]]; atualizadas [[vm-oci]],
[[estado-do-projeto]] e índice. Não commitado.

## [2026-12-08] operação | Multi-cliente ligado na VM (Postgres + OCI Vault)
Postgres 18.7 na VM (só 127.0.0.1), bootstrap, senhas sem eco direto no `.env`, migração
0001. OCI: compartimento `maximo-agents`, vault, chave HSM AES, dynamic group, policy
(`manage secret-family`, `use vaults`, `use keys`), `OCI_AUTH=instance_principal`.
404 `NotAuthorizedOrNotFound` ao gravar: chave mestra fora do compartimento; recriada.
Itambé + 1 gerente cadastrados; `check_connection --tenant itambe`: 11 ferramentas.
Páginas: [[multi-cliente]], [[vm-oci]], [[estado-do-projeto]].
Conferido depois: `analysis backlog --tenant itambe` (7165 abertas, 26 s, igual ao `.env`)
e `audit_events` com `script_queryworkorders`, só nomes dos argumentos, `ok`, ~330-390 ms.
`MAXIMO_MCP_URL` e `MAXIMO_API_KEY` removidas do `.env` da VM (decisão do usuário); só
modo `--tenant` lá; `check_connection --tenant itambe` ok (11 ferramentas).

## [2026-12-08] código | Backup diário do Postgres no OCI Object Storage
`db/backup.py` (`pg_dump -Fc`, senha por `PGPASSWORD`, envio com `if-none-match`),
autenticação OCI em `config/oci.py`, timer systemd 03:15. Bucket `maximo-agents-backup`
no compartimento do projeto, retenção 30 dias, VM só com OBJECT_CREATE/INSPECT. Tropeço:
regra de ciclo de vida recusada com o bucket fora do compartimento. Validado na VM: envio,
restauração num banco à parte (1 cliente, 1 gerente, 58 auditorias), timer ativo.
Dependabot: 30 alertas do `filelock` (dev) resolvidos com 4.3.3 (`930757e`), PR #1 fechado.
Páginas: [[multi-cliente]], [[vm-oci]], [[estado-do-projeto]].

## [2026-12-08] sessão | Fim do dia: estado e pendências consolidados
"Onde paramos" de [[estado-do-projeto]] com o que foi feito (multi-cliente e backup na VM,
Dependabot) e lista única de pendências (produção, LLM, Maximo, consultor).
