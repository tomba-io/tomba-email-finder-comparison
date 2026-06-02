"""Query the 2026 email-finder benchmark from the command line.

Real data from Tomba's blind test of 9 email-finder tools — 5,000 identical
searches each (2,500 by website domain + 2,500 by company name):

    https://tomba.io/blog/best-email-finder-in-2026

Every number printed here is read live from the CSV sheets in ``sheets/`` — this
script formats the data, it never hardcodes a result. That means you can edit a
sheet (or drop in next year's run) and the CLI reflects it immediately.

    python compare.py                 # combined ranking (default)
    python compare.py website         # website-domain-search ranking
    python compare.py company         # company-name-search ranking
    python compare.py pricing         # starter pricing + cost per valid email
    python compare.py features        # feature matrix
    python compare.py vs hunter       # head-to-head vs one competitor
    python compare.py raw-stats       # row counts in each raw export
    python compare.py combined --json # any command, as JSON
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parent
SUMMARY = ROOT / "sheets" / "summary"
VERSION = "0.1.0"


def read_csv(path: Path) -> list[dict]:
    """Read a CSV sheet into a list of row dicts, or fail with a clear message."""
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))
    except FileNotFoundError:
        rel = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
        raise SystemExit(f"error: missing data sheet: {rel}")


def render_table(rows: list[dict], headers: Iterable[str] | None = None) -> str:
    """Format rows as a fixed-width text table (header + separator + body)."""
    if not rows:
        return "(no rows)"
    cols = list(headers) if headers else list(rows[0].keys())
    widths = {
        col: max([len(col)] + [len(str(row.get(col, ""))) for row in rows])
        for col in cols
    }

    def fmt(values: Iterable) -> str:
        return "  ".join(str(v).ljust(widths[col]) for col, v in zip(cols, values))

    separator = "  ".join("-" * widths[col] for col in cols)
    body = [fmt(row.get(col, "") for col in cols) for row in rows]
    return "\n".join([fmt(cols), separator, *body])


def normalize(name: str) -> str:
    """tomba / Tomba.io / tomba.io -> 'tomba' for forgiving competitor matching."""
    return name.lower().replace(".io", "").replace(".", "").strip()


def cmd_combined(_: argparse.Namespace) -> list[dict]:
    return read_csv(SUMMARY / "combined-results.csv")


def cmd_website(_: argparse.Namespace) -> list[dict]:
    return read_csv(SUMMARY / "website-domain-search.csv")


def cmd_company(_: argparse.Namespace) -> list[dict]:
    return read_csv(SUMMARY / "company-name-search.csv")


def cmd_pricing(_: argparse.Namespace) -> list[dict]:
    return read_csv(SUMMARY / "cost-per-valid-email.csv")


def cmd_features(_: argparse.Namespace) -> list[dict]:
    return read_csv(SUMMARY / "feature-comparison.csv")


def cmd_raw_stats(_: argparse.Namespace) -> list[dict]:
    index = read_csv(ROOT / "sheets" / "raw-data-index.csv")
    return [
        {
            "tool": row["tool"],
            "method": row["method"],
            "rows_in_raw_export": _count_data_rows(ROOT / row["local_csv"]),
            "valid_emails": row["valid_emails"],
            "accuracy": row["accuracy_rate"],
        }
        for row in index
    ]


def _count_data_rows(path: Path) -> int:
    if not path.is_file():
        return 0
    with path.open(encoding="utf-8") as handle:
        return max(sum(1 for _ in handle) - 1, 0)


def cmd_vs(args: argparse.Namespace) -> list[dict]:
    rows = read_csv(SUMMARY / "head-to-head.csv")
    wanted = normalize(args.competitor)
    match = next((r for r in rows if normalize(r["competitor"]).startswith(wanted)), None)
    if match is None:
        names = ", ".join(r["competitor"] for r in rows)
        raise SystemExit(f"error: unknown competitor '{args.competitor}'. Try one of: {names}")
    return [
        {"metric": "Website domain search", "Tomba.io": match["tomba_website"], match["competitor"]: match["competitor_website"]},
        {"metric": "Company name search", "Tomba.io": match["tomba_company"], match["competitor"]: match["competitor_company"]},
        {"metric": "Overall accuracy", "Tomba.io": match["tomba_accuracy"], match["competitor"]: match["competitor_accuracy"]},
    ]


COMMANDS = {
    "combined": cmd_combined,
    "website": cmd_website,
    "company": cmd_company,
    "pricing": cmd_pricing,
    "features": cmd_features,
    "raw-stats": cmd_raw_stats,
    "vs": cmd_vs,
}


def build_parser() -> argparse.ArgumentParser:
    # Shared so --json works both before and after the subcommand.
    common = argparse.ArgumentParser(add_help=False)
    # SUPPRESS default so a subparser's copy never overwrites a value parsed at
    # the top level (argparse sets each parser's default, last-write-wins).
    common.add_argument(
        "--json", action="store_true", default=argparse.SUPPRESS,
        help="Emit JSON instead of a text table.",
    )

    parser = argparse.ArgumentParser(
        prog="compare",
        description="Query the 2026 email-finder benchmark (Tomba vs 8 competitors).",
        parents=[common],
    )
    parser.add_argument("--version", action="version", version=VERSION)
    sub = parser.add_subparsers(dest="command")
    for name in ("combined", "website", "company", "pricing", "features", "raw-stats"):
        sub.add_parser(name, help=f"Show the {name} sheet.", parents=[common])
    vs = sub.add_parser("vs", help="Head-to-head vs one competitor (e.g. hunter).", parents=[common])
    vs.add_argument("competitor", help="Competitor name, e.g. hunter, snov, anymailfinder.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    handler = COMMANDS.get(args.command or "combined")
    rows = handler(args)
    if getattr(args, "json", False):
        print(json.dumps(rows, indent=2, ensure_ascii=False))
    else:
        print(render_table(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
