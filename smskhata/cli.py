"""CLI: smskhata input.txt -o ledger.csv --summary"""
from __future__ import annotations

import argparse
import csv
import json
import sys

from .parser import parse_many, monthly_summary

FIELDS = ["date", "amount", "type", "merchant", "category",
          "upi_id", "account", "balance", "reference"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="smskhata",
        description="Indian bank/UPI SMS text -> clean expense ledger. "
                    "100% offline, your data never leaves this device.")
    ap.add_argument("input", nargs="?", default="-",
                    help="txt file with pasted SMS (default: stdin)")
    ap.add_argument("-o", "--output", default="-",
                    help="CSV output path (default: stdout)")
    ap.add_argument("--summary", action="store_true",
                    help="print monthly income/expense summary to stderr")
    ap.add_argument("--json", action="store_true",
                    help="output JSON instead of CSV")
    ap.add_argument("--no-dedupe", action="store_true",
                    help="keep duplicate SMS rows")
    args = ap.parse_args(argv)

    text = sys.stdin.read() if args.input == "-" else \
        open(args.input, encoding="utf-8", errors="replace").read()

    rows = parse_many(text, dedupe=not args.no_dedupe)

    out = sys.stdout if args.output == "-" else \
        open(args.output, "w", newline="", encoding="utf-8")
    try:
        if args.json:
            json.dump([r.to_dict() for r in rows], out, indent=2,
                      ensure_ascii=False)
            out.write("\n")
        else:
            writer = csv.DictWriter(out, fieldnames=FIELDS)
            writer.writeheader()
            for r in rows:
                d = r.to_dict()
                writer.writerow({k: ("" if d[k] is None else d[k])
                                 for k in FIELDS})
    finally:
        if out is not sys.stdout:
            out.close()

    if args.summary:
        print("\nMonthly summary", file=sys.stderr)
        for month, b in monthly_summary(rows).items():
            print(f"{month}: income Rs{b['income']:,.2f} | "
                  f"expense Rs{b['expense']:,.2f} | net Rs{b['net']:,.2f} "
                  f"| {b['count']} txns", file=sys.stderr)
            for cat, amt in b["by_category"].items():
                print(f"    {cat:<15} Rs{amt:,.2f}", file=sys.stderr)
    print(f"{len(rows)} transactions parsed.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
