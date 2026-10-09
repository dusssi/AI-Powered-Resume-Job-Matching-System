"""Neutral text helpers shared by models and schemas.

This module must stay free of imports from ``models``, ``schemas`` and
``database`` so that both layers can depend on it without cycles.
"""

import re
import unicodedata


_WHITESPACE = re.compile(r"\s+")


def normalize_skill_name(value: str) -> str:
    """Return the canonical comparison form of a skill name.

    Unicode NFKC normalization, whitespace trimmed and collapsed, then
    case-folded. This is the single implementation used for both
    request validation and the stored ``normalized_name`` column, so
    ``"C#"``, ``" c# "`` and ``"Node.JS"`` / ``"node.js"`` compare equal.
    Punctuation is preserved because it is meaningful (C++, C#, .NET).
    """

    text = unicodedata.normalize("NFKC", value)
    text = _WHITESPACE.sub(" ", text).strip()

    return text.casefold()
