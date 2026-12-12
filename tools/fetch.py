"""Fetch the source data for using jpmuni on your own machine (nothing is bundled).

The jpmuni package itself only reads files it is given (so it can run in SLP, where the data
is passed in and the network is off). This tool, kept outside the package, does the download:

    python tools/fetch.py            # prints the paths of the two files

    from fetch import resolver       # with tools/ on sys.path
    resolver().resolve("Ube City")

tools/sources.json records, for each source, the URL, the SHA-256 of the file and how to read it
(the same items as a link dataset in SLP). A download whose hash differs is rejected: the source
has changed, so update the record with tools/update_sources.py (a new version of the data).
The cache directory is $JPMUNI_CACHE or ~/.cache/jpmuni.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import urllib.request
import zipfile
from pathlib import Path

SOURCES = json.loads((Path(__file__).with_name("sources.json")).read_text(encoding="utf-8"))
UA = {"User-Agent": "jpmuni"}


class SourceChanged(RuntimeError):
    pass


def cache_dir() -> Path:
    return Path(os.environ.get("JPMUNI_CACHE") or Path.home() / ".cache" / "jpmuni")


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def download(url: str, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(dst.suffix + ".part")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f)
    tmp.replace(dst)


def path(name: str) -> Path:
    """Local path of the data file of source `name` ('city' or 'merger'), downloading it if needed."""
    s = SOURCES[name]
    d = cache_dir() / s["sha256"][:16]
    raw = d / ("source.zip" if s["read"].get("member") else "source.csv")
    if not raw.exists() or sha256(raw) != s["sha256"]:
        download(s["url"], raw)
        got = sha256(raw)
        if got != s["sha256"]:
            raw.unlink()
            raise SourceChanged(f"{s['title']}: the file at the source has changed (sha256 {got[:12]}…, "
                                f"recorded {s['sha256'][:12]}…). Run tools/update_sources.py to record the new version.")
    member = s["read"].get("member")
    if not member:
        return raw
    out = d / Path(member).name
    if not out.exists():
        with zipfile.ZipFile(raw) as z, z.open(member) as src, open(out, "wb") as dst:
            shutil.copyfileobj(src, dst)
    return out


def paths() -> dict:
    """{'city': Path, 'merger': Path}, downloading what is not cached."""
    return {name: path(name) for name in SOURCES}


def resolver():
    """A jpmuni.Resolver over the recorded sources."""
    import sys
    src = Path(__file__).resolve().parent.parent / "src"
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))
    from jpmuni import Resolver
    p = paths()
    return Resolver(p["city"], p["merger"])


if __name__ == "__main__":
    for name, p in paths().items():
        print(f"{name}\t{p}")
