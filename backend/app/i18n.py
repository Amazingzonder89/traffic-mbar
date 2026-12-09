"""Languages of every text the service produces. One place: add a language here and in the templates."""
from __future__ import annotations

LANGS = ("ru", "en", "vi")


def L(ru: str, en: str, vi: str) -> dict[str, str]:
    """A string in every UI language."""
    return {"ru": ru, "en": en, "vi": vi}


def same(text: str) -> dict[str, str]:
    """Text kept in its original language (news headlines: no machine translation, ever)."""
    return {lang: text for lang in LANGS}


def num(v: float, lang: str, digits: int = 0) -> str:
    """Grouping and decimal marks per language: 1 234,5 (ru) · 1,234.5 (en) · 1.234,5 (vi)."""
    s = f"{v:,.{digits}f}"  # 1,234.5
    if lang == "ru":
        return s.replace(",", " ").replace(".", ",")
    if lang == "vi":
        return s.replace(",", "§").replace(".", ",").replace("§", ".")
    return s


def compact(v: float, lang: str) -> str:
    """182 000 → «182 тыс.» / «182K» / «182 nghìn»; millions with one decimal."""
    v = round(v)
    if v >= 1_000_000:
        unit = {"ru": " млн", "en": "M", "vi": " triệu"}[lang]
        return num(v / 1e6, lang, 1) + unit
    if v >= 10_000:
        unit = {"ru": " тыс.", "en": "K", "vi": " nghìn"}[lang]
        return num(round(v / 1000), lang) + unit
    return num(v, lang)


def pct(v: float, digits: int = 0) -> str:
    return f"{v:+.{digits}f}%".replace("-", "−")


def dec(v: float, lang: str, digits: int = 1) -> str:
    return num(v, lang, digits)
