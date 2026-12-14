
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import db
from .decider import get_backend, refine
from .extract import Item, extract
from .languages import UnknownLanguage, resolve_language
from .pipeline import item_to_dict

ROOT = Path(db.ROOT)


def _fmt(item: Item) -> str:
    from rich.console import Console
    from rich.table import Table

    console = Console()
    t = Table(title=item.display_name or "(untitled)", show_header=False, box=None)
    t.add_column("k", style="dim")
    t.add_column("v")

    def add(k: str, v, conf: float | None = None) -> None:
        if v in (None, "", False):
            return
        mark = "" if conf is None else f"  [dim]{conf:.0%}[/dim]"
        t.add_row(k, f"{v}{mark}")

    add("kind", item.kind)
    add("brand", item.brand)
    add("title", item.title, item.conf("title"))
    if item.canonical_title:
        add("canonical", item.canonical_title)
    add("console", item.console, item.conf("console"))
    add("language", item.language, item.conf("language"))
    add("edition", item.edition, item.conf("edition"))
    add("condition", item.condition_score, item.conf("condition_score"))
    if item.kind == "game":
        add("box", "yes" if item.has_box else "no", item.conf("has_box"))
        add("manual", "yes" if item.has_manual else "no", item.conf("has_manual"))
        add("extra", "yes" if item.has_extras else "no", item.conf("has_extras"))
        add("sealed", "yes" if item.sealed else "no", item.conf("sealed"))
    else:
        add("set", item.set_name)
        add("number", item.card_number)
        add("variant", item.variant)
        add("grade", item.grade)
    add("note", item.notes)
    console.print(t)
    if item.needs_review:
        console.print("[yellow]⚠ needs review[/yellow]")
    return ""


def cmd_parse(args: argparse.Namespace) -> int:
    items = extract(args.text, kind=args.kind, lang=resolve_language(args.language))
    if not items:
        print("No item recognised.", file=sys.stderr)
        return 1
    payload = [item_to_dict(i) for i in items]
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for item in items:
            _fmt(item)
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    backend = get_backend(auto=True) if args.model else None
    lang = resolve_language(args.language)
    items = extract(args.text, kind=args.kind, lang=lang)
    if not items:
        print("No item recognised.", file=sys.stderr)
        return 1
    conn = db.connect()
    try:
        for item in items:
            if backend is not None:
                refine(item, backend, lang=lang)
            item_id = db.insert(conn, item)
            print(f"saved #{item_id}: {item.display_name}", file=sys.stderr)
    finally:
        conn.close()
    if args.json:
        print(json.dumps([item_to_dict(i) for i in items], ensure_ascii=False, indent=2))
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    conn = db.connect()
    try:
        n = db.export_csv(conn, args.path)
    finally:
        conn.close()
    print(f"exported {n} items to {args.path}")
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    conn = db.connect()
    try:
        s = db.stats(conn)
    finally:
        conn.close()
    print(json.dumps(s, indent=2, ensure_ascii=False))
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    from .web import main as serve

    print(f"→ http://{args.host}:{args.port}")
    serve(host=args.host, port=args.port)
    return 0


def cmd_catalog(args: argparse.Namespace) -> int:
    from .catalog import PLATFORMS, build

    codes = [c.upper() for c in args.consoles] or None
    unknown = [c for c in codes or [] if c not in PLATFORMS]
    if unknown:
        print(f"unknown consoles: {', '.join(unknown)} (codes: {' '.join(PLATFORMS)})")
        return 2
    build(codes=codes)
    return 0


def _add_language_option(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--language", "-l",
        help="spoken language of the text (default: COLLECTION_LANGUAGE, else it)",
    )


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="collection", description="Voice collection tracker")
    sub = p.add_subparsers(dest="cmd", required=True)

    pp = sub.add_parser("parse", help="parse a phrase without saving")
    pp.add_argument("text")
    pp.add_argument("--kind", choices=["game", "card"])
    _add_language_option(pp)
    pp.add_argument("--json", action="store_true")
    pp.set_defaults(func=cmd_parse)

    pa = sub.add_parser("add", help="parse and save")
    pa.add_argument("text")
    pa.add_argument("--kind", choices=["game", "card"])
    _add_language_option(pa)
    pa.add_argument("--model", action="store_true", help="also use the decision model")
    pa.add_argument("--json", action="store_true")
    pa.set_defaults(func=cmd_add)

    pe = sub.add_parser("export", help="export to CSV")
    pe.add_argument("path", nargs="?", default=str(ROOT / "collection_export.csv"))
    pe.set_defaults(func=cmd_export)

    ps = sub.add_parser("stats", help="collection totals")
    ps.set_defaults(func=cmd_stats)

    pc = sub.add_parser("catalog", help="download every console game from Wikidata (no API key)")
    pc.add_argument("consoles", nargs="*", help="console codes (default: all), e.g. PS2 GBA")
    pc.set_defaults(func=cmd_catalog)

    pv = sub.add_parser("serve", help="run the local web app")
    pv.add_argument("--host", default="127.0.0.1")
    pv.add_argument("--port", type=int, default=8765)
    pv.set_defaults(func=cmd_serve)

    args = p.parse_args(argv)
    try:
        return args.func(args)
    except UnknownLanguage as exc:
        p.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
