# Instalação do QUERYINSPECTIONS no Maximo (passo a passo)

Ambiente: homologação Itambé (MAS 9.2, Maximo Manage). Mesmo roteiro do
[QUERYWORKORDERS](../queryworkorders/INSTALACAO.md); aqui só o que muda. Tempo
estimado: 30 min + até 10 min de polling do MCP Server.

Regra do projeto: o conteúdo colado no Maximo é **exatamente** o do repositório.

**Caracteres invisíveis:** digitar à mão o nome do script e das variáveis; copiar
código, schema e descrições do arquivo aberto no editor de texto (não do preview,
chat ou terminal). O passo 5 confere `u200b`.

## 0. Antes de começar

- Usuário com acesso ao app **Automation Scripts** (em homologação: MAXADMIN).
- Usuário da `apikey` com READ no app **WOTRACK** (já tem) e idioma EN (BMXAA10147E).
- Abrir no editor `maximo_scripts/queryinspections/QUERYINSPECTIONS.py` e
  `maximo_scripts/queryinspections/response_schema.json`.
- Anotar o commit instalado (`git log -1 --oneline`).
- Separar para o teste: a OS de uma inspeção já preenchida (ex.: filha da rota
  1633980) e o número do resultado (tela do resultado de inspeção).

## 1. Criar o script (wizard)

Automation Scripts → **More Actions → Create → Script** (sem launch point).

| Campo | Valor |
|---|---|
| Script | `QUERYINSPECTIONS` (digitar) |
| Description | `Read-only inspection results and answers: date range, wonums or resultnums, filters, paging, total.` |
| Script Language | `python` (se não houver, `jython`) |
| Log Level | `DEBUG` (só durante a validação) |
| Active? | marcado |
| Allow Invoking Script Functions? | **desmarcado** |

**Next.** Criar **16 variáveis** (New Row), todas **IN**, **LITERAL**, **ALN**,
Binding Value `*`, nome digitado em minúsculas. Nomes e descrições: tabela
"Variáveis" do [README](README.md) (copiar do arquivo no editor).

**Não criar `authapp` nem `authsigoption`** (a permissão é checada no código).

**Next.** Colar **todo** o `QUERYINSPECTIONS.py` em Source Code. **Create**. Erro de
compilação: copiar a mensagem e parar.

## 2. Response Schema

Abrir o script (aba Main), colar `response_schema.json` em **Response Schema**. **Save**.

## 3. Publicar como ferramenta MCP

**More Actions → Add/Modify MCP Tool**:

| Campo | Valor |
|---|---|
| Title | `Query inspection results` |
| Processing notes | `Always pass date_from and date_to, except when looking up specific wonums or resultnums. Use "*" for unused parameters. Read "total" for counts; never count items of a single page. If "has_more" is true, request the next page or narrow the filters.` |
| Read only? | marcado |
| Destructive hint? | desmarcado |
| Query API as a response? | desmarcado |
| Active? | marcado |

**OK** e **Save**.

## 4. Liberar no Claude Code

Nada a fazer: `script_queryinspections` já está na allowlist do repositório
(`src/maximo_agents/mcp/allowlist.py`), fora dos agentes até a validação.

## 5. Conferir no Manage e no MCP

- `https://<host-do-manage>/maximo/api/oas?aitools=1`: `script_queryinspections`
  aparece, **16** parâmetros, sem `u200b`, sem `authapp`/`authsigoption`.
- Depois de 10 min: `uv run python -m maximo_agents.mcp.check_connection`
  (11 ferramentas).

## 6. Chamadas de teste

Rota de inspeção N5 (OS mãe), com respostas:

```json
{"wonums": "1633980", "include_answers": "Y"}
```

Esperado: um item por formulário preenchido, `form_name`, `answers` com pergunta e
resposta iguais às da tela; `answers_truncated` = `false`.

Só não conformidades do último mês:

```json
{"date_from": "2026-11-01", "date_to": "2026-12-07", "action_required": "Y", "include_answers": "Y"}
```

Esperado: respostas não conformes com `fupobjectid` = OS `CPG` (se o follow-up vem do
formulário). Vazio: a Itambé não marca "Require Action" (me avisar).

Erro esperado: `{"date_from": "2026-11-01"}` →
`{"error": {"code": "required", "parameter": "date_to", ...}}`.

Me enviar as respostas.

## 7. Fechar

Log Level `ERROR`, **Save**. Me avisar o commit instalado.

## Se algo der errado

| Sintoma | O que fazer |
|---|---|
| `not_authorized` | Usuário da `apikey` sem READ no app WOTRACK. |
| `internal_error` | Erro no log do Manage (`QUERYINSPECTIONS failed: ...`). Avisar (provável nome de objeto ou atributo). |
| `total` 0 com inspeção existente | Ver o site do resultado e o `createdate`; mandar a linha de SQL do log (DEBUG). |
| `question` null nas respostas | Mandar `inspformnum`/`revision` do item: chaves do INSPQUESTION diferentes. |
