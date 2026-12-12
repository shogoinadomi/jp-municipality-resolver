"""python -m jpmuni --city-csv <file> [--merger-csv <file>] <query> [<query> ...]  -> JSON

The files can be fetched with tools/fetch.py (it prints their paths)."""
import argparse
import json

from .core import Resolver


def main():
    ap = argparse.ArgumentParser(prog="jpmuni", description="Resolve Japanese municipality names to local government codes.")
    ap.add_argument("queries", nargs="+")
    ap.add_argument("--no-history", action="store_true", help="do not include past mergers into each candidate")
    ap.add_argument("--city-csv", required=True, help="path to デジタル庁 mt_city_all.csv")
    ap.add_argument("--merger-csv", help="path to e-Stat 廃置分合等情報 CSV (without it, former names are not resolved)")
    a = ap.parse_args()
    r = Resolver(a.city_csv, a.merger_csv)
    out = [r.resolve(q, history=not a.no_history) for q in a.queries]
    print(json.dumps(out[0] if len(out) == 1 else out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
