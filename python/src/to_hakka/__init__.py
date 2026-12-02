"""to-hakka — Standardized Chinese-to-Hakka romanization (Standard Huiyang Hakka, H++)."""

from __future__ import annotations

from to_hakka.converter import (
    ToHakka,
    customize,
    get_hakka,
    get_hakka_candidates,
    get_hakka_list,
    get_hakka_text,
    get_ipa,
    get_ipa_list,
    get_ipa_text,
)
from to_hakka.ipa import HUIYANG_TONE_VALUES, hpp_to_ipa, hps_to_ipa

__version__ = "0.1.1"

__all__ = [
    "HUIYANG_TONE_VALUES",
    "ToHakka",
    "__version__",
    "customize",
    "get_hakka",
    "get_hakka_candidates",
    "get_hakka_list",
    "get_hakka_text",
    "get_ipa",
    "get_ipa_list",
    "get_ipa_text",
    "hpp_to_ipa",
    "hps_to_ipa",
]
