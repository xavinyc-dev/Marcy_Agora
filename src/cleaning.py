"""Tidying typed text without changing what the person meant.

Nothing here changes capitals or shortens text.
"""

import re
import unicodedata

# Unicode counts these as letters, accents or symbols, but they show nothing.
INVISIBLE = {chr(n) for first, last in [
    (0x034F, 0x034F), (0x115F, 0x1160), (0x17B4, 0x17B5), (0x180B, 0x180F),
    (0x2800, 0x2800), (0x3164, 0x3164), (0xFE00, 0xFE0F), (0xFFA0, 0xFFA0),
    (0x13441, 0x13442), (0xE0100, 0xE01EF),
] for n in range(first, last + 1)}
# Characters that silently reverse the direction of the text around them.
REVERSING = {chr(n) for n in [*range(0x202A, 0x202F), *range(0x2066, 0x206A)]}


def _remove_controls(text: str, keep: str = "") -> str:
    # "Cc" is Unicode's group for control characters, such as the null byte.
    # The joiners emoji and some languages need are not in it, so they stay.
    return "".join(
        c for c in text
        if c in keep or (unicodedata.category(c) != "Cc" and c not in REVERSING))


def has_visible(text: str) -> bool:
    """Is there a letter, number, punctuation mark or symbol to see?"""
    return any(unicodedata.category(c)[0] in "LNPS" and c not in INVISIBLE
               for c in text)


def one_line(text: str) -> str:
    """For short fields: line breaks and runs of spaces become one space."""
    text = _remove_controls(" ".join(text.split()))
    # Again, because removing a character can leave two spaces side by side.
    text = unicodedata.normalize("NFC", " ".join(text.split()))
    return text if has_visible(text) else ""


def paragraphs(text: str) -> str:
    """For longer writing: keep the lines and spacing the person chose."""
    # Browsers send line breaks as two characters; count and save them as one.
    text = "\n".join(text.splitlines())
    text = _remove_controls(text, keep="\n\t")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    text = unicodedata.normalize("NFC", text)
    return text if has_visible(text) else ""


def same_thing_key(text: str) -> str:
    """One form for text that reads the same: "Python" and " PYTHON "."""
    # NFKC turns look-alike forms, such as wide letters, into ordinary ones.
    text = unicodedata.normalize("NFKC", one_line(text))
    text = "".join(
        c for c in text
        if unicodedata.category(c) != "Cf" and c not in INVISIBLE)
    return " ".join(text.split()).casefold()


class Invalid(ValueError):
    """What was wrong, by form field, so each message can sit by its box."""

    def __init__(self, errors: dict[str, str]):
        super().__init__(" ".join(errors.values()))
        self.errors = errors


def too_long(what: str, value: str, limit: int) -> str:
    """A message if the text is over the limit, otherwise nothing."""
    if len(value) <= limit:
        return ""
    return f"Your {what} is {len(value)} characters. The limit is {limit}."
