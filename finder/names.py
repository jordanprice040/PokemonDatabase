"""Pokémon names in Pokédex order, English and Japanese, so a title can be read. Position 0 is #1. names.tsv follows PokéAPI's species names."""
import re
from pathlib import Path
EN, JA = (list(x) for x in list(zip(*(l.split("\t") for l in Path(__file__).with_name("names.tsv").read_text(encoding="utf-8").splitlines())))[1:])
assert EN[150] == "Mew" and EN[250] == "Celebi" and len(EN) == len(JA) == 1025
_TO = {n.lower(): n for n in EN} | {j: n for n, j in zip(EN, JA)} | {"ポリゴン2": "Porygon2", "farfetch’d": "Farfetch'd", "sirfetch’d": "Sirfetch'd", "flabebe": "Flabébé", "nidoran f": "Nidoran♀", "nidoran m": "Nidoran♂", "mr mime": "Mr. Mime"}
# Short Japanese names that are also parts of ordinary words only count when nothing kana touches them.
_K = "ァ-ヶー"
_RX = re.compile("|".join((rf"(?<![a-z]){re.escape(k)}(?![a-z])" if k[0].isascii() else rf"(?<![{_K}]){re.escape(k)}(?![{_K}])" if len(k) < 5 else re.escape(k)) for k in sorted(_TO, key=len, reverse=True)))


def character(text: str) -> str | None:
    """The first Pokémon a title names."""
    m = _RX.search((text or "").lower()); return _TO[m[0]] if m else None


def characters(text: str) -> list[str]:
    """Every Pokémon a title names, in order, once each."""
    return list(dict.fromkeys(_TO[m[0]] for m in _RX.finditer((text or "").lower())))
