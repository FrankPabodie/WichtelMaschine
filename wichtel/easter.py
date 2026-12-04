"""Versteckte Reaktionen auf bestimmte Wörter im Wunschzettel. Pssst!"""

import random
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Reaction:
    rain: str  # Emojis, die über den Bildschirm regnen (durch Leerzeichen getrennt)
    message: str


_RULES = [
    (
        # Magic: The Gathering und Umfeld
        r"\b(mtg|magic(\s*[:\-–]?\s*(the\s+)?gathering)?|edh|c?edh|commander|booster|"
        r"planeswalker|black\s*lotus|mana|wotc|wizards\s+of\s+the\s+coast|playmat|sleeves|"
        r"mox(field)?|scryfall|foil|mythic|draft)\b",
        "🃏 ✨ 🔮 🧙",
        [
            "Dein Wunsch liegt jetzt auf dem Stack. Möchte jemand antworten?",
            "Ein Booster? Möge ein Mythic Rare drin sein! 🌟",
            "Tap all your lands – dieser Wunschzettel braucht viel Mana.",
            "Achtung, Planeswalker gesichtet! Dein Wichtel zieht schon mal eine Karte.",
            "Mulligan? Nein, dieser Wunschzettel ist eine perfekte Starthand.",
        ],
    ),
    (
        r"\blöt\w*",
        "🦎 🔥 🦎",
        [
            "Vorsicht! Die Lötlurche haben deinen Wunschzettel bemerkt …",
            "Löten? Die Lötlurche nicken anerkennend. 🦎",
        ],
    ),
    (
        r"\b(gregtech|gtnh|gt\s*new\s*horizons|minecraft|modpack)\b",
        "⛏️ ⚙️ 🔩",
        [
            "GregTech? Bis das Geschenk gecraftet ist, ist es Weihnachten 2035.",
            "Dein Wichtel braucht dafür erst mal 400 Stunden Steam-Age. ⚙️",
        ],
    ),
    (r"\bkohle\b", "🪨 🪨 🪨", ["Kohle? Da war wohl jemand unartig dieses Jahr …"]),
    (r"\bsocken\b", "🧦 🧦 🧦", ["Socken! Der Klassiker. Deine Füße sagen danke."]),
    (r"\bweltfrieden\b", "🕊️ 🌍 🕊️", ["Weltfrieden – ambitioniert! Das Budget könnte knapp werden."]),
    (r"\b(einhorn|einhörner)\b", "🦄 🌈 ✨", ["Ein Einhorn! Bitte artgerecht verpacken."]),
    (r"\b(pony|ponys)\b", "🐴 🐴 🐴", ["Ein Pony? Hoffentlich hat dein Wichtel einen großen Geschenkkarton."]),
]

_COMPILED = [(re.compile(pattern, re.IGNORECASE), rain, messages) for pattern, rain, messages in _RULES]


def wishlist_reaction(old_text, new_text):
    """Gibt eine Reaktion zurück, wenn ein Stichwort NEU in den Wunschzettel kam."""
    for pattern, rain, messages in _COMPILED:
        if pattern.search(new_text or "") and not pattern.search(old_text or ""):
            return Reaction(rain=rain, message=random.choice(messages))
    return None


NOT_FOUND_EXCUSES = [
    "Sie haben diese Seite angelötet – und jetzt hält sie nicht mehr.",
    "Ein Lötlurch wurde zuletzt mit dieser Seite unterm Arm gesehen.",
    "Die Seite wurde zu Lötzinn eingeschmolzen.",
    "Kalte Lötstelle. Die Seite hat keinen Kontakt mehr.",
    "Die Lötlurche brauchten dringend Kupfer. Sorry.",
    "Hier war mal eine Seite. Jetzt ist hier nur noch Flussmittel.",
]


def not_found_excuse():
    return random.choice(NOT_FOUND_EXCUSES)
