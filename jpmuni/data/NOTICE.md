# データの出典

コード（jpmuni/*.py）は MIT ライセンスです．このフォルダのデータは，それぞれの出典のライセンス・利用規約に従います．

| ファイル | 出典 | ライセンス |
|---|---|---|
| `mt_city_all.csv` | 「アドレス・ベース・レジストリ 市区町村マスター」（デジタル庁）<https://data.address-br.digital.go.jp/mt_city/mt_city_all.csv.zip> | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.ja) |
| `estat_merger.csv` | 「廃置分合等情報」（政府統計の総合窓口（e-Stat），総務省統計局）<https://www.e-stat.go.jp/municipalities/cities/absorption-separation-of-municipalities> | [e-Stat 利用規約](https://www.e-stat.go.jp/terms-of-use)（出典の記載） |

どちらも取得したままのファイルで，加工していません（jpmuni は読み込むときに解釈します）．
取り直すときは `python scripts/update_data.py`．
