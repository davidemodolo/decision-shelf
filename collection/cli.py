from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path

from . import db
from .env import ROOT, data_dir

EVAL_SET = ROOT / "tests" / "eval" / "sentences.jsonl"


def cmd_parse(args: argparse.Namespace) -> int:
    from . import titles  # noqa: PLC0415
    from .decider import LocalBackend  # noqa: PLC0415
    from .understand import read  # noqa: PLC0415

    backend = LocalBackend()
    started = time.perf_counter()
    reading = read(backend, args.text, None)
    found = titles.match(backend, reading.fields["title"][0]) if "title" in reading.fields else None
    print(json.dumps({
        "about": reading.about,
        "command": reading.command,
        "fields": {k: {"value": v, "conf": c} for k, (v, c) in reading.fields.items()},
        "catalog": found.__dict__ if found else None,
        "ms": round((time.perf_counter() - started) * 1000),
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_eval(args: argparse.Namespace) -> int:
    from .decider import LocalBackend  # noqa: PLC0415
    from .item import Item  # noqa: PLC0415
    from .understand import NOT_SAID, read  # noqa: PLC0415

    backend = LocalBackend()
    cases = [json.loads(line) for line in Path(args.path).read_text(encoding="utf-8").splitlines() if line.strip()]
    hits: dict[str, list[bool]] = {}
    times: list[float] = []
    for case in cases:
        draft = None
        if case.get("draft"):
            draft = Item()
            for name, value in case["draft"].items():
                draft.set(name, value, 1.0)
        started = time.perf_counter()
        reading = read(backend, case["text"], draft)
        times.append((time.perf_counter() - started) * 1000)
        got = {"about": reading.about, "command": reading.command,
               **{k: v for k, (v, _c) in reading.fields.items()}}
        for key, expected in case["expect"].items():
            actual = got.get(key, NOT_SAID if key in {"about", "command"} else None)
            ok = actual == expected
            hits.setdefault(key, []).append(ok)
            if not ok:
                print(f"✗ {key}: expected {expected!r}, got {actual!r}  ← {case['text']}")
    print()
    for key, results in sorted(hits.items()):
        print(f"{key:16s} {sum(results)}/{len(results)}")
    print(f"\n{len(cases)} sentences, median {statistics.median(times):.0f} ms, max {max(times):.0f} ms")
    return 0 if all(all(r) for r in hits.values()) else 1


def cmd_export(args: argparse.Namespace) -> int:
    with db.connection() as conn, open(args.path, "w", newline="", encoding="utf-8") as out:
        n = db.export_csv(conn, out)
    print(f"exported {n} items to {args.path}")
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    with db.connection() as conn:
        print(json.dumps(db.stats(conn), indent=2, ensure_ascii=False))
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    from .web import main as serve  # noqa: PLC0415

    print(f"→ http://{args.host}:{args.port}")
    serve(host=args.host, port=args.port)
    return 0


def cmd_catalog(args: argparse.Namespace) -> int:
    from .catalog import PLATFORMS, build  # noqa: PLC0415

    codes = [c.upper() for c in args.consoles] or None
    unknown = [c for c in codes or [] if c not in PLATFORMS]
    if unknown:
        print(f"unknown consoles: {', '.join(unknown)} (codes: {' '.join(PLATFORMS)})")
        return 2
    build(codes=codes)
    return 0


def cmd_download_model(args: argparse.Namespace) -> int:
    from .decider import MODEL_REVISION, download_model  # noqa: PLC0415

    print(f"→ {download_model()} (revision {MODEL_REVISION[:8]})")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="collection", description="Voice collection tracker")
    sub = p.add_subparsers(dest="cmd", required=True)

    pv = sub.add_parser("serve", help="run the local web app")
    pv.add_argument("--host", default="127.0.0.1")
    pv.add_argument("--port", type=int, default=8765)
    pv.set_defaults(func=cmd_serve)

    pp = sub.add_parser("parse", help="show what the decision model reads in a sentence (needs the GPU)")
    pp.add_argument("text")
    pp.set_defaults(func=cmd_parse)

    pe = sub.add_parser("eval", help="score the decision model on a set of labelled sentences (needs the GPU)")
    pe.add_argument("path", nargs="?", default=str(EVAL_SET))
    pe.set_defaults(func=cmd_eval)

    pm = sub.add_parser("download-model", help="download the decision model at its pinned revision")
    pm.set_defaults(func=cmd_download_model)

    pc = sub.add_parser("catalog", help="download every console game from Wikidata (no API key)")
    pc.add_argument("consoles", nargs="*", help="console codes (default: all), e.g. PS2 GBA")
    pc.set_defaults(func=cmd_catalog)

    px = sub.add_parser("export", help="export to CSV")
    px.add_argument("path", nargs="?", default=str(data_dir() / "collection_export.csv"))
    px.set_defaults(func=cmd_export)

    ps = sub.add_parser("stats", help="collection totals")
    ps.set_defaults(func=cmd_stats)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
