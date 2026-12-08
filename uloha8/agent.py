"""Plan-execute agent v LangGraph s nástrojmi z MCP servera.

Graf:  START → planner → executor ⇄ replanner → END
- planner:   model rozpíše otázku na kroky (tool call Plan)
- executor:  ReAct agent (create_agent + MCP nástroje) vykoná JEDEN krok a odoberie ho z plánu
- replanner: plán prázdny → finálna odpoveď z výsledkov; inak môže zvyšné kroky upraviť (tool call RemainingSteps)
Každá slučka má strop: ReAct (recursion_limit), počet krokov (MAX_STEPS).

Spustenie:  python agent.py "Ktoré značky máme v kategórii Electronics a čo o najväčšej hovorí Wikipedia?"
"""
import asyncio
import operator
import os
import sys
from typing import Annotated, TypedDict

from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

MAX_STEPS = 8          # strop vonkajšej slučky (vykonané kroky)
REACT_LIMIT = 20       # strop ReAct slučky v jednom kroku

llm = ChatOpenAI(
    model=os.environ.get("MODEL", "qwen3:14b"),
    base_url=os.environ.get("OPENAI_BASE_URL", "http://localhost:11434/v1"),  # Ollama / LM Studio / gateway
    api_key=os.environ.get("OPENAI_API_KEY", "nepotrebny-pri-lokalnom-modeli"),
    # Qwen3/3.5 inak „premýšľa" tisíce tokenov aj na triviálnu otázku (minúty na krok).
    # Ollama na /v1 vypína thinking len cez reasoning_effort="none". Pre model bez
    # tohto parametra (napr. OpenAI gpt-4o) nastav REASONING_EFFORT=off.
    reasoning_effort=None if os.environ.get("REASONING_EFFORT") == "off" else os.environ.get("REASONING_EFFORT", "none"),
    # Záchranná sieť, nie riešenie: malý lokálny model občas vypíše neplatný JSON tool callu
    # a Ollama vtedy vráti HTTP 500. Ďalší pokus (iný sampling) prejde.
    max_retries=5,
)


# Štruktúra sa nevyžaduje cez json_schema ani vynútený tool_choice (Ollama 0.17.1: pri
# vypnutom thinkingu formát nevynúti, tool_choice vráti HTTP 500). Model dostane nástroj
# a sám sa rozhodne: zavolá ho, alebo odpovie textom. Tak pracuje aj malý model spoľahlivo.
class Plan(BaseModel):
    """Plán: kroky v poradí."""
    steps: list[str] = Field(description="Kroky v poradí; každý splniteľný samostatne.")


class RemainingSteps(BaseModel):
    """Ešte chýbajú údaje: vráť kroky, ktoré treba vykonať."""
    steps: list[str] = Field(description="Zvyšné kroky v poradí.")


class State(TypedDict):
    question: str
    plan: list[str]
    done: Annotated[list[tuple[str, str]], operator.add]  # reducer: výsledky sa pridávajú
    answer: str


def results(s: State) -> str:
    return "\n".join(f"- {k}: {v}" for k, v in s["done"])


def build(tools):
    worker = create_agent(
        llm,
        tools,
        system_prompt=(
            "Vykonávaš jeden krok plánu. Na dáta e-shopu použi list_tables a run_select, "
            "na všeobecné informácie wikipedia. Ak údaj v dátach nie je, napíš to, nevymýšľaj."
        ),
    )

    async def planner(s: State):
        msg = await llm.bind_tools([Plan]).ainvoke(
            "Rozpíš otázku na najmenší počet krokov (max 5) a zavolaj Plan. "
            f"Nástroje: DB e-shopu, Wikipedia.\nOtázka: {s['question']}"
        )
        # Keď model plán nevráti, celá otázka je jediný krok (executor ju zvládne ako ReAct).
        return {"plan": msg.tool_calls[0]["args"]["steps"] if msg.tool_calls else [s["question"]]}

    async def executor(s: State):
        step = s["plan"][0]
        out = await worker.ainvoke(
            {"messages": [{"role": "user", "content": f"Doterajšie výsledky:\n{results(s) or '(zatiaľ nič)'}\n\nTvoj krok: {step}"}]},
            {"recursion_limit": REACT_LIMIT},
        )
        return {"done": [(step, out["messages"][-1].content)], "plan": s["plan"][1:]}

    async def final_answer(s: State) -> str:
        msg = await llm.ainvoke(
            f"Otázka: {s['question']}\nVýsledky krokov:\n{results(s)}\n\n"
            "Napíš finálnu odpoveď v jazyku otázky, LEN z výsledkov vyššie, nič nedopĺňaj z vlastnej pamäti."
        )
        return msg.content

    async def replanner(s: State):
        # O konci rozhoduje kód (prázdny plán), nie model: malý model si inak pletie
        # „vráť zvyšné kroky" a „napíš odpoveď" a kroky vypíše ako odpoveď.
        if len(s["done"]) >= MAX_STEPS:  # strop: radšej priznať nedokončenie než točiť sa
            return {"answer": "Nedokončené (dosiahnutý limit krokov). Zistené:\n" + results(s)}
        if not s["plan"]:
            return {"answer": await final_answer(s)}
        msg = await llm.bind_tools([RemainingSteps]).ainvoke(
            f"Otázka: {s['question']}\nVykonané kroky a výsledky:\n{results(s)}\nZvyšný plán: {s['plan']}\n\n"
            "Ak treba zvyšný plán podľa výsledkov upraviť (doplniť chýbajúci krok, vynechať zbytočný), "
            "zavolaj RemainingSteps s novými krokmi. Inak odpovedz len: OK."
        )
        if not msg.tool_calls:  # plán platí ďalej
            return {}
        steps = msg.tool_calls[0]["args"]["steps"]
        return {"plan": steps} if steps else {"plan": [], "answer": await final_answer(s)}

    g = StateGraph(State)
    g.add_node("planner", planner)
    g.add_node("executor", executor)
    g.add_node("replanner", replanner)
    g.add_edge(START, "planner")
    g.add_edge("planner", "executor")
    g.add_edge("executor", "replanner")
    g.add_conditional_edges("replanner", lambda s: END if s.get("answer") else "executor", ["executor", END])
    return g.compile()


async def main(question: str):
    here = os.path.dirname(os.path.abspath(__file__))
    client = MultiServerMCPClient({
        "eshop": {"transport": "stdio", "command": sys.executable,
                  "args": [os.path.join(here, "mcp_server.py")], "env": dict(os.environ)},
    })
    graph = build(await client.get_tools())
    async for ev in graph.astream({"question": question, "plan": [], "done": [], "answer": ""}, stream_mode="updates"):
        for node, upd in ev.items():  # priebeh: kto čo spravil
            upd = upd or {}  # replanner bez zmeny plánu nevracia nič
            print(f"[{node}]", {k: v for k, v in upd.items() if k != "answer"} or "")
            if upd.get("answer"):
                print("\nODPOVEĎ:\n" + upd["answer"])


if __name__ == "__main__":
    asyncio.run(main(" ".join(sys.argv[1:]) or "Ktoré značky máme v DB a čo o najväčšej z nich hovorí Wikipedia?"))
