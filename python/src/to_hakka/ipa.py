"""Self-contained H++ -> IPA formatter and syllable helpers for Standard Huiyang Hakka."""

from __future__ import annotations

import re

HUIYANG_TONE_VALUES: dict[str, str] = {
    "1": "44",
    "2": "11",
    "3": "31",
    "5": "53",
    "7": "1",
    "8": "5",
}

_SUPERSCRIPT = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
_CHAO = str.maketrans("12345", "˩˨˧˦˥")
_TONE_SUFFIX_RE = re.compile(r"([0-9]+(?:\*[0-9]*)?)$")

_ONSETS: tuple[tuple[str, str], ...] = (
    ("'", "ʔ"),
    ("ng", "ŋ"),
    ("b", "p"),
    ("p", "pʰ"),
    ("m", "m"),
    ("f", "f"),
    ("v", "v"),
    ("d", "t"),
    ("t", "tʰ"),
    ("n", "n"),
    ("l", "l"),
    ("g", "k"),
    ("k", "kʰ"),
    ("h", "h"),
    ("z", "ts"),
    ("c", "tsʰ"),
    ("s", "s"),
)

_CODAS: tuple[tuple[str, str], ...] = (
    ("ng", "ŋ"),
    ("m", "m"),
    ("n", "n"),
    ("b", "p"),
    ("d", "t"),
    ("g", "k"),
)

_PALATALIZED_ONSETS: dict[str, str] = {
    "g": "c",
    "k": "cʰ",
    "h": "ç",
    "ng": "ɲ",
}

_SYLLABIC_MAP: dict[str, str] = {
    "m": "m̩",
    "n": "n̩",
    "ng": "ŋ̍",
}


def _split_hpp_tone(syllable: str) -> tuple[str, str]:
    m = _TONE_SUFFIX_RE.search(syllable)
    if m is None:
        return syllable, ""
    return syllable[: m.start()], m.group(1)


def _resolve_tone_value(tone: str) -> str | None:
    if "*" in tone:
        base_t, target_t = tone.split("*", 1)
        return _resolve_tone_value(target_t or base_t)
    mapped = HUIYANG_TONE_VALUES.get(tone)
    if mapped is not None:
        return mapped
    if len(tone) >= 2 and all(ch in "12345" for ch in tone):
        return tone
    return None


def strip_tone(syllable: str) -> str:
    """Remove trailing H++ tone/sandhi digits from a syllable."""
    s = syllable.strip()
    if not s:
        return ""
    base, _ = _split_hpp_tone(s)
    return base if base else s


def apply_nl_fuzzy(syllable: str) -> str:
    """Fold leading ``n-`` (excluding ``ng-`` and syllabic ``n``) to ``l-``."""
    s = syllable.strip()
    if not s:
        return ""
    base, tone = _split_hpp_tone(s)
    if base.startswith("n") and not base.startswith("ng") and base != "n":
        return "l" + base[1:] + tone
    return s


def hpp_to_ipa(syllable: str, *, tone_style: str = "class", narrow: bool = False) -> str:
    """Convert a Standard Huiyang H++ syllable to IPA.

    Args:
        syllable: Single H++ syllable (e.g. ``"tien1"``, ``"ngid7"``, ``"tien1*2"``).
        tone_style: ``"class"`` (``tʰien1``), ``"value"`` (``tʰien⁴⁴``),
            or ``"chao"`` (``tʰien˦˦``).
        narrow: If ``True``, emit unreleased checked stops (``[p̚ t̚ k̚]``) and
            palatalized velars before ``i`` (``[c cʰ ç ɲ]``).
    """
    if tone_style not in ("class", "value", "chao"):
        raise ValueError(
            f"Unsupported tone_style {tone_style!r}; expected 'class', 'value', or 'chao'"
        )

    s = syllable.strip()
    if not s:
        return ""

    base, tone = _split_hpp_tone(s)
    if not base:
        return s

    if base in _SYLLABIC_MAP:
        seg = _SYLLABIC_MAP[base]
    elif base.endswith("h") and base[:-1] in _SYLLABIC_MAP:
        seg = _SYLLABIC_MAP[base[:-1]] + "ʔ"
    else:
        hpp_onset = ""
        ipa_onset = ""
        rest = base
        for cand_on, cand_ipa in _ONSETS:
            if rest.startswith(cand_on) and len(rest) > len(cand_on) and rest[len(cand_on) :] != "h":
                hpp_onset = cand_on
                ipa_onset = cand_ipa
                rest = rest[len(cand_on) :]
                break

        hpp_coda = ""
        ipa_coda = ""
        if len(rest) > 1 and rest.endswith("h"):
            hpp_coda = "h"
            ipa_coda = "ʔ"
            rest = rest[:-1]

        nasalized = False
        if len(rest) > 2 and rest.endswith("nn"):
            nasalized = True
            rest = rest[:-2]

        if not hpp_coda:
            for cand_co, cand_ipa in _CODAS:
                if rest.endswith(cand_co) and len(rest) > len(cand_co):
                    hpp_coda = cand_co
                    ipa_coda = cand_ipa
                    rest = rest[: -len(cand_co)]
                    break

        if narrow:
            if (
                hpp_onset in _PALATALIZED_ONSETS
                and rest.startswith("i")
                and not rest.startswith("ii")
            ):
                ipa_onset = _PALATALIZED_ONSETS[hpp_onset]
            if hpp_coda in ("b", "d", "g"):
                ipa_coda += "\u031a"

        nuc = rest.replace("ii", "ɿ")
        if nasalized:
            nuc += "\u0303"
        seg = ipa_onset + nuc + ipa_coda

    if not tone:
        return seg
    if tone_style == "class":
        return seg + tone
    tv = _resolve_tone_value(tone)
    if tv is None:
        return seg + tone
    if tone_style == "value":
        return seg + tv.translate(_SUPERSCRIPT)
    return seg + tv.translate(_CHAO)
