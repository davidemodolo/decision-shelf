"""Local catalogue of console games from Wikidata (CC0), downloaded once with ``python -m collection catalog``.

It closes the open title vocabulary so :mod:`collection.titles` can match offline against it.
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ENDPOINT = "https://query.wikidata.org/sparql"
USER_AGENT = "collection-catalog/0.1 (personal game catalogue; Wikidata SPARQL)"

#: Console code to Wikidata item (checked by hand).
PLATFORMS: dict[str, str] = {
    "NES": "Q172742", "FDS": "Q135321", "SNES": "Q183259", "N64": "Q184839", "64DD": "Q253044",
    "GC": "Q182172", "WII": "Q8079", "WIIU": "Q56942", "NSW": "Q19610114", "NSW2": "Q122761124",
    "GW": "Q215034", "GB": "Q186437", "GBC": "Q203992", "GBA": "Q188642", "VB": "Q164651",
    "PMINI": "Q1759168", "DS": "Q170323", "DSI": "Q637178", "3DS": "Q203597", "N3DS": "Q17679679",
    "PS1": "Q10677", "PS2": "Q10680", "PS3": "Q10683", "PS4": "Q5014725", "PS5": "Q63184502",
    "PSP": "Q170325", "PSV": "Q188808", "PSVR": "Q16011703",
    "XBOX": "Q132020", "X360": "Q48263", "XONE": "Q13361286", "XSX": "Q98973368",
    "SG1000": "Q1136956", "SMS": "Q209868", "MD": "Q10676", "MCD": "Q1047516", "32X": "Q1063978",
    "SAT": "Q200912", "DC": "Q184198", "GG": "Q751719", "PICO": "Q1374482",
    "A2600": "Q206261", "A5200": "Q743222", "A7800": "Q753600", "LYNX": "Q753657",
    "JAG": "Q650601", "JAGCD": "Q2739670", "AST": "Q627302",
    "PCE": "Q1057377", "PCECD": "Q10854461", "PCFX": "Q1136902",
    "NEOGEO": "Q1054350", "NEOCD": "Q2703883", "NGP": "Q1977455",
    "WS": "Q1065792", "CDI": "Q1023103", "INTV": "Q1061441", "COLECO": "Q1046862",
    "VECTREX": "Q767631", "ODY2": "Q576932", "NGAGE": "Q336434", "GIZMO": "Q909005",
    "OUYA": "Q1391641", "EVERCADE": "Q74408971", "PLAYDATE": "Q63993524",
    "C64": "Q99775", "AMIGA": "Q100047", "CD32": "Q695161", "MSX": "Q853547",
    "ZX": "Q23882", "CPC": "Q478829", "SDECK": "Q107542665",
}
# PC, Mac and mobile are excluded: their digital-only titles would crowd the fuzzy search.

LANGS = ("it", "en", "mul")

SCHEMA = """
CREATE TABLE IF NOT EXISTS game (
    qid TEXT NOT NULL, console TEXT NOT NULL, title TEXT NOT NULL, year INTEGER,
    PRIMARY KEY (qid, console)
);
CREATE TABLE IF NOT EXISTS name (
    qid TEXT NOT NULL, name TEXT NOT NULL, lang TEXT NOT NULL,
    PRIMARY KEY (qid, name)
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
"""


def default_path() -> Path:
    return Path(os.environ["COLLECTION_CATALOG"])


# ── download ─────────────────────────────────────────────────────────


def _sparql(query: str, retries: int = 5) -> list[dict]:
    data = urllib.parse.urlencode({"query": query}).encode()
    for attempt in range(retries):
        req = urllib.request.Request(ENDPOINT, data=data, headers={
            "User-Agent": USER_AGENT, "Accept": "application/sparql-results+json"})
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                return json.load(resp)["results"]["bindings"]
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == retries - 1:
                raise
            wait = int(exc.headers.get("Retry-After") or 0) or 10 * (attempt + 1)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            if attempt == retries - 1:
                raise
            wait = 10 * (attempt + 1)
        time.sleep(wait)
    return []


def _games_query(qid: str) -> str:
    langs = ", ".join(f'"{lang}"' for lang in LANGS)
    return f"""
SELECT ?g ?label (LANG(?label) AS ?lang) (MIN(YEAR(?date)) AS ?year) WHERE {{
  ?g wdt:P400 wd:{qid} ; wdt:P31 wd:Q7889 .
  ?g rdfs:label ?label FILTER(LANG(?label) IN ({langs}))
  OPTIONAL {{ ?g wdt:P577 ?date }}
}} GROUP BY ?g ?label"""


def _aliases_query(qid: str) -> str:
    return f"""
SELECT ?g ?label (LANG(?label) AS ?lang) WHERE {{
  ?g wdt:P400 wd:{qid} ; wdt:P31 wd:Q7889 .
  ?g skos:altLabel ?label FILTER(LANG(?label) IN ("it", "en"))
}}"""


def _qid(binding: dict) -> str:
    return binding["g"]["value"].rsplit("/", 1)[1]


def fetch_platform(code: str) -> tuple[list[tuple], list[tuple]]:
    """(game rows, name rows) for one console."""
    qid = PLATFORMS[code]
    labels: dict[str, dict[str, str]] = {}
    years: dict[str, int] = {}
    for b in _sparql(_games_query(qid)):
        g = _qid(b)
        labels.setdefault(g, {})[b["lang"]["value"]] = b["label"]["value"]
        if "year" in b:
            try:
                y = int(b["year"]["value"])
                years[g] = min(y, years.get(g, y))
            except ValueError:
                pass
    names = [(g, name, lang) for g, by_lang in labels.items() for lang, name in by_lang.items()]
    time.sleep(1.0)
    names += [(_qid(b), b["label"]["value"], b["lang"]["value"] + "-alias")
              for b in _sparql(_aliases_query(qid)) if _qid(b) in labels]
    games = [(g, code, by.get("en") or by.get("mul") or by.get("it"), years.get(g))
             for g, by in labels.items()]
    return games, names


def build(path: Path | None = None, codes: list[str] | None = None, log=print) -> Path:
    path = Path(path or default_path())
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    if not tmp.exists() and path.exists():
        tmp.write_bytes(path.read_bytes())
    conn = sqlite3.connect(tmp)
    conn.executescript(SCHEMA)
    total = 0
    for code in codes or list(PLATFORMS):
        try:
            games, names = fetch_platform(code)
        except Exception as exc:  # noqa: BLE001
            log(f"  {code:8s} error: {exc} (skipping, rerun to retry)")
            continue
        with conn:
            conn.execute("DELETE FROM game WHERE console = ?", (code,))
            conn.executemany("INSERT OR REPLACE INTO game VALUES (?,?,?,?)", games)
            conn.executemany("INSERT OR IGNORE INTO name VALUES (?,?,?)", names)
        total += len(games)
        log(f"  {code:8s} {len(games):6d} games")
        time.sleep(1.5)
    with conn:
        conn.execute("INSERT OR REPLACE INTO meta VALUES ('built', ?)", (time.strftime("%Y-%m-%d"),))
        conn.execute("INSERT OR REPLACE INTO meta VALUES ('source', 'Wikidata (CC0)')")
    conn.close()
    os.replace(tmp, path)
    log(f"→ {path} ({total} games downloaded)")
    return path


# ── read ─────────────────────────────────────────────────────────────


def load(path: Path | None = None) -> list[tuple[str, str, str, str]]:
    """(spoken-ish name, canonical title, console, qid) for every name of every game."""
    path = Path(path or default_path())
    if not path.exists():
        return []
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        return conn.execute(
            "SELECT n.name, g.title, g.console, g.qid FROM name n JOIN game g USING (qid)"
        ).fetchall()
    finally:
        conn.close()


if __name__ == "__main__":
    build(codes=sys.argv[1:] or None)
