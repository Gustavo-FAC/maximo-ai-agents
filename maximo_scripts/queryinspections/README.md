# QUERYINSPECTIONS

Consulta de resultados de inspeção (formulários do módulo Inspections do MAS) e das
respostas às perguntas, somente leitura. Pedido do usuário (2026-12-07): "consultar os
resultados dos formulários, consultar as respostas das perguntas". Contexto: rotas de
inspeção da Itambé em teste desde 27/11/2026 (OS INSP da equipe PRODUCAO, planos
`PTINSP*` sem tarefas) e OS `CPG` "NÃO CONFORME: <pergunta>". Viabilidade em
`memoria/wiki/synthesis/ferramenta-inspecoes.md`.

| Item | Valor |
|---|---|
| Script | `QUERYINSPECTIONS` (sem launch point) |
| Linguagem | Jython 2.7 (`python`) |
| Objetos | `INSPECTIONRESULT`; sob pedido `INSPFIELDRESULT` (respostas), `INSPQUESTION` e `INSPFIELD` (textos); `INSPECTIONFORM` (nome) |
| Permissão | READ no app `WOTRACK` (checada no código; ver "A confirmar") |
| Arquivos | `QUERYINSPECTIONS.py`, `response_schema.json`, `INSTALACAO.md` |
| Testes | `tests/unit/test_queryinspections.py` e `tests/unit/test_script_common.py` (bloco comum) |

## Descrição da ferramenta (colar no campo Description)

```text
Read-only inspection results and answers: date range, wonums or resultnums, filters, paging, total.
```

## Variáveis (aba Variables)

Todas: tipo **IN**, binding **Literal**, `literaldatatype` **ALN**, valor padrão `*`
(= não informado). Descrições com até 100 caracteres.

| Variável | Descrição |
|---|---|
| `date_from` | Start date, YYYY-MM-DD, inclusive. Required unless wonums or resultnums is given. |
| `date_to` | End date, YYYY-MM-DD, inclusive. Max 366 days after date_from. |
| `date_field` | Range date: createdate (default), statusdate, duedate. |
| `siteid` | Site IDs, comma-separated (max 20). |
| `resultnums` | Inspection result numbers, comma-separated (max 50). Dates optional when given. |
| `wonums` | Work orders (inspection or route parent), comma-separated (max 50). Dates optional. |
| `inspformnum` | Inspection form numbers, comma-separated (max 20). |
| `status` | Inspection result status values, comma-separated (max 20). |
| `assetnum` | Asset numbers, comma-separated (max 50). |
| `location` | Location codes, comma-separated (max 20). |
| `text` | Words that must all appear in the form name (max 5 words, 100 chars). |
| `action_required` | Y returns only results with answers flagged as requiring action. Default N. |
| `include_answers` | Y returns the answers of each result (question, response). Default N; max 50/page. |
| `fields` | Fields to return, comma-separated. Key fields always included. |
| `page` | Page number, starting at 1 (default 1). |
| `page_size` | Items per page, 1 to 500 (default 100). |

Campos aceitos em `fields`: `FIELD_TYPES` no script.

## Resposta

- Cada item = um resultado de inspeção (formulário preenchido) com `resultnum`,
  `orgid`, `siteid`, `inspformnum`, `revision` (sempre), os campos pedidos e
  `form_name` (nome da revisão do formulário).
- `include_answers=Y`: `answers` em cada item, uma linha por campo de resposta, na
  ordem do formulário (`groupseq` da pergunta, `sequence` do campo): `question`,
  `field`, `fieldtype`, `response` (1º não nulo de `txtresponse`, `numresponse`,
  `dateresponse`), `unit`, `comments`, `metername`, `actionrequired`, `fupobject` /
  `fupobjectid` (registro de follow-up, ex. OS), `enteredby`, `entereddate`.
- `action_required=Y`: só resultados com alguma resposta `actionrequired = 1`; com
  `include_answers=Y`, só essas respostas voltam.
- `fields_unavailable`: campos pedidos que este Maximo não tem.

## Garantias do script

- Somente leitura; `MboSet` com `DISCARDABLE` e `cleanup()` em `finally`.
- Valores só por bind; colunas de listas fixas (`LIST_FILTERS`, `FIELD_TYPES`).
- Intervalo de datas obrigatório (movimento), até 366 dias; dispensado só com
  `resultnums` ou `wonums` (máx 50 cada).
- `wonums` casa com a OS da inspeção (`referenceobject = 'WORKORDER'` e
  `referenceobjectid`) **ou** com a OS mãe da rota (`parent`).
- `text` procura no nome do formulário da mesma revisão (`exists` em INSPECTIONFORM).
- Permissão checada no código; sites autorizados sempre aplicados (sem `siteid`, os
  sites autorizados entram explícitos).
- Respostas lidas só dos resultados da página (já autorizados), por `orgid` +
  `resultnum`; até 3000 por chamada. Perguntas e campos dos formulários da página (todas
  as revisões, até 5000); casados por `orgid`, `inspformnum`, `revision` (só as chaves
  que o objeto tem no dicionário de dados). Acima dos limites, `answers_truncated`.
- Atributos conferidos no dicionário de dados (`getMaximoDD`) antes de ler.

## A confirmar na instalação

- App de permissão: `WOTRACK` foi escolhido porque os resultados são execução de OS
  (rotas). Se o gerente precisar ver inspeções sem acesso a OS, trocar pelo app de
  resultados de inspeção (ID do app a conferir em MAXAPPS).
- Se a Itambé marca a não conformidade como `actionrequired` (opção com "Require
  Action" no formulário). Senão `action_required=Y` volta vazio e a não conformidade
  só aparece no texto da resposta.
- Se as OS `CPG` "NÃO CONFORME" vêm do follow-up do formulário (`fupobjectid`).

## Bloco comum

Trecho entre `# --- BEGIN COMMON` e `# --- END COMMON ---` igual ao dos outros scripts.
`tests/unit/test_script_common.py` falha se divergir.

## Validar em homologação

- [ ] Ferramenta aparece no MCP com 16 parâmetros (`script_queryinspections`).
- [ ] Rota N5: `wonums=1633980` traz os resultados das OS filhas (ou da própria rota).
- [ ] `include_answers=Y`: perguntas e respostas iguais às da tela do resultado.
- [ ] `form_name` preenchido; revisão certa.
- [ ] `action_required=Y` acha as respostas não conformes; `fupobjectid` = OS `CPG`.
- [ ] Um mês por `createdate`: `total` igual ao app de resultados.
- [ ] Sem datas e sem chaves dá `required`; 367 dias dá `range_too_large`.
- [ ] Usuário sem READ no app de permissão recebe `not_authorized`.
