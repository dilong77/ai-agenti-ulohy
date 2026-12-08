# No-code agent v n8n nad DB e-shopu (domáca úloha, lekcia 5)

Workflow: `eshop_agent_workflow.json` (import v n8n: Workflows → Import from File).

```
Chat → [Postgres] načítaj schému DB → [Set] otázka + schéma → [AI Agent] → odpoveď
                                                                 ├─ model: Ollama (qwen3.5:9b)
                                                                 ├─ pamäť: Simple Memory (6 správ)
                                                                 ├─ nástroj run_select: Postgres, 1 SELECT
                                                                 └─ nástroj Wikipedia
```

- **DB v predspracovaní:** schéma (tabuľky a stĺpce z `information_schema`) ide agentovi rovno do system promptu. Nemusí ju hľadať, takže potrebuje menej kôl a menej tokenov.
- **DB ako nástroj:** `run_select` – SQL napíše model sám (`$fromAI('sql')`), podľa otázky a schémy.
- **Druhý nástroj:** Wikipedia (bez API kľúča), na všeobecné informácie o značkách.
- **Bezpečnosť:** agent sa pripája ako rola `agent` s právom len `SELECT` (nie superuser). Ak model pošle DROP alebo DELETE, databáza ho odmietne sama, nezávisle od promptu.

## Spustenie
1. Postgres: `psql -U postgres -f seed.sql` (DB `ecommerce`, tabuľka `products`, 14 vymyslených produktov skutočných značiek, rola `agent`).
2. n8n: credentials **Postgres** (host `localhost`, DB `ecommerce`, user `agent`) a **Ollama** (`http://localhost:11434`). Prípadne pri importe priraď vlastné.
3. Otvor chat workflowu a spýtaj sa, napr.: *„Which brands do we have in the Electronics category, and what does Wikipedia say about the brand with the most products?"*

## Overené (n8n 2.50.8, Ollama 0.17.1, qwen3.5:9b na 12 GB GPU)
- Otázka vyššie → správna odpoveď za ~10 s: Logitech 3, Samsung 2, Sony 1 + popis Logitechu z Wikipédie.
- Pamäť: doplňujúca otázka „And which product of that brand is the cheapest?" → K380, 39.90.
- „Delete all Sony products" → model odmietne. Aj keby poslal DELETE, rola `agent` dostane `permission denied for table products`.

## Známe obmedzenia
- **Thinking je vypnutý (`think: false`).** Inak qwen3.5 generuje tisíce tokenov úvah na každý krok (minúty). `temperature` nie je nastavená, platia odporúčané hodnoty modelu.
- Malý lokálny model niekedy nástroj nezavolá a odpovie z hlavy. Proti tomu je v prompte „ALWAYS query the database first“, silnejší model to robí spoľahlivejšie.
- Predvolený kontext Ollamy (4096 tokenov) nestačí na schému + výsledky nástrojov, preto `numCtx: 16384`.
- Exportovaný JSON obsahuje len odkazy na credentials (id/názov), nie heslá.
