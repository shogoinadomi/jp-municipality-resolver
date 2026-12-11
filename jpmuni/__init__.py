"""jpmuni: resolve Japanese municipality names (kanji, kana, romaji/English, codes) to
全国地方公共団体コード, with former names mapped to their current successors."""
from .core import Resolver, check_digit, resolve

__all__ = ["Resolver", "resolve", "check_digit"]
__version__ = "0.1.0"
