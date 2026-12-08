"""Plan-execute agent v LangGraph s nástrojmi z MCP servera.

Graf:  START → planner → executor ⇄ replanner → END
- planner:   model rozpíše otázku na kroky (štruktúrovaný výstup Plan)
- executor:  ReAct agent (create_agent + MCP nástroje) vykoná JEDEN krok
- replanner: model vidí pôvodný plán a výsledky; buď vráti odpoveď, alebo zvyšné kroky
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
    temperature=0,
)


class Plan(BaseModel):
    steps: list[str] = Field(description="Kroky v poradí; každý splniteľný samostatne.")


class Decision(BaseModel):
    answer: str | None = Field(default=None, description="Finálna odpoveď používateľovi, ak už je všetko známe.")
    steps: list[str] = Field(default_factory=list, description="Zvyšné kroky, ak odpoveď ešte nie je.")


class State(TypedDict):
    question: str
    plan: list[str]
    done: Annotated[list[tuple[str, str]], operator.add]  # reducer: výsledky sa pridávajú
    answer: str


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
        p = await llm.with_structured_output(Plan).ainvoke(
            f"Rozpíš otázku na najmenší počet krokov (max 5). Nástroje: DB e-shopu, Wikipedia.\nOtázka: {s['question']}"
        )
        return {"plan": p.steps}

    async def executor(s: State):
        step = s["plan"][0]
        ctx = "\n".join(f"- {k}: {v}" for k, v in s["done"]) or "(zatiaľ nič)"
        out = await worker.ainvoke(
            {"messages": [{"role": "user", "content": f"Doterajšie výsledky:\n{ctx}\n\nTvoj krok: {step}"}]},
            {"recursion_limit": REACT_LIMIT},
        )
        return {"done": [(step, out["messages"][-1].content)]}

    async def replanner(s: State):
        if len(s["done"]) >= MAX_STEPS:  # strop: radšej priznať nedokončenie než točiť sa
            return {"answer": "Nedokončené (dosiahnutý limit krokov). Zistené:\n"
                              + "\n".join(f"- {k}: {v}" for k, v in s["done"])}
        d = await llm.with_structured_output(Decision).ainvoke(
            f"Otázka: {s['question']}\nPôvodný plán: {s['plan']}\nVykonané kroky a výsledky:\n"
            + "\n".join(f"- {k}: {v}" for k, v in s["done"])
            + "\nAk vieš odpovedať, vyplň answer (po slovensky). Inak vráť len ZVYŠNÉ kroky."
        )
        if d.answer:
            return {"answer": d.answer}
        return {"plan": d.steps or ["Zhrň doterajšie výsledky ako odpoveď."]}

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
            print(f"[{node}]", {k: v for k, v in upd.items() if k != "answer"} or "")
            if upd.get("answer"):
                print("\nODPOVEĎ:\n" + upd["answer"])


if __name__ == "__main__":
    asyncio.run(main(" ".join(sys.argv[1:]) or "Ktoré značky máme v DB a čo o najväčšej z nich hovorí Wikipedia?"))
