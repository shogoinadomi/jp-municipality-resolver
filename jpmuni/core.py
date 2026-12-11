"""Resolve free-form Japanese municipality names (Japanese, kana, romaji/English, codes)
to administrative units identified by the 全国地方公共団体コード (local government code).

Data:
Data (downloaded on first use; see sources.json / sources.py):
- デジタル庁 アドレス・ベース・レジストリ「市区町村マスター」(mt_city_all.csv, CC BY 4.0):
  current municipalities and wards, with kana and romaji.
- e-Stat「廃置分合等情報」(総務省統計局): mergers, absorptions, renames since 1970.
  Used to map former names/codes to their current successors.

Only the Python standard library is used.
"""
from __future__ import annotations

import csv
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path


# Tiers: lower is a better match. Only the best tier found is returned.
TIER_CODE, TIER_EXACT, TIER_PARTIAL, TIER_FORMER = 0, 1, 2, 3

KANJI_SUFFIX = ("市", "町", "村", "区")
KANA_SUFFIX = {"市": ("シ",), "町": ("マチ", "チョウ"), "村": ("ムラ", "ソン"), "区": ("ク",)}
ROMA_SUFFIX = {
    "shi": "市", "city": "市",
    "machi": "町", "cho": "町", "town": "町",
    "mura": "村", "son": "村", "village": "村",
    "ku": "区", "ward": "区",
}
ROMA_PREF_SUFFIX = {"ken", "fu", "to", "prefecture", "pref", "metropolis"}
ROMA_COUNTY_SUFFIX = {"gun", "county", "district"}


# ---------------------------------------------------------------- normalization
def check_digit(code5: str) -> str:
    """Check digit of a 6-digit 全国地方公共団体コード (JIS X 0402)."""
    s = sum(int(a) * w for a, w in zip(code5, (6, 5, 4, 3, 2)))
    return str((11 - s % 11) % 10)


def norm_ja(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "")
    s = re.sub(r"\s+", "", s)
    return s.replace("ヶ", "ケ").replace("ヵ", "カ").replace("が丘", "ケ丘")


def to_katakana(s: str) -> str:
    return "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in s)


