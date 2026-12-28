"""Reads what a title or a collector's note says. A statement is never proof, so it can narrow a search but never confirm an exact match."""
from __future__ import annotations
import re

RULES = [   # field, value, pattern
    ("back", "blue", r"blue[- ]?back|青裏|青バック|裏.?青"), ("back", "green", r"green[- ]?back|緑裏|緑バック|裏.?緑"),
    ("printing", "no-number error", r"no[- ]number|ナンバーなし|番号なし"), ("printing", "no rarity symbol", r"no[- ]rarity|レアリティ(マーク|記号)?(なし|無し)|マークなし"),
    ("printing", "golden", r"\bgold(en)?\b(?!.*silver)|ゴールド|金色"),
    ("border", "green", r"green (version|ver)|(?<!裏)緑版|緑バージョン"), ("border", "red", r"red (version|ver)|赤版|赤バージョン"),
    ("border", "white", r"white border|白枠|白フチ"), ("border", "none", r"no border|borderless|枠なし|フチなし"),
    ("printing", "clean edges", r"un-?perforated|non-?perforated|clean[- ]edge"), ("printing", "perforated edges", r"(?<!un)(?<!un-)(?<!non)(?<!non-)(?<!non )perforated"),
    ("printing", "brand トップサン", r"(?:brand|logo).{0,12}トップサン"), ("printing", "brand トップ", r"(?:brand|logo).{0,12}トップ(?!サン)"),
    ("finish", "cracked ice", r"cracked[- ]ice"), ("finish", "prism square", r"prism square|square prism"),
    ("marks", "ride logo", r"ride (promo|logo)|pcg-?p"), ("language", "English", r"\benglish\b|英語版"), ("language", "Japanese", r"japanese|日本語版"),
]
CHAR = {"Charizard": r"charizard|リザードン", "Pikachu": r"pikachu|ピカチュウ", "Gengar": r"gengar|ゲンガー", "Munchlax": r"munchlax|ゴンベ",
        "Celebi": r"celebi|セレビィ", "Lugia": r"lugia|ルギア", "Mewtwo": r"mewtwo|ミュウツー"}
FAMILY = {"sealgum": r"seal ?gum|シールガム", "burgerking": r"burger ?king|poke ?trivia", "merlin": r"\bmerlin\b", "topsun": r"top ?sun|トップサン", "carddass": r"carddass|カードダス", "pokepark": r"pok[eé] ?park|ポケパーク|pcg-?p", "jbase": r"base set|旧裏|第1弾",
          "meiji": r"meiji|明治", "transit": r"suica|スイカ|stamp rally|スタンプラリー"}
TRAITS = {"miscut": r"mis-?cut|裁断ミス|断裁ずれ|裁断ずれ"}


def parse(text: str) -> dict:
    t = (text or "").lower(); neg = r"(?:not (?:a )?|non-?|no )"
    claims: dict[str, set] = {}
    for f, v, rx in RULES:
        if re.search(rx, t) and not re.search(r"\bnot (?:a |the )?(?:" + rx + ")", t): claims.setdefault(f, set()).add(v)
    m = re.search(r"(?<![\d/])(\d{1,3}/(?:\d{1,3}|pcg-?p))|(?:#|no\.? ?)(\d{1,3})(?!\d)", t)
    return dict(fields={k: next(iter(v)) for k, v in claims.items() if len(v) == 1},     # two values for one field cancel out
                number=(m[1] or m[2]) if m else None,
                character=next((k for k, r in CHAR.items() if re.search(r, t)), None),
                family=next((k for k, r in FAMILY.items() if re.search(r, t)), None),
                traits=[k for k, r in TRAITS.items() if re.search(r, t) and not re.search(neg + "(?:" + r + ")", t)])
