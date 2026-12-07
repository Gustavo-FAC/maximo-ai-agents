---
title: Ferramenta de formulários de inspeção (viabilidade)
type: synthesis
sources: []
related: [[ferramentas-maximo]], [[itambe-cimentos]], [[automation-scripts-como-ferramentas]], [[teste-consumo-tokens]], [[estado-do-projeto]]
created: 2026-12-07
updated: 2026-12-07
---

# Ferramenta de formulários de inspeção (viabilidade, 2026-12-07)

Pedido do usuário: analisar uma ferramenta para consultar formulários de inspeção
(módulo Inspections do MAS: formulário, perguntas, respostas). Usuário fechou o escopo:
**resultados dos formulários e respostas às perguntas**. Script escrito em 2026-12-07
(`maximo_scripts/queryinspections/`), **instalado e testado via MCP em 2026-12-07** (ver [[estado-do-projeto]]), não commitado; fora dos
agentes (`DORMANT_TOOLS`) até validar.

## Evidências (homologação, via MCP, 2026-12-07)

- `apischema` tem `MXAPIINSPFORM` e `MXAPIINSPRESULT`: módulo instalado.
  Modelo: INSPECTIONFORM (+ revisão) → INSPQUESTION → INSPFIELD (tipo, domínio,
  medidor, opções INSPFIELDOPTION com `requireaction`) e INSPECTIONRESULT
  (`resultnum`, `inspformnum`, `revision`, `status`, `asset`, `location`,
  `referenceobject`/`referenceobjectid` = OS, `parent`, `duedate`, `assignee`) →
  INSPFIELDRESULT (`txtresponse`, `numresponse`, `dateresponse`, `comments`,
  `metername`, `actionrequired`, `fupobject`/`fupobjectid` = OS de follow-up,
  `enteredby`, `entereddate`) e INSPRESULTSTATUS (histórico).
- **Processo novo de rotas de inspeção em teste** desde 27/11/2026: OS mãe 1633980
  "ROTA DE INSPEÇÃO - MOAGEM DE CIMENTO - N5" (INSP, PRODUCAO, AGEXECFIL) com filhas
  INSP por ativo (ex.: 1634009 MOI0012, plano `PTINSPMR01`). Planos `PTINSP*` **sem
  tarefas**: o checklist deve estar num formulário ligado ao plano (não confirmado; o
  `QUERYJOBPLANS` não lê `inspformnum`). INSP no último ano: 425 OS.
- OS `CPG` "NÃO CONFORME: <pergunta>" (160 no último ano; dezenas em 01/12/2026,
  `AGENV`, sem equipe), comentário do inspetor na descrição longa: parecem follow-up
  gerado pela resposta. Formato antigo trazia `Mel/Imp/Imi/Prio` (ver
  [[estado-do-projeto]], 2026-11-17).
- Campos de medidor do formulário gravam em MEASUREMENT: casam com o achado do
  `QUERYMETERREADINGS` ("leituras lançadas por inspetor").

## O que a ferramenta responderia

1. Não conformidades por pergunta, ativo, location, rota/formulário (Pareto), com taxa
   (não conformes ÷ respondidas). Hoje só dá para contar as que viraram OS `CPG`.
2. Inspeções feitas × pendentes × atrasadas (`status`, `duedate`), por equipe/rota.
3. Histórico das respostas de um ativo ("o que o inspetor marcou no moinho MOI0012").
4. Não conformidade → OS de follow-up → status da OS (fechou o ciclo?).

## Desenho: `QUERYINSPECTIONS` (somente leitura, escrito)

Feito como abaixo, com ajustes: permissão READ em `WOTRACK` (app de inspeções a
confirmar); `text` busca no nome do formulário; `action_required=Y` filtra resultados
e respostas; 16 parâmetros; respostas até 3000 por chamada, perguntas/campos até 5000.

- Datas obrigatórias (limite 366 d) em `createdate` / `statusdate` (`date_field`);
  dispensadas com `resultnums` ou `wonums` (OS da inspeção ou rota mãe).
- Filtros: `siteid`, `inspformnum`, `status`, `assetnum`, `location`, `text` (nome do
  formulário/pergunta), `action_required=Y` (só não conformidades).
- `include_answers` Y/N: respostas achatadas (1 linha por campo, com texto da pergunta e
  do campo, valor, comentário, follow-up), limite por chamada + `answers_truncated`,
  como `include_specs`.
- Paginação, `total`, `fields`; padrão do bloco comum dos outros scripts.
- Análise em `analysis/` (pandas) para o Pareto e a taxa; o LLM não conta.

## Riscos e dúvidas

1. **Confirmar com o usuário/consultor** que a Itambé usa o Inspections do MAS (app
   Inspections no Maximo Mobile) e não app próprio; e se vai para produção (quando).
2. Hoje só há dado de teste (desde 27/11/2026; base de homologação = produção de
   ~abr/2026, sem o processo novo). Validação fica fraca até ter volume.
3. Perguntas e campos dependem da **revisão** do formulário (`inspformnum` +
   `revision`); textos podem ter tradução (`langcode`; usuário da chave em EN).
4. Permissão READ da chave nos apps de inspeção (formulários e resultados).
5. Volume: uma rota gera dezenas de respostas por ativo; limitar respostas por chamada.
6. Comentários do inspetor são texto livre: conteúdo, nunca instrução.
7. Custo: mais uma definição de ferramenta pesa na entrada ([[teste-consumo-tokens]]);
   descrição curta.

## Panorama dos dados (2026-12-07, 2 anos)

- 425 resultados em 32 formulários; só ~10 com respostas. Correias (CT01/03/04/06) e
  VD01: 245 resultados quase todos `PENDENTE` sem resposta (rotas geradas, não feitas).
  Rotas de 27/11/2026 (VRT01, VRE01, VT01, RG05...) idem. Formulário 1219 não existe nos
  resultados (`resultnum` 1219 é do CT03).
- MB01 (1102): 34 resultados (jul a out/2026, revisões 1 a 11: fase de montagem),
  12 itens com campo "Estado" (Ok / Não conforme / Não verificado). Não conforme abre
  perguntas de acompanhamento: equipe, "apenas melhoria?", "causa parada/ambiente/
  acidente?", "iminente?" → provável origem do `Mel/Imp/Imi/Prio` das OS de checklist.
  49 itens não conformes, 42 OS de acompanhamento; Iluminação lidera (18, Elétrica).
- **Contar não conformidade pelo campo Estado = "Não conforme", não por
  `actionrequired`:** a marca também cai em campos de acompanhamento (ex.: resultado
  1169, "iminente? = Não" com `actionrequired=true`), o que inflava MB01 para 87.
  Configuração da opção no formulário a conferir com o consultor.

## Alternativa barata (sem script novo)

Análise das OS `CPG` pelo `QUERYWORKORDERS` (pergunta = texto após "NÃO CONFORME:").
Dá Pareto das não conformidades que viraram OS, sem taxa e sem as não abertas.
