"""Where to look on each kind of card.

Boxes are fractions of the card (left, top, right, bottom). One layout is drawn per product
family, by hand, once. The Topsun boxes were measured on photos of three real cards. The others describe
the drawn test cards only, so real cards of those families need their own boxes.
"""
ART = "art"
FRONT = {
    "topsun":   {"border": "rim", ART: (.055, .125, .945, .60), "name": (.27, .055, .87, .108), "card_number": (.135, .055, .24, .108), "text": (.125, .62, .885, .915)},
    "carddass": {"border": "rim", ART: (.08, .14, .92, .86), "name": (.08, .05, .70, .12), "card_number": (.72, .05, .92, .12)},
    "tcg":      {"border": "rim", ART: (.10, .12, .90, .50), "name": (.10, .05, .70, .11), "text": (.10, .54, .90, .82),
                 "marks": (.08, .86, .30, .95), "card_number": (.52, .88, .82, .94), "printing": (.84, .88, .93, .94)},
    "meiji":    {"border": "rim", ART: (.07, .06, .93, .80), "name": (.30, .84, .93, .91), "card_number": (.07, .84, .28, .91)},
}
BACK = {"back": (.02, .02, .98, .98)}
# Topsun backs are one text pattern repeated all over and cut at a different place on every card, so points cannot be
# lined up one to one. These backs are recognised by the pattern and told apart by ink colour. The pattern is the same for every character.
PATTERN_BACK = {"topsun"}
RIM = .045     # width of the border band
LABEL = {"border": "border colour", "name": "name line", "card_number": "card number", "marks": "stamp or logo area",
         "printing": "rarity-symbol area", "text": "rules text", "back": "card back", "finish": "foil pattern", "art": "artwork"}
# region -> the catalogue field it speaks about
REGION_FIELD = {"border": "border", "name": "language", "text": "language", "card_number": "card_number", "marks": "marks",
                "printing": "printing", "back": "back"}


def regions(layout: str, face: str) -> dict:
    return BACK if face == "back" else FRONT[layout]


def boxes(spec, w: int, h: int) -> list[tuple[int, int, int, int]]:
    if spec == "rim":
        m = int(RIM * w)
        e = int(.012 * w)      # stay off the cut edge
        return [(e, e, w - e, m), (e, h - m, w - e, h - e), (e, m, m, h - m), (w - m, m, w - e, h - m)]
    l, t, r, b = spec
    return [(int(l * w), int(t * h), int(r * w), int(b * h))]
