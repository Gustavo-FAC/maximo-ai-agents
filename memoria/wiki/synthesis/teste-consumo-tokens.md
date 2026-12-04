---
title: Teste de consumo de tokens e custo (Claude Code como LLM)
type: synthesis
sources: []
related: [[estado-do-projeto]], [[prompts-de-teste]], [[ferramentas-maximo]]
created: 2026-12-04
updated: 2026-12-04
---

# Teste de consumo de tokens e custo

**2026-12-04.** Conta da Anthropic sem crédito (até `count_tokens` dá 400), então o
Claude Code fez o papel do LLM dentro do grafo real (LangGraph, receitas, Toolbox,
allowlist, Maximo de homologação via MCP). Um modelo roteirizado devolveu as chamadas
que o LLM faria e gravou cada pedido que iria para a API. Resultados das ferramentas
reais; respostas finais escritas pelo Claude Code sobre esses resultados.

- 37 perguntas: 33 dos evals + 4 para as ferramentas sem caso (`queryjobplans`,
  `querywostatus`, `queryassetdowntime`, `querymatusage`). Cobre as 16 ferramentas
  (8 análises, 8 scripts), o roteador e as recusas. Data simulada: 2026-04-30.
- 68 pedidos ao LLM: ~1,29 M tokens de entrada e ~21 mil de saída (estimado).

## Achado principal

Cada pedido ao especialista carrega um prefixo fixo de ~19 mil tokens:
**definições das 16 ferramentas ≈ 17,5 mil** (44,5 mil caracteres de JSON + ~350 do
prompt de tool use da API) e prompt de sistema ≈ 1,7 mil. Isso é ~85% da entrada.
Resultados das ferramentas pesam pouco (mediana < 2 mil tokens); exceções: lista de
202 MPs da semana (~16 mil) e 90 OS do MOI0001 (~12 mil). Roteador: ~1,4 mil tokens
por pedido.

## Custo estimado (37 perguntas)

Preços US$/1M tokens (entrada/saída): Opus 5.5 4/20, Sonnet 5.5 2/10, Haiku 5.5
0,10/0,50. Cache: leitura Opus 0,20, Sonnet 0,10; gravação 1,25x.

| Modelo | Sem cache (código de hoje) | Média/pergunta | Cache por pergunta | Cache quente |
|---|---|---|---|---|
| Opus 5.5 | US$ 5,59 | US$ 0,151 | US$ 4,12 | US$ 1,05 |
| Sonnet 5.5 | US$ 2,80 | US$ 0,076 | US$ 2,06 | US$ 0,52 |
| Haiku 5.5 | US$ 0,14 | US$ 0,004 | US$ 0,11 | US$ 0,03 |

"Cache quente" = prefixo já em cache por outra pergunta (TTL 5 min). Por tipo:
pergunta com análise ≈ US$ 0,17 (Opus); 2 rodadas ≈ US$ 0,25; recusa ≈ US$ 0,085;
resposta direta do roteador ≈ US$ 0,013.

## Limites

- Tokens estimados por caracteres (3,2/token texto, 2,6/token JSON): ±25%.
- Raciocínio suposto (150 tokens por chamada de ferramenta, 300 por resposta).
- LLM real pode fazer mais rodadas (ex.: refazer busca com 0 resultados em g10/g13).
- Conversa com várias perguntas acumula histórico (só perguntas e respostas finais).
- Número exato: rodar `tests/evals/` com crédito, gravando `usage_metadata`.

## Alavancas (não aplicadas)

1. **Prompt caching** no gateway (`cache_control` no fim do system/tools): prefixo
   estável, maior ganho (~80% da entrada com cache quente).
2. Encurtar descrições das ferramentas (44,5 mil caracteres) ou expor só as
   ferramentas da pergunta.
3. Paginar listas longas menores (`page_size`) nos scripts.

Harness: `consumo.py` + `scenarios.py` + `answers.json` no scratchpad da sessão de
2026-12-04 (não versionado).
