"""python -m jpmuni <query> [<query> ...]  -> JSON"""
import argparse
import json

from .core import Resolver


def main():
    ap = argparse.ArgumentParser(prog="jpmuni", description="Resolve Japanese municipality names to local government codes.")
    ap.add_argument("queries", nargs="+")
    ap.add_argument("--no-history", action="store_true", help="do not include past mergers into each candidate")
    ap.add_argument("--city-csv", help="path to デジタル庁 mt_city_all.csv (default: downloaded from the recorded source)")
    ap.add_argument("--merger-csv", help="path to e-Stat 廃置分合等情報 CSV (default: downloaded from the recorded source)")
    a = ap.parse_args()
    kw = {k: v for k, v in (("city_csv", a.city_csv), ("merger_csv", a.merger_csv)) if v}
    r = Resolver(**kw)
    out = [r.resolve(q, history=not a.no_history) for q in a.queries]
    print(json.dumps(out[0] if len(out) == 1 else out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