def norm_roma(s: str) -> str:
    """Lowercase ASCII romaji with long vowels and m/n variants folded, so that
    Fuchū / Fuchuu / Fuchu and Nambu / Nanbu compare equal."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"[^a-z]", "", s)
    s = re.sub(r"m(?=[bpm])", "n", s)
    for a, b in (("ou", "o"), ("oo", "o"), ("uu", "u"), ("aa", "a"), ("ee", "e")):
        s = s.replace(a, b)
    return s


def roma_tokens(s: str) -> list[str]:
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return [t for t in re.split(r"[^a-z0-9]+", s) if t]


def is_kana(s: str) -> bool:
    return bool(s) and all("ぁ" <= c <= "ゖ" or "ァ" <= c <= "ヺ" or c == "ー" for c in s)


def strip_suffix_ja(name: str) -> str:
    return name[:-1] if len(name) > 1 and name.endswith(KANJI_SUFFIX) else name


def kind_of(name: str) -> str | None:
    return name[-1] if name and name.endswith(KANJI_SUFFIX) else None


def strip_suffix_kana(kana: str, kind: str | None) -> str:
    for suf in KANA_SUFFIX.get(kind or "", ()):
        if kana.endswith(suf) and len(kana) > len(suf):
            return kana[: -len(suf)]
    return kana


def split_roma(roma: str) -> tuple[str, str | None]:
    """'Ube-shi' -> ('ube', '市'); 'Chuo-ku' -> ('chuo', '区')."""
    toks = roma_tokens(roma)
    kind = None
    if toks and toks[-1] in ROMA_SUFFIX:
        kind = ROMA_SUFFIX[toks[-1]]
        toks = toks[:-1]
    return norm_roma("".join(toks)), kind


# ---------------------------------------------------------------- data
@dataclass
class Unit:
    lg_code: str
    level: str  # prefecture | designated_city | city | special_ward | town | village | ward
    pref: str
    pref_kana: str
    pref_roma: str
    county: str = ""
    county_kana: str = ""
    county_roma: str = ""
    city: str = ""
    city_kana: str = ""
    city_roma: str = ""
    ward: str = ""
    ward_kana: str = ""
    ward_roma: str = ""

    @property
    def code5(self) -> str:
        return self.lg_code[:5]

    @property
    def name(self) -> str:
        if self.level == "prefecture":
            return self.pref
        return self.city + self.ward

    @property
    def name_kana(self) -> str:
        if self.level == "prefecture":
            return self.pref_kana
        return self.city_kana + self.ward_kana

    @property
    def name_roma(self) -> str:
        if self.level == "prefecture":
            return self.pref_roma
        return " ".join(x for x in (self.city_roma, self.ward_roma) if x)

    @property
    def full_name(self) -> str:
        if self.level == "prefecture":
            return self.pref
        return self.pref + self.county + self.city + self.ward

    def to_dict(self) -> dict:
        return {
            "lg_code": self.lg_code, "code5": self.code5, "level": self.level,
            "name": self.name, "name_kana": self.name_kana, "name_roma": self.name_roma,
            "full_name": self.full_name,
            "pref": self.pref, "pref_kana": self.pref_kana, "pref_roma": self.pref_roma,
            "pref_code": self.lg_code[:2],
            "county": self.county or None, "county_kana": self.county_kana or None, "county_roma": self.county_roma or None,
            "city": self.city or None, "city_kana": self.city_kana or None, "city_roma": self.city_roma or None,
            "ward": self.ward or None, "ward_kana": self.ward_kana or None, "ward_roma": self.ward_roma or None,
        }


@dataclass
class Event:
    """One merger/absorption/rename taken from the e-Stat record."""
    date: str
    kind: str  # one of KINDS (merger, absorption, rename, designated_city, ward_split, ...)
    sources: list  # [(name, code5)]
    new_name: str
    new_code5: str | None
    pref: str
    text: str


@dataclass
class Former:
    """A name/code that ceased to exist (or was renamed) in an event."""
    name: str
    code5: str
    pref: str
    kana: str
    event: Event
    successor: "Unit | None" = None
    path: list = field(default_factory=list)


def _read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_units(path: Path) -> list[Unit]:
    rows = _read_csv(path)
    units, prefs = [], {}
    designated = {(r["pref"], r["city"]) for r in rows if r.get("ward")}
    for r in rows:
        if r.get("ablt_date"):
            continue  # abolished units are handled through the e-Stat record
        pc = r["lg_code"][:2]
        prefs.setdefault(pc, (r["pref"], r["pref_kana"], r["pref_roma"]))
        city, ward = r["city"], r.get("ward") or ""
        if ward:
            level = "ward"
        elif (r["pref"], city) in designated:
            level = "designated_city"
        elif r["pref"] == "東京都" and city.endswith("区"):
            level = "special_ward"
        else:
            level = {"市": "city", "町": "town", "村": "village"}.get(kind_of(city), "city")
        units.append(Unit(r["lg_code"], level, r["pref"], r["pref_kana"], r["pref_roma"],
                          r.get("county") or "", r.get("county_kana") or "", r.get("county_roma") or "",
                          city, r.get("city_kana") or "", r.get("city_roma") or "",
                          ward, r.get("ward_kana") or "", r.get("ward_roma") or ""))
    for pc, (p, pk, pr) in sorted(prefs.items()):
        units.append(Unit(pc + "000" + check_digit(pc + "000"), "prefecture", p, pk, pr))
    return units


PREFS = ("北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県 茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県 新潟県 富山県 石川県 福井県 "
         "山梨県 長野県 岐阜県 静岡県 愛知県 三重県 滋賀県 京都府 大阪府 兵庫県 奈良県 和歌山県 鳥取県 島根県 岡山県 広島県 山口県 "
         "徳島県 香川県 愛媛県 高知県 福岡県 佐賀県 長崎県 熊本県 大分県 宮崎県 鹿児島県 沖縄県").split()
MENTION_RE = re.compile(r"([^、()\s]+?)\((?:[ぁ-ゖー]+、)?(\d{5})\)")
SPLIT_RE = re.compile(r"\)[^()、]*?(?:が|の|を)")  # '…(19341)大字梯及び古関が甲府市…' too
NEW_NAME_RE = re.compile(r"、([^、()\s]+?)を新設")
# keyword -> kind; lines with none of these (区の新設, 郡の廃止, 中核市に移行, 分離 ...) do not end a unit
KINDS = (("合併し", "merger"), ("統合し", "ward_merger"), ("分割し", "ward_split"), ("再編", "ward_reorganization"),
         ("編入", "absorption"), ("政令指定都市", "designated_city"), ("区域変更", "area_change"),
         ("名称変更", "rename"), ("市制施行", "city_status"), ("町制施行", "town_status"))


def clean_name(n: str) -> str:
    """'長野県山口村' -> '山口村', '二戸郡安代町' -> '安代町', '空知支庁幌加内町' -> '幌加内町'."""
    for p in PREFS:
        if n.startswith(p) and len(n) > len(p):
            n = n[len(p):]
            break
    m = re.match(r"^(.{2,}?(?:郡|支庁|振興局))(.{2,})$", n)
    if m and m.group(2).endswith(("町", "村")):
        n = m.group(2)
    return n


def _mention_name(n: str) -> str:
    if re.search(r"大字|及び", n):  # '…大字精進、本栖及び富士ヶ嶺が富士河口湖町' -> '富士河口湖町'
        n = n.split("が")[-1]
    return clean_name(n)


def parse_line(line: str) -> list:
    """One line of 改正事由 -> [(kind, [(name, code5)], [(name, code5|None)])].
    A ward reorganization may list several '…を X に再編' in one line."""
    line = unicodedata.normalize("NFKC", line).strip()
    if "の区の再編" in line:
        body = line.split("の区の再編", 1)[1]
        parts = [p + "に再編" for p in re.split(r"に再編(?:\([^)]*\))?", body) if MENTION_RE.search(p)]
        return [x for p in parts for x in _parse_one(p, "ward_reorganization")]
    return _parse_one(line, None)


def _parse_one(line: str, kind) -> list:
    line = re.sub(r"\)\s*(?:と|及び)", ")、", line)  # '北区(27101)と大淀区(27112)が統合し'
    kind = kind or next((k for w, k in KINDS if w in line), None)
    if not kind or "から分離し" in line:
        return []
    m = SPLIT_RE.search(line)
    if not m:
        return []
    left, right = line[: m.start() + 1], line[m.end():]
    srcs = [(_mention_name(n), c) for n, c in MENTION_RE.findall(left)]
    tgts = [(_mention_name(n), c) for n, c in MENTION_RE.findall(right)]
    if not tgts:
        nm = NEW_NAME_RE.search(right)
        if not nm:
            return []
        tgts = [(clean_name(nm.group(1)), None)]
    if kind != "ward_split" and "編入し、" not in line:  # a split or a partial absorption keeps every target
        tgts = tgts[-1:]  # '…が広島市に市制施行し、北広島市(01234)に名称変更' -> the last one
    return [(kind, srcs, tgts)] if srcs else []


def load_events(path: Path) -> tuple[list[Event], dict]:
    """Events and {(code5, name): (pref, kana)} for every name listed in the record."""
    rows = _read_csv(path)
    info, events, seen = {}, [], set()
    for r in rows:
        gun, gun_kana = r["政令市･郡･支庁･振興局等"], r["政令市･郡･支庁･振興局等（ふりがな）"]
        name = r["市区町村"] or gun
        kana = to_katakana(r["市区町村（ふりがな）"] or gun_kana)
        info.setdefault((r["標準地域コード"], name), (r["都道府県"], kana))
        if r["市区町村"] and gun.endswith("市"):  # ward of a designated city: also under '札幌市中央区'
            info.setdefault((r["標準地域コード"], gun + name), (r["都道府県"], to_katakana(gun_kana) + kana))
        for line in re.split(r"[\r\n]+", r["改正事由"]):
            key = (r["廃置分合等施行年月日"], line.strip())
            if not key[1] or key in seen:
                continue
            seen.add(key)
            text = unicodedata.normalize("NFKC", line).strip()
            for kind, srcs, tgts in parse_line(line):
                for tn, tc in tgts:
                    events.append(Event(r["廃置分合等施行年月日"], kind, srcs, tn, tc, r["都道府県"], text))
    events.sort(key=lambda e: e.date)
    return events, info


# ---------------------------------------------------------------- resolver
class Resolver:
    def __init__(self, city_csv: Path | str | None = None, merger_csv: Path | str | None = None, former: bool = True):
        """city_csv / merger_csv: paths to the two CSV files (as given to an SLP kit in inputs/).
        Omitted, they are downloaded from the recorded sources (sources.json). former=False skips former names."""
        from . import sources
        city_csv = city_csv or sources.path("city")
        merger_csv = (merger_csv or sources.path("merger")) if former else None
        self.units = load_units(Path(city_csv))
        self.by_code = {u.lg_code: u for u in self.units}
        self.by_code5 = {u.code5: u for u in self.units}
        self.events, self.info = load_events(Path(merger_csv)) if merger_csv else ([], {})
        self.ev_by_src = {}
        for e in self.events:
            for s in e.sources:
                self.ev_by_src.setdefault(tuple(s), []).append(e)
        self.code_by_name = {}
        for (c, n), (p, _) in self.info.items():
            self.code_by_name.setdefault((n, p), c)
        self._index()
        self._formers()

    # -- indexes
    def _add(self, idx, key, unit, tier, by):
        if key:
            idx.setdefault(key, []).append((unit, tier, by))

    def _index(self):
        self.ja, self.kana, self.roma = {}, {}, {}
        self.pref_prefix = []  # (prefix, script, pref, exact)
        for u in self.units:
            if u.level == "prefecture":
                self._add(self.ja, norm_ja(u.pref), u, TIER_EXACT, "name")
                base = u.pref if u.pref == "北海道" else u.pref[:-1]
                self._add(self.ja, norm_ja(base), u, TIER_PARTIAL, "base_name")
                self._add(self.kana, u.pref_kana, u, TIER_EXACT, "kana")
                self._add(self.roma, (norm_roma(u.pref_roma), None), u, TIER_PARTIAL, "romaji")
                self.pref_prefix += [(norm_ja(u.pref), "ja", u.pref, True), (norm_ja(base), "ja", u.pref, False),
                                     (u.pref_kana, "kana", u.pref, True), (norm_roma(u.pref_roma), "roma", u.pref, False)]
                continue
            names = [u.name] + ([u.ward] if u.ward else [])
            kanas = [u.name_kana] + ([u.ward_kana] if u.ward else [])
            for n, k in zip(names, kanas):
                kind = kind_of(n)
                self._add(self.ja, norm_ja(n), u, TIER_EXACT, "name")
                if strip_suffix_ja(n) != n:
                    self._add(self.ja, norm_ja(strip_suffix_ja(n)), u, TIER_PARTIAL, "base_name")
                self._add(self.kana, k, u, TIER_EXACT, "kana")
                if strip_suffix_kana(k, kind) != k:
                    self._add(self.kana, strip_suffix_kana(k, kind), u, TIER_PARTIAL, "kana_base")
            cb, ck = split_roma(u.city_roma)
            if u.ward:
                wb, wk = split_roma(u.ward_roma)
                self._add(self.roma, (wb, wk), u, TIER_EXACT, "romaji")
                self._add(self.roma, (cb + wb, wk), u, TIER_EXACT, "romaji")
            else:
                self._add(self.roma, (cb, ck), u, TIER_EXACT, "romaji")

    def _formers(self):
        """Former names: each (name, code) that ceased in an event, linked to its current successor."""
        self.formers, self.history = [], {}
        for e in self.events:
            succ = self._follow(e.new_name, e.new_code5, e.pref, e.date, (id(e),))
            if succ:
                self.history.setdefault(succ[0].lg_code, []).append(e)
            for name, code in e.sources:
                if (name, code) == (e.new_name, e.new_code5) and e.kind not in ("rename",):
                    continue
                pref, kana = self.info.get((code, name), (e.pref, ""))
                f = Former(name, code, pref, kana, e, succ[0] if succ else None, succ[1] if succ else [])
                self.formers.append(f)
        self.f_ja, self.f_kana, self.f_code = {}, {}, {}
        full = {}
        for (c, n) in self.info:
            full.setdefault(c, set()).add(n)
        for f in self.formers:
            names = {f.name} | {n for n in full.get(f.code5, ()) if n.endswith(f.name)}  # '浜松市中区' for '中区'
            for n in {norm_ja(x) for x in names} | {norm_ja(strip_suffix_ja(f.name))}:
                self.f_ja.setdefault(n, []).append(f)
            if f.kana:
                for k in {f.kana, strip_suffix_kana(f.kana, kind_of(f.name))}:
                    self.f_kana.setdefault(k, []).append(f)
            self.f_code.setdefault(f.code5, []).append(f)

    def _follow(self, name, code5, pref, date, done=()):
        """Current unit that (name, code5) created on `date` became, and the path of later events.
        Events on the same day are followed too (absorbed into 鹿島町, renamed 鹿嶋町 and made 鹿嶋市 on one day)."""
        if len(done) > 20:
            return None
        if code5 is None:  # merger record without a code for the new unit
            code5 = self.code_by_name.get((name, pref))
            if code5 is None:
                u = next((u for u in self.units if u.name == name and u.pref == pref), None)
                return (u, []) if u else None
        for e in self.ev_by_src.get((name, code5), []):
            if e.date >= date and id(e) not in done and \
                    not (e.kind != "rename" and (e.new_name, e.new_code5) == (name, code5)):
                r = self._follow(e.new_name, e.new_code5, e.pref, e.date, tuple(done) + (id(e),))
                return (r[0], [_event_dict(e)] + r[1]) if r else None
        u = self.by_code5.get(code5)
        if u and name in (u.name, u.city, u.ward):
            return u, []
        return None

    # -- query
    def resolve(self, query: str, history: bool = True) -> dict:
        q = (query or "").strip()
        hits = self._match(q)
        result = {"query": query, "status": "not_found", "candidates": []}
        if not hits:
            return result
        best = min(t for _, t, _, _ in hits)
        chosen = {}
        for u, t, by, former in hits:
            if t != best:
                continue
            c = chosen.setdefault(u.lg_code if u else f"former:{former.code5}:{former.name}", {
                **(u.to_dict() if u else {"lg_code": None, "status": "no_current_successor"}),
                "status": "current" if u else "no_current_successor",
                "match": {"by": by, "tier": t},
            })
            if former:
                c.setdefault("former", []).append(_former_dict(former))
        out = list(chosen.values())
        if history:
            for c in out:
                evs = self.history.get(c.get("lg_code"), [])
                if evs:
                    c["history"] = [_event_dict(e) for e in evs]
        out.sort(key=lambda c: (c.get("lg_code") or "z"))
        result["candidates"] = out
        result["status"] = "unique" if len(out) == 1 else "ambiguous"
        return result

    def _match(self, q):
        """[(unit|None, tier, by, former|None)]"""
        s = unicodedata.normalize("NFKC", q).strip()
        if re.fullmatch(r"\d{1,6}", s):
            return self._match_code(s)
        if re.search(r"[A-Za-z]", s):
            return self._match_roma(s)
        return self._match_ja(norm_ja(s))

    def _match_code(self, s):
        hits = []
        if len(s) <= 2 and 1 <= int(s) <= 47:
            pc = s.zfill(2)
            u = self.by_code.get(pc + "000" + check_digit(pc + "000"))
            return [(u, TIER_CODE, "pref_code", None)] if u else []
        if len(s) == 6:
            u = self.by_code.get(s)
            if u:
                return [(u, TIER_CODE, "lg_code", None)]
            code5 = s[:5]
        elif len(s) == 5:
            code5 = s
        else:
            return []
        u = self.by_code5.get(code5)
        if u:
            hits.append((u, TIER_CODE, "code5", None))
        for f in self.f_code.get(code5, []):
            if not u or (f.successor and f.successor.lg_code != u.lg_code):
                hits.append((f.successor, TIER_CODE if not u else TIER_FORMER, "former_code", f))
        return hits

    def _prefix_splits(self, s, script):
        """Interpretations (pref or None, pref_exact, rest)."""
        out = [(None, False, s)]
        for p, sc, pref, exact in self.pref_prefix:
            if sc == script and s.startswith(p) and len(s) > len(p):
                out.append((pref, exact, s[len(p):]))
        return out

    def _match_ja(self, s):
        kana = is_kana(s)
        if kana:
            s = to_katakana(s)
        idx, fidx = (self.kana, self.f_kana) if kana else (self.ja, self.f_ja)
        hits = []
        for pref, _, rest in self._prefix_splits(s, "kana" if kana else "ja"):
            county = None
            m = re.match(r"^(.+?郡)(.+)$", rest) if not kana else re.match(r"^(.+?グン)(.+)$", rest)
            rests = [(None, rest)] + ([(m.group(1), m.group(2))] if m else [])
            for county, r in rests:
                for u, t, by in idx.get(r, []):
                    if pref and u.pref != pref:
                        continue
                    if county and norm_ja(u.county if not kana else u.county_kana) != county:
                        continue
                    if pref and u.level == "prefecture":
                        continue
                    hits.append((u, t, by, None))
                for f in fidx.get(r, []):
                    if pref and f.pref != pref:
                        continue
                    if f.successor and any(h[0] is f.successor and h[1] < TIER_FORMER and _same_name(f, h[0]) for h in hits):
                        continue
                    hits.append((f.successor, TIER_FORMER, "former_name", f))
        return hits

    def _match_roma(self, s):
        # a prefecture is recognized only as a separate word ('Ube, Yamaguchi', 'Yamaguchi-ken Ube'),
        # so that 'Higashi-Hiroshima' is not read as Hiroshima + Higashi
        words = [roma_tokens(w) for w in re.split(r"[\s,/]+", s)]
        words = [w for w in words if w]
        toks = [t for w in words for t in w]
        prefs = {norm_roma(u.pref_roma): u for u in self.units if u.level == "prefecture"}
        hits = []
        interps = [(None, toks)]
        for i, w in enumerate(words):
            if norm_roma(w[0]) in prefs and (len(w) == 1 or (len(w) == 2 and w[1] in ROMA_PREF_SUFFIX)):
                skip = {i} | ({i + 1} if i + 1 < len(words) and words[i + 1] == ["prefecture"] else set())
                interps.append((prefs[norm_roma(w[0])], [t for k, w2 in enumerate(words) if k not in skip for t in w2]))
        for pref_u, rest in interps:
            kind = None
            if rest and rest[-1] in ROMA_SUFFIX:
                kind, rest = ROMA_SUFFIX[rest[-1]], rest[:-1]
            county = None
            if "gun" in rest or "county" in rest or "district" in rest:
                j = max(i for i, t in enumerate(rest) if t in ROMA_COUNTY_SUFFIX)
                county, rest = norm_roma("".join(rest[:j])), rest[j + 1:]
                if rest and rest[-1] in ROMA_SUFFIX:
                    kind, rest = ROMA_SUFFIX[rest[-1]], rest[:-1]
            key = norm_roma("".join(rest))
            if not key:
                if pref_u and kind is None:
                    exact = any(t in ROMA_PREF_SUFFIX for t in toks)
                    hits.append((pref_u, TIER_EXACT if exact else TIER_PARTIAL, "romaji", None))
                continue
            for (base, k), lst in self.roma.items():
                if base != key or (kind and k and k != kind):
                    continue
                for u, t, by in lst:
                    if pref_u and u.pref != pref_u.pref:
                        continue
                    if county and split_roma(u.county_roma)[0] != county:
                        continue
                    if u.level == "prefecture":
                        if pref_u or kind:
                            continue
                        hits.append((u, TIER_PARTIAL, by, None))
                    else:
                        hits.append((u, TIER_EXACT if kind else TIER_PARTIAL, by, None))
        return hits


def _same_name(f, u):
    return u is not None and norm_ja(strip_suffix_ja(f.name)) in {norm_ja(strip_suffix_ja(u.name)), norm_ja(strip_suffix_ja(u.city))}


def _event_dict(e: Event) -> dict:
    return {"date": e.date, "kind": e.kind, "from": [n for n, _ in e.sources], "to": e.new_name, "text": e.text}


def _former_dict(f: Former) -> dict:
    return {"name": f.name, "code5": f.code5, "pref": f.pref, "kana": f.kana or None,
            "ceased_on": f.event.date, "event": f.event.kind, "text": f.event.text,
            "later_events": f.path}


_default: Resolver | None = None


def resolve(query: str, history: bool = True) -> dict:
    """Resolve a municipality name/code using the recorded sources (downloaded on first use)."""
    global _default
    if _default is None:
        _default = Resolver()
    return _default.resolve(query, history=history)
