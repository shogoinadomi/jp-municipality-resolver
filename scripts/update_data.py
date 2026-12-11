"""Download the latest data into jpmuni/data/.

- デジタル庁 アドレス・ベース・レジストリ「市区町村マスター」 (CC BY 4.0)
  https://data.address-br.digital.go.jp/mt_city/mt_city_all.csv.zip
- e-Stat「廃置分合等情報」 (総務省統計局, 政府標準利用規約(第2.0版), CC BY 4.0 compatible)
  https://www.e-stat.go.jp/municipalities/cities/absorption-separation-of-municipalities

Usage: python scripts/update_data.py
"""
import datetime
import io
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "jpmuni" / "data"
ABR_URL = "https://data.address-br.digital.go.jp/mt_city/mt_city_all.csv.zip"
ESTAT_URL = "https://www.e-stat.go.jp/municipalities/cities/absorption-separation-of-municipalities"
UA = {"User-Agent": "jpmuni-update-data"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()


def abr():
    z = zipfile.ZipFile(io.BytesIO(get(ABR_URL)))
    name = next(n for n in z.namelist() if n.endswith(".csv"))
    (DATA / "mt_city_all.csv").write_bytes(z.read(name))


def estat():
    # the same query the page's download button sends (all prefectures, all reasons, 1970-01-01 to today)
    params = [tuple(l.split("=", 1)) for l in (Path(__file__).parent / "_estat_params.txt").read_text().splitlines() if l]
    t = datetime.date.today()
    params += [("year_to", str(t.year)), ("month_to", str(t.month)), ("day_to", str(t.day))]
    body = get(ESTAT_URL + "?" + urllib.parse.urlencode(params))
    if not body.startswith('"標準地域コード"'.encode()):
        raise SystemExit("e-Stat did not return the CSV (the page may have changed)")
    (DATA / "estat_merger.csv").write_bytes(body)


if __name__ == "__main__":
    abr()
    estat()
    print("updated", *sorted(p.name for p in DATA.glob("*.csv")))
