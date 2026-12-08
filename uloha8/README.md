# Plan-execute agent nad DB e-shopu (domáca úloha, lekcia 8)

Agent v **LangGraph** (plan-execute) s nástrojmi cez **MCP** (odporúčanie zo zadania: MCP namiesto nástrojov viazaných na framework).

```
START → planner → executor ⇄ replanner → END
                     │
                     └─ ReAct agent (create_agent) s MCP nástrojmi:
                        list_tables · run_select (len SELECT, read-only transakcia) · wikipedia
```

- **planner**: model rozpíše otázku na kroky (štruktúrovaný výstup `Plan`).
- **executor**: ReAct agent vykoná jeden krok, dostane aj výsledky predchádzajúcich krokov.
- **replanner**: buď vráti odpoveď, alebo zvyšné kroky (`Decision`).
- **Strop každej slučky:** ReAct `recursion_limit=20`, vonkajšia slučka `MAX_STEPS=8`. Po stropu agent vráti „nedokončené“ so zisteniami, nie poslednú medziodpoveď.
- **Bezpečnosť DB:** `run_select` pustí len jeden SELECT/WITH a SQLite je otvorená `mode=ro`. Aj keby model poslal DROP, databáza ho odmietne. Max 50 riadkov do kontextu.
- **DB:** SQLite `eshop.db` (14 vymyslených produktov skutočných značiek, aby mala Wikipedia čo nájsť). Žiadny Docker ani server, vytvorí ju `seed_db.py`. Cestu iným súborom nastavíš cez `DB_PATH`.

## Spustenie
```bash
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python seed_db.py                                  # vytvorí eshop.db
# model: akékoľvek OpenAI-kompatibilné API (Ollama, LM Studio, LiteLLM gateway)
export OPENAI_BASE_URL=http://localhost:11434/v1  MODEL=qwen3.5:9b
python agent.py "Which brands do we have in the Electronics category, and what does Wikipedia say about the brand with the most products?"
```
Pri Ollame zväčši kontext (predvolených 4096 tokenov nestačí na plán + výsledky nástrojov): `OLLAMA_CONTEXT_LENGTH=16384 ollama serve`.

## Prečo takto
- **MCP server** = nástroje sú znovupoužiteľné (ten istý server môže použiť aj iný framework, Claude Code, n8n).
- **Plan-execute** namiesto čistého ReAct: otázka má dve nezávislé časti (DB + web). Plán ich oddelí a replanner vie zmeniť postup, keď krok zlyhá.
- **Známe obmedzenia:** replanner si nepamätá neúspešné pokusy toho istého kroku (vidí len výsledky). Malý lokálny model nemusí zvládnuť štruktúrovaný výstup na prvý pokus.
