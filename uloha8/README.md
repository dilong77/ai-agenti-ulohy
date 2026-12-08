# Plan-execute agent nad DB e-shopu (domáca úloha, lekcia 8)

Agent v **LangGraph** (plan-execute) s nástrojmi cez **MCP** (odporúčanie zo zadania: MCP namiesto nástrojov viazaných na framework).

```
START → planner → executor ⇄ replanner → END
                     │
                     └─ ReAct agent (create_agent) s MCP nástrojmi:
                        list_tables · run_select (len SELECT, read-only transakcia) · wikipedia
```

- **planner**: model rozpíše otázku na kroky (tool call `Plan`).
- **executor**: ReAct agent vykoná jeden krok (dostane aj výsledky predchádzajúcich) a odoberie ho z plánu.
- **replanner**: keď je plán prázdny, zloží finálnu odpoveď len z výsledkov. Inak môže zvyšné kroky upraviť (tool call `RemainingSteps`). **O konci rozhoduje kód, nie model.**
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

Thinking modelu je predvolene vypnutý (`reasoning_effort="none"`). Pri modeli, ktorý tento parameter nepozná (napr. OpenAI gpt-4o), nastav `REASONING_EFFORT=off`.

Overené: Ollama 0.17.1, qwen3.5:9b na 12 GB GPU, 3 behy po sebe, každý ~40 s, všetky prešli celou cestou DB → Wikipedia → odpoveď.

## Prečo takto
- **MCP server** = nástroje sú znovupoužiteľné (ten istý server môže použiť aj iný framework, Claude Code, n8n).
- **Plan-execute** namiesto čistého ReAct: otázka má dve nezávislé časti (DB + web). Plán ich oddelí a replanner vie zmeniť postup, keď krok zlyhá.
- **Štruktúra cez tool call, ktorý model môže, ale nemusí zavolať** (nie `with_structured_output`). S malým lokálnym modelom cez Ollamu som narazil na tri veci:
  - **Thinking zapnutý:** qwen3.5 vygeneroval na „Say hi" 5 000 tokenov úvah (134 s). Agent sa tváril zaseknutý.
  - **Thinking vypnutý:** Ollama ignoruje `response_format` (JSON schéma) a model vráti markdown. Pri vynútenom `tool_choice` vráti Ollama HTTP 500.
  - **Neplatný tool call:** model občas vypíše neplatný JSON a Ollama vráti HTTP 500. Ako záchranná sieť slúži `max_retries=5`, ďalší pokus prejde.
- **Známe obmedzenia:** replanner si nepamätá neúspešné pokusy toho istého kroku (vidí len výsledky). 9B model občas preklepne hľadaný výraz (raz hľadal „Logatec"). Wikipedia potom vráti iný článok a model si fakty domyslí. Väčší model (napr. qwen3:14b) to robí menej.
