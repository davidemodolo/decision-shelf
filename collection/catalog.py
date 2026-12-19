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

from .env import data_dir
from .lexicon import PLATFORMS as LEXICON_PLATFORMS

ENDPOINT = "https://query.wikidata.org/sparql"
USER_AGENT = "collection-catalog/0.1 (personal game catalogue; Wikidata SPARQL)"

#: Console code -> Wikidata item (checked by hand). PC, Mac and mobile have none: their digital-only titles
#: would crowd the fuzzy search.
PLATFORMS: dict[str, str] = {p.code: p.qid for p in LEXICON_PLATFORMS if p.qid}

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
    return data_dir() / "catalog.db"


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
