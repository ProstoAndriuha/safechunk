"""Unicode grapheme cluster segmentation using only the Python standard library."""

from __future__ import annotations

import unicodedata
from typing import NamedTuple


class Cluster(NamedTuple):
    text: str
    cp_len: int


def cp_len(text: str) -> int:
    """Return length in Unicode code points."""
    return len(text)


def _is_regional_indicator(cp: int) -> bool:
    return 0x1F1E6 <= cp <= 0x1F1FF


def _is_extend(ch: str, cp: int) -> bool:
    if cp == 0x20E3:  # combining enclosing keycap
        return True
    if 0xFE00 <= cp <= 0xFE0F or 0xE0100 <= cp <= 0xE01EF:  # variation selectors
        return True
    if 0x1F3FB <= cp <= 0x1F3FF:  # emoji skin-tone modifiers
        return True
    if 0xE0020 <= cp <= 0xE007F:  # tag characters
        return True
    if unicodedata.category(ch) in ("Mn", "Mc", "Me"):
        return True
    return False


def segment_graphemes(text: str) -> list[Cluster]:
    """Split text into atomic grapheme clusters safe for chunking."""
    clusters: list[Cluster] = []
    n = len(text)
    i = 0

    while i < n:
        ch = text[i]
        cp = ord(ch)

        # CRLF pair
        if ch == "\r" and i + 1 < n and text[i + 1] == "\n":
            clusters.append(Cluster("\r\n", 2))
            i += 2
            continue

        start = i
        i += 1

        # Regional indicator flag pairs (pair at most two)
        if _is_regional_indicator(cp):
            if i < n and _is_regional_indicator(ord(text[i])):
                i += 1
            while i < n and _is_extend(text[i], ord(text[i])):
                i += 1
            seg = text[start:i]
            clusters.append(Cluster(seg, len(seg)))
            continue

        # Base + trailing extends and ZWJ sequences
        while i < n:
            nxt = text[i]
            nxt_cp = ord(nxt)
            if _is_extend(nxt, nxt_cp):
                i += 1
                continue
            if nxt_cp == 0x200D and i + 1 < n:
                # Consume ZWJ and the following base (or RI pair) + its extends
                i += 1
                if i < n:
                    base_cp = ord(text[i])
                    i += 1
                    if _is_regional_indicator(base_cp) and i < n and _is_regional_indicator(ord(text[i])):
                        i += 1
                continue
            break

        seg = text[start:i]
        clusters.append(Cluster(seg, len(seg)))

    return clusters
