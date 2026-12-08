# Domáce úlohy – AI agenti

Obe úlohy pracujú nad rovnakou ukážkovou DB e-shopu (14 vymyslených produktov skutočných značiek) a odpovedajú na rovnakú otázku, aby sa dali porovnať no-code a code prístup:

> *Which brands do we have in the Electronics category, and what does Wikipedia say about the brand with the most products?*

| | Úloha | Riešenie |
|---|---|---|
| [`uloha5/`](uloha5/) | No-code agent (n8n) | Workflow JSON: schéma DB v predspracovaní + AI Agent s nástrojmi Postgres (SELECT) a Wikipedia, model Ollama |
| [`uloha8/`](uloha8/) | Agent vo frameworku | LangGraph plan-execute, nástroje cez vlastný **MCP server** (list_tables, run_select, wikipedia), SQLite len na čítanie |

Model v oboch: lokálny cez Ollamu (OpenAI-kompatibilné API), dá sa vymeniť za akýkoľvek iný.
