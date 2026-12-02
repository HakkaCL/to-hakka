"""Core Standard Huiyang Hakka G2P engine (FMM word segmentation + simp/trad bridge)."""

from __future__ import annotations

from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path

from to_hakka.ipa import hps_to_ipa

_DATA_DIR = Path(__file__).resolve().parent / "data"


def _load_tsv_multi(path: Path) -> dict[str, tuple[str, ...]]:
    out: dict[str, tuple[str, ...]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or "\t" not in line:
            continue
        key, vals = line.split("\t", 1)
        out[key] = tuple(v for v in vals.split("|") if v)
    return out


def _load_simp_trad(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or "\t" not in line:
            continue
        s, t = line.split("\t", 1)
        out[s] = t
    return out


@lru_cache(maxsize=1)
def _load_default_tables() -> tuple[
    dict[str, tuple[str, ...]],
    dict[str, tuple[str, ...]],
    dict[str, str],
]:
    chars = _load_tsv_multi(_DATA_DIR / "huiyang_chars.tsv")
    words = _load_tsv_multi(_DATA_DIR / "huiyang_words.tsv")
    simp_trad = _load_simp_trad(_DATA_DIR / "simp_trad.tsv")
    return chars, words, simp_trad


class ToHakka:
    """Standard Huiyang Hakka text-to-Hakka romanization converter."""

    def __init__(
        self,
        chars: Mapping[str, tuple[str, ...]] | None = None,
        words: Mapping[str, tuple[str, ...]] | None = None,
        simp_trad: Mapping[str, str] | None = None,
    ) -> None:
        if chars is None or words is None or simp_trad is None:
            d_chars, d_words, d_st = _load_default_tables()
            self._chars: dict[str, tuple[str, ...]] = dict(d_chars if chars is None else chars)
            self._words: dict[str, tuple[str, ...]] = dict(d_words if words is None else words)
            self._simp_trad: dict[str, str] = dict(d_st if simp_trad is None else simp_trad)
        else:
            self._chars = dict(chars)
            self._words = dict(words)
            self._simp_trad = dict(simp_trad)

        self._max_word_len = max((len(w) for w in self._words), default=1)

    def customize(self, entries: Mapping[str, str | None]) -> ToHakka:
        """Return a new converter with custom word/character overrides applied.

        Pass ``None`` as the value to remove an existing entry.
        """
        new_chars = dict(self._chars)
        new_words = dict(self._words)
        for key, val in entries.items():
            if not key:
                continue
            if len(key) == 1:
                if val is None:
                    new_chars.pop(key, None)
                else:
                    new_chars[key] = (val.strip(),)
            else:
                if val is None:
                    new_words.pop(key, None)
                else:
                    new_words[key] = (val.strip(),)
        return ToHakka(chars=new_chars, words=new_words, simp_trad=self._simp_trad)

    def _to_trad_str(self, s: str) -> str:
        st = self._simp_trad
        return "".join(st.get(ch, ch) for ch in s)

    def _lookup_word_prons(self, chunk: str) -> tuple[str, ...] | None:
        hit = self._words.get(chunk)
        if hit is not None:
            return hit
        trad = self._to_trad_str(chunk)
        if trad != chunk:
            return self._words.get(trad)
        return None

    def _lookup_char_prons(self, ch: str) -> tuple[str, ...] | None:
        hit = self._chars.get(ch)
        if hit is not None:
            return hit
        trad = self._simp_trad.get(ch)
        if trad is not None:
            return self._chars.get(trad)
        return None

    def get_hakka_candidates(self, text: str) -> list[tuple[str, list[str]]]:
        """Convert `text` into per-character `(char, candidates)` pairs in HPS-Ext."""
        out: list[tuple[str, list[str]]] = []
        n = len(text)
        i = 0
        max_len = self._max_word_len

        while i < n:
            matched_word = False
            upper = min(max_len, n - i)
            for length in range(upper, 1, -1):
                chunk = text[i : i + length]
                w_prons = self._lookup_word_prons(chunk)
                if w_prons is None:
                    continue
                primary_syls = w_prons[0].split()
                if len(primary_syls) != length:
                    continue
                # Collect per-position readings from word variants + char fallbacks
                for pos in range(length):
                    ch = chunk[pos]
                    cands: list[str] = []
                    for wp in w_prons:
                        ws = wp.split()
                        if len(ws) == length and ws[pos] not in cands:
                            cands.append(ws[pos])
                    c_prons = self._lookup_char_prons(ch)
                    if c_prons:
                        for cp in c_prons:
                            if cp not in cands:
                                cands.append(cp)
                    out.append((ch, cands))
                i += length
                matched_word = True
                break

            if not matched_word:
                ch = text[i]
                c_prons = self._lookup_char_prons(ch)
                out.append((ch, list(c_prons) if c_prons else []))
                i += 1

        return out

    def get_hakka_list(self, text: str) -> list[tuple[str, str | None]]:
        """Convert `text` into per-character `(char, hps_ext | None)` pairs."""
        return [
            (ch, cands[0] if cands else None)
            for ch, cands in self.get_hakka_candidates(text)
        ]

    def get_hakka_text(self, text: str) -> str:
        """Annotate `text` inline with HPS-Ext readings: ``今(gim1)日(ngid7)``."""
        parts: list[str] = []
        for ch, pron in self.get_hakka_list(text):
            if pron is not None:
                parts.append(f"{ch}({pron})")
            else:
                parts.append(ch)
        return "".join(parts)

    def get_hakka(self, text: str) -> str:
        """Return space-separated HPS-Ext syllables for recognized characters in `text`."""
        return " ".join(pron for _, pron in self.get_hakka_list(text) if pron is not None)

    def get_ipa_list(
        self, text: str, *, tone_style: str = "class"
    ) -> list[tuple[str, str | None]]:
        """Convert `text` into per-character `(char, ipa | None)` pairs."""
        return [
            (ch, hps_to_ipa(pron, tone_style=tone_style) if pron is not None else None)
            for ch, pron in self.get_hakka_list(text)
        ]

    def get_ipa_text(self, text: str, *, tone_style: str = "class") -> str:
        """Annotate `text` inline with IPA readings."""
        parts: list[str] = []
        for ch, pron in self.get_ipa_list(text, tone_style=tone_style):
            if pron is not None:
                parts.append(f"{ch}[{pron}]")
            else:
                parts.append(ch)
        return "".join(parts)

    def get_ipa(self, text: str, *, tone_style: str = "class") -> str:
        """Return space-separated IPA syllables for recognized characters in `text`."""
        return " ".join(
            pron for _, pron in self.get_ipa_list(text, tone_style=tone_style) if pron is not None
        )


_DEFAULT_CONVERTER: ToHakka | None = None


def _default() -> ToHakka:
    global _DEFAULT_CONVERTER
    if _DEFAULT_CONVERTER is None:
        _DEFAULT_CONVERTER = ToHakka()
    return _DEFAULT_CONVERTER


def get_hakka_list(text: str) -> list[tuple[str, str | None]]:
    return _default().get_hakka_list(text)


def get_hakka_text(text: str) -> str:
    return _default().get_hakka_text(text)


def get_hakka(text: str) -> str:
    return _default().get_hakka(text)


def get_hakka_candidates(text: str) -> list[tuple[str, list[str]]]:
    return _default().get_hakka_candidates(text)


def get_ipa_list(text: str, *, tone_style: str = "class") -> list[tuple[str, str | None]]:
    return _default().get_ipa_list(text, tone_style=tone_style)


def get_ipa_text(text: str, *, tone_style: str = "class") -> str:
    return _default().get_ipa_text(text, tone_style=tone_style)


def get_ipa(text: str, *, tone_style: str = "class") -> str:
    return _default().get_ipa(text, tone_style=tone_style)


def customize(entries: Mapping[str, str | None]) -> ToHakka:
    return _default().customize(entries)
