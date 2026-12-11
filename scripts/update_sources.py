"""Record the latest version of the source data in jpmuni/sources.json (URL, SHA-256, date).

- city: デジタル庁 市区町村マスター (the same URL; the file may have been replaced)
- merger: e-Stat 廃置分合等情報, with the end date set to today (a fixed URL gives a fixed file)

Usage: python scripts/update_sources.py   (then run the tests and commit sources.json)
"""
import datetime
import json
import sys
import tempfile
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from jpmuni.sources import download, sha256  # noqa: E402

SRC = ROOT / "jpmuni" / "sources.json"
ESTAT = "https://www.e-stat.go.jp/municipalities/cities/absorption-separation-of-municipalities"


def main():
    s = json.loads(SRC.read_text(encoding="utf-8"))
    t = datetime.date.today()
    params = [tuple(l.split("=", 1)) for l in (ROOT / "scripts" / "_estat_params.txt").read_text().splitlines() if l]
    params += [("year_to", str(t.year)), ("month_to", str(t.month)), ("day_to", str(t.day))]
    s["merger"]["url"] = ESTAT + "?" + urllib.parse.urlencode(params)
    s["merger"]["title"] = f"廃置分合等情報（1970-01-01〜{t.isoformat()}）"
    with tempfile.TemporaryDirectory() as td:
        for name in ("city", "merger"):
            p = Path(td) / name
            download(s[name]["url"], p)
            if name == "merger" and not p.read_bytes().startswith('"標準地域コード"'.encode()):
                raise SystemExit("e-Stat did not return the CSV (the page may have changed)")
            new = sha256(p)
            print(f"{name}: {'unchanged' if new == s[name]['sha256'] else 'CHANGED'} {new[:12]}…")
            s[name]["sha256"], s[name]["retrieved"] = new, t.isoformat()
    SRC.write_text(json.dumps(s, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
