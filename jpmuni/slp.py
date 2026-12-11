"""SLP（Service Link Platform）の分析キットとしての入口（kit.yaml の entry: jpmuni.slp:run）．

SLP はこの関数を呼び，SLP に登録したデータの版のファイルを inputs に，kit.yaml の params を引数に渡す．
戻り値は SLP が out/result.json に書き，登録のときの出力とハッシュ値で照合する．
"""
from .core import Resolver

CITY = "digital-agency/municipality-master"    # デジタル庁 市区町村マスター
MERGER = "stat-bureau/municipal-mergers"       # e-Stat 廃置分合等情報


def run(inputs, q: str = "宇部市"):
    r = Resolver(city_csv=inputs[CITY], merger_csv=inputs[MERGER])
    return r.resolve(q)
