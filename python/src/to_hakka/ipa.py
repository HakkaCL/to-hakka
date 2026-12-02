"""Self-contained H++ -> IPA formatter for Standard Huiyang Hakka."""

from __future__ import annotations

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

_ONSETS: tuple[tuple[str, str], ...] = (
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
    ("h", "ʔ"),
)


def hpp_to_ipa(syllable: str, *, tone_style: str = "class") -> str:
    """Convert a Standard Huiyang H++ syllable to IPA.

    Args:
        syllable: Single H++ syllable (e.g. ``"tien1"``, ``"ngid7"``, ``"m1"``).
        tone_style: ``"class"`` (``tʰien1``), ``"value"`` (``tʰien⁴⁴``),
            or ``"chao"`` (``tʰien˦˦``).
    """
    if tone_style not in ("class", "value", "chao"):
        raise ValueError(f"Unsupported tone_style {tone_style!r}; expected 'class', 'value', or 'chao'")

    s = syllable.strip()
    if not s:
        return ""

    tone = ""
    if s[-1].isdigit():
        tone = s[-1]
        base = s[:-1]
    else:
        base = s

    if base == "m":
        seg = "m̩"
    elif base == "n":
        seg = "n̩"
    elif base == "ng":
        seg = "ŋ̍"
    else:
        onset_ipa = ""
        rest = base
        for hpp_on, ipa_on in _ONSETS:
            if rest.startswith(hpp_on):
                onset_ipa = ipa_on
                rest = rest[len(hpp_on) :]
                break
        coda_ipa = ""
        for hpp_co, ipa_co in _CODAS:
            if rest.endswith(hpp_co) and len(rest) > len(hpp_co):
                coda_ipa = ipa_co
                rest = rest[: -len(hpp_co)]
                break
        nuc = rest.replace("ii", "ɿ")
        seg = onset_ipa + nuc + coda_ipa

    if not tone:
        return seg
    if tone_style == "class":
        return seg + tone
    tv = HUIYANG_TONE_VALUES.get(tone, "")
    if not tv:
        return seg + tone
    if tone_style == "value":
        return seg + tv.translate(_SUPERSCRIPT)
    return seg + tv.translate(_CHAO)


def hps_to_ipa(syllable: str, *, tone_style: str = "class") -> str:
    """Backward-compatible alias for `hpp_to_ipa`."""
    return hpp_to_ipa(syllable, tone_style=tone_style)
