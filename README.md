# jpmuni — 表記の揺れた自治体名から行政区を一意に引く

「宇部」「Ube City」「UBE-SHI」「うべし」「352021」のような揺れた入力から，
全国地方公共団体コード（6 桁）で識別される行政区（都道府県・市区町村・政令市の区）を返します．
候補が複数あれば（府中市，泊村，美里町など）すべて返し，勝手に 1 つに決めません．
合併・編入・名称変更で消えた名前やコード（徳地町，篠山市，浦和市，35381 など）は，今の後継の行政区を返し，
何が起きたかをメタ情報として付けます．

Python の標準ライブラリだけで動きます．データは同梱せず，初めて使うときに元のサイトから取ります（下の「データ」）．

## 使い方

```python
from jpmuni import resolve

resolve("Ube City")        # -> status: unique, 352021 山口県宇部市
resolve("府中市")           # -> status: ambiguous, 東京都府中市 と 広島県府中市
resolve("熊本県美里町")      # -> unique, 433489
resolve("徳地町")           # -> unique, 352039 山口県山口市（former: 2005-10-01 の合併で消えた）
```

```
$ python -m jpmuni "Ube, Yamaguchi" 篠山市 35381
```

手元のファイルを使うとき：`Resolver(city_csv="mt_city_all.csv", merger_csv="merger.csv").resolve("…")`．

## 返す形

```jsonc
{
  "query": "徳地町",
  "status": "unique",            // unique | ambiguous | not_found
  "candidates": [{
    "lg_code": "352039",         // 全国地方公共団体コード（6 桁，検査数字つき）
    "code5": "35203",            // 5 桁（統計で使う標準地域コード）
    "level": "city",             // prefecture | designated_city | city | special_ward | town | village | ward
    "name": "山口市", "name_kana": "ヤマグチシ", "name_roma": "Yamaguchi-shi",
    "full_name": "山口県山口市", "pref": "山口県", "pref_code": "35", "county": null, "ward": null, …,
    "status": "current",
    "match": {"by": "former_name", "tier": 3},
    "former": [{                 // 消えた名前・コードで当たったとき
      "name": "徳地町", "code5": "35381", "ceased_on": "2005-10-01", "event": "merger",
      "text": "山口市(35203)、徳地町(35381)、…が合併し、山口市を新設",
      "later_events": []         // その後の変化（浦和市 → さいたま市 → 政令指定都市 など）
    }],
    "history": [ … ]             // この行政区に合わさった過去の変化
  }]
}
```

## 何を受け付けるか

| 入力 | 例 |
|---|---|
| 6 桁・5 桁のコード，都道府県コード | `352021`，`35202`，`35`（全角数字も可） |
| 漢字（都道府県・郡を付けても付けなくても） | `宇部市`，`宇部`，`山口県宇部市`，`石狩郡当別町`，`札幌市中央区` |
| カナ・ひらがな | `ウベシ`，`うべし`，`ウベ` |
| ローマ字・英語 | `Ube`，`Ube City`，`UBE-SHI`，`Ube, Yamaguchi`，`Misato-machi Kumamoto`，`Sapporo Chuo-ku` |
| 消えた名前・コード | `徳地町`，`篠山市`，`長野県山口村`，`35381` |

## 決めていること（仮定）

- **一致の強さ**：コード ＞ 名前の完全一致（「宇部市」） ＞ 部分（「宇部」「Ube」） ＞ 消えた名前．一番強い段で当たった候補だけを返します．
  「山口」は山口県と山口市の両方（どちらも部分一致）を返し，「山口県」「Yamaguchi City」なら 1 つです．
- **ローマ字**：長音（ō，ou，oo，uu）を畳み，m/n（Gotemba／Gotenba）を同じにします．City・Town・Village と -shi・-machi・-cho・-mura・-son・-ku を種類として扱います．
  都道府県名は独立した語のときだけ都道府県と読みます（`Higashi-Hiroshima` は東広島市）．英語の慣用名の辞書は持ちません（ローマ字の表記から読みます）．
- **「ヶ」と「ケ」**は同じに扱います（鶴ヶ島市／鶴ケ島市）．
- **消えた名前**：e-Stat の改正事由の文を解析し，消えた名前・コードから今の行政区までたどります（同じ日の複数の変化，県をまたぐ編入，区の再編も）．
  一部の大字だけが移った編入（上九一色村など）は，移った先をすべて返します．1970 年より前の変化は入っていません．消えた名前にローマ字はありません．
- 市区町村マスターの廃止日の列は使いません（今の版では空です）．

## データ

リポジトリにはデータを置かず，出どころの記録 [jpmuni/sources.json](jpmuni/sources.json)（URL，SHA-256，読み方）だけを置きます．
初めて使うときに取り，ハッシュ値が記録と同じか確かめて `~/.cache/jpmuni`（環境変数 `JPMUNI_CACHE`）に置きます．
元のファイルが差し替わっていれば止まります（`SourceChanged`）．新しい版を記録するには：

```
python scripts/update_sources.py      # 最新を取り，sources.json の URL・ハッシュ値・日付を書き換える
python -m unittest discover -s tests -t .
```

| 名前 | 出典 | ライセンス |
|---|---|---|
| `city` | デジタル庁「アドレス・ベース・レジストリ 市区町村マスター」（今の市区町村と区，カナ，ローマ字） | CC BY 4.0 |
| `merger` | 政府統計の総合窓口（e-Stat）「廃置分合等情報」（1970 年以降の合併・編入・名称変更など）．終わりの日付を固定した URL で版を固定 | [e-Stat 利用規約](https://www.e-stat.go.jp/terms-of-use)（出典の記載） |

## ライセンス

コードは MIT．データは上の出典のライセンス・利用規約に従います（出典：デジタル庁「アドレス・ベース・レジストリ」，政府統計の総合窓口（e-Stat））．

---

**English summary.** `jpmuni` resolves free-form Japanese municipality names — kanji, kana, romaji/English
("Ube City", "UBE-SHI", "Ube, Yamaguchi"), 5/6-digit local government codes, and former names abolished by
mergers since 1970 — to the current administrative unit identified by its 6-digit local government code.
Ambiguous names return all candidates. Former names return the current successor with the merger record as metadata.
Pure Python standard library. No data is bundled: the Digital Agency's Address Base Registry municipality master (CC BY 4.0)
and the e-Stat record of municipal mergers are downloaded on first use and checked against the SHA-256 in `jpmuni/sources.json`.
