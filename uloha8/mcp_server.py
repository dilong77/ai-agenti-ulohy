"""MCP server s nástrojmi pre agenta: DB e-shopu (len čítanie) + Wikipedia.

Beží cez stdio, agent ho spúšťa sám (agent.py). DB = SQLite súbor (DB_PATH, default eshop.db vedľa skriptu;
vytvorí ho seed_db.py).
"""
import json
import os
import re
import sqlite3
import urllib.parse
import urllib.request
from pathlib import Path

from mcp.server.fastmcp import FastMCP

DB = Path(os.environ.get("DB_PATH", Path(__file__).with_name("eshop.db"))).resolve()
MAX_ROWS = 50
mcp = FastMCP("eshop-tools")


def _rows(sql: str, params=()) -> list[dict]:
    # mode=ro: DB je otvorená len na čítanie, aj keby model poslal UPDATE/DROP, SQLite ho odmietne.
    with sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True) as conn:
        cur = conn.execute(sql, params)
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchmany(MAX_ROWS)]


@mcp.tool()
def list_tables() -> str:
    """Zoznam tabuliek v DB e-shopu so stĺpcami a typmi."""
    tabs = [r["name"] for r in _rows("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    return "\n".join(f"{t}: " + ", ".join(f"{c['name']} {c['type']}" for c in _rows(f"PRAGMA table_info({t})"))
                     for t in tabs)


@mcp.tool()
def run_select(sql: str) -> str:
    """Spustí jeden SELECT nad DB e-shopu a vráti najviac 50 riadkov ako JSON.

    Args:
        sql: jeden príkaz SELECT (bez bodkočiarky na konci).
    """
    if not re.match(r"^\s*(select|with)\b", sql, re.I) or ";" in sql.strip().rstrip(";"):
        return "Chyba: povolený je len jeden SELECT."
    try:
        return json.dumps(_rows(sql), ensure_ascii=False, default=str)
    except Exception as e:  # chybu vrátime modelu, nech dotaz opraví
        return f"Chyba SQL: {e}"


@mcp.tool()
def wikipedia(query: str, lang: str = "en") -> str:
    """Krátky súhrn článku z Wikipédie k danému výrazu (napr. názov značky).

    Args:
        query: čo hľadať.
        lang: jazyk Wikipédie (en, cs, sk).
    """
    base = f"https://{lang}.wikipedia.org"
    ua = {"User-Agent": "course-homework-agent/0.1"}
    q = urllib.parse.urlencode({"action": "opensearch", "search": query, "limit": 1, "format": "json"})
    with urllib.request.urlopen(urllib.request.Request(f"{base}/w/api.php?{q}", headers=ua), timeout=15) as r:
        titles = json.load(r)[1]
    if not titles:
        return "Na Wikipédii som nič nenašiel."
    title = urllib.parse.quote(titles[0].replace(" ", "_"))
    with urllib.request.urlopen(urllib.request.Request(f"{base}/api/rest_v1/page/summary/{title}", headers=ua), timeout=15) as r:
        page = json.load(r)
    return f"{page.get('title')}: {page.get('extract', '')}"


if __name__ == "__main__":
    mcp.run()  # stdio
