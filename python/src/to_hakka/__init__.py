"""to-hakka — Standardized Chinese-to-Hakka romanization (Standard Huiyang Hakka, H++)."""

from __future__ import annotations

from to_hakka.converter import (
    HakkaToken,
    ToHakka,
    customize,
    get_hakka,
    get_hakka_candidates,
    get_hakka_list,
    get_hakka_text,
    get_hakka_tokens,
    get_ipa,
    get_ipa_list,
    get_ipa_text,
    get_ruby_html,
)
from to_hakka.ipa import HUIYANG_TONE_VALUES, apply_nl_fuzzy, hpp_to_ipa, strip_tone

__version__ = "0.2.1"

__all__ = [
    "HUIYANG_TONE_VALUES",
    "HakkaToken",
    "ToHakka",
    "__version__",
    "apply_nl_fuzzy",
    "customize",
    "get_hakka",
    "get_hakka_candidates",
    "get_hakka_list",
    "get_hakka_text",
    "get_hakka_tokens",
    "get_ipa",
    "get_ipa_list",
    "get_ipa_text",
    "get_ruby_html",
    "hpp_to_ipa",
    "strip_tone",
]
