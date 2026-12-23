"""
Find and remove invisible characters in text.

Invisible characters can carry hidden messages, hide instructions aimed at AI
tools (Unicode "tag" characters) or reorder source code so it reads differently
from how it runs (bidirectional controls).
"""

import unicodedata
from typing import List, NamedTuple

__all__ = ["Finding", "scan_text", "clean_text"]

_ZERO_WIDTH = {0x00AD, 0x180E, 0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF,
               0x2061, 0x2062, 0x2063, 0x2064}
_BIDI = {0x061C, 0x200E, 0x200F, *range(0x202A, 0x202F), *range(0x2066, 0x2070)}
_TAGS = range(0xE0000, 0xE0080)
_BLACK_FLAG = '\U0001F3F4'
_JOINERS = {0x200C, 0x200D}


class Finding(NamedTuple):
    index: int      # position in the string
    line: int       # starting at 1
    column: int     # starting at 1
    codepoint: str  # e.g. "U+200B"
    name: str       # Unicode name
    kind: str       # "zero-width", "bidi" or "tag"


def _kind(cp: int):
    if cp in _ZERO_WIDTH:
        return "zero-width"
    if cp in _BIDI:
        return "bidi"
    if cp in _TAGS:
        return "tag"
    return None


def _is_normal_use(text: str, i: int) -> bool:
    """True for invisible characters that ordinary text needs."""
    cp = ord(text[i])
    if cp == 0xFEFF:
        return i == 0  # byte order mark at the start of a file
    if cp in _JOINERS:
        # Joins emoji, or letters in scripts such as Persian and Hindi.
        if i == 0 or i + 1 >= len(text):
            return False
        return all(ord(c) > 127 and _kind(ord(c)) is None
                   for c in (text[i - 1], text[i + 1]))
    if cp in _TAGS:
        # Subdivision flags: a black flag, then tag characters, then CANCEL TAG.
        j = i - 1
        while j >= 0 and ord(text[j]) in _TAGS:
            j -= 1
        k = i
        while k < len(text) and ord(text[k]) in _TAGS and ord(text[k]) != 0xE007F:
            k += 1
        return (j >= 0 and text[j] == _BLACK_FLAG
                and k < len(text) and ord(text[k]) == 0xE007F and k - j <= 8)
    return False


def scan_text(text: str) -> List[Finding]:
    """List the suspicious invisible characters in `text`."""
    if not isinstance(text, str):
        raise TypeError("text must be a string.")
    findings = []
    line, column = 1, 1
    for i, ch in enumerate(text):
        kind = _kind(ord(ch))
        if kind and not _is_normal_use(text, i):
            findings.append(Finding(i, line, column, f"U+{ord(ch):04X}",
                                    unicodedata.name(ch, "UNNAMED"), kind))
        if ch == '\n':
            line, column = line + 1, 1
        else:
            column += 1
    return findings


def clean_text(text: str) -> str:
    """Return `text` without the characters that scan_text() reports."""
    # Removing one character can expose another, so repeat until stable.
    while True:
        bad = {f.index for f in scan_text(text)}
        if not bad:
            return text
        text = ''.join(ch for i, ch in enumerate(text) if i not in bad)
