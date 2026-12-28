"""Core Standard Huiyang Hakka G2P engine (Viterbi DP segmentation + simp/trad bridge)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from to_hakka.ipa import apply_nl_fuzzy, hpp_to_ipa, strip_tone

_DATA_DIR = Path(__file__).resolve().parent / "data"

_LEN_UNIT = 1000
_DEFAULT_WORD_WEIGHT = 10
_CUSTOM_WORD_WEIGHT = 1_000_000


@dataclass(frozen=True)
class HakkaToken:
    """One segmented G2P token with provenance source."""

    text: str
    prons: tuple[str, ...]
    source: str


def _escape_html(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#x27;")
    )


def _dedup_nl_fuzzy(prons: Iterable[str]) -> tuple[str, ...]:
    out: list[str] = []
    for p in prons:
        mapped = " ".join(apply_nl_fuzzy(tok) for tok in p.split())
        if mapped not in out:
            out.append(mapped)
    return tuple(out)


def _load_char_table(path: Path) -> tuple[dict[str, tuple[str, ...]], set[str], set[str]]:
    chars: dict[str, tuple[str, ...]] = {}
    variant_chars: set[str] = set()
    predicted_chars: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or "\t" not in line:
            continue
        parts = line.split("\t")
        key = parts[0]
        vals = parts[1] if len(parts) >= 2 else ""
        tag = parts[2] if len(parts) >= 3 else ""
        chars[key] = tuple(v for v in vals.split("|") if v)
        if tag == "v":
            variant_chars.add(key)
        elif tag == "p":
            predicted_chars.add(key)
    return chars, variant_chars, predicted_chars


def _load_simp_trad(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or "\t" not in line:
            continue
        s, t = line.split("\t", 1)
        out[s] = t
    return out


def _expand_default_pron(
    word: str,
    chars: Mapping[str, tuple[str, ...]],
    simp_trad: Mapping[str, str],
) -> tuple[str, ...] | None:
    syls: list[str] = []
    for ch in word:
        c_prons = chars.get(ch)
        if c_prons is None:
            trad = simp_trad.get(ch)
            if trad is not None:
                c_prons = chars.get(trad)
        if not c_prons:
            return None
        syls.append(c_prons[0])
    return (" ".join(syls),)


def _load_words_with_weights(
    path: Path,
    chars: Mapping[str, tuple[str, ...]],
    simp_trad: Mapping[str, str],
) -> tuple[dict[str, tuple[str, ...]], dict[str, int]]:
    words: dict[str, tuple[str, ...]] = {}
    weights: dict[str, int] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or "\t" not in line:
            continue
        parts = line.split("\t")
        key = parts[0]
        if not key:
            continue
        raw_prons = parts[1] if len(parts) >= 2 else ""
        if len(parts) >= 3 and parts[2]:
            wt = int(parts[2])
        else:
            wt = _DEFAULT_WORD_WEIGHT
        if raw_prons:
            prons = tuple(v for v in raw_prons.split("|") if v)
        else:
            expanded = _expand_default_pron(key, chars, simp_trad)
            if expanded is None:
                continue
            prons = expanded
        if prons:
            words[key] = prons
            weights[key] = wt
    return words, weights


@lru_cache(maxsize=1)
def _load_default_tables() -> tuple[
    dict[str, tuple[str, ...]],
    dict[str, tuple[str, ...]],
    dict[str, int],
    dict[str, str],
    frozenset[str],
    frozenset[str],
]:
    chars, variant_chars, predicted_chars = _load_char_table(_DATA_DIR / "huiyang_chars.tsv")
    simp_trad = _load_simp_trad(_DATA_DIR / "simp_trad.tsv")
    words, word_weights = _load_words_with_weights(_DATA_DIR / "huiyang_words.tsv", chars, simp_trad)
    return (
        chars,
        words,
        word_weights,
        simp_trad,
        frozenset(variant_chars),
        frozenset(predicted_chars),
    )


class ToHakka:
    """Standard Huiyang Hakka text-to-Hakka romanization converter."""

    def __init__(
        self,
        chars: Mapping[str, tuple[str, ...]] | None = None,
        words: Mapping[str, tuple[str, ...]] | None = None,
        simp_trad: Mapping[str, str] | None = None,
        word_weights: Mapping[str, int] | None = None,
        variant_chars: Iterable[str] | None = None,
        predicted_chars: Iterable[str] | None = None,
        *,
        nl_fuzzy: bool = False,
        narrow: bool = False,
        _custom_chars: frozenset[str] = frozenset(),
        _custom_words: frozenset[str] = frozenset(),
    ) -> None:
        if chars is None or words is None or simp_trad is None:
            d_chars, d_words, d_weights, d_st, d_var, d_pred = _load_default_tables()
            self._chars: dict[str, tuple[str, ...]] = dict(d_chars if chars is None else chars)
            self._words: dict[str, tuple[str, ...]] = dict(d_words if words is None else words)
            self._simp_trad: dict[str, str] = dict(d_st if simp_trad is None else simp_trad)
            if word_weights is not None:
                self._word_weights: dict[str, int] = dict(word_weights)
            elif words is None:
                self._word_weights = dict(d_weights)
            else:
                self._word_weights = {w: _DEFAULT_WORD_WEIGHT for w in self._words}
            self._variant_chars: frozenset[str] = (
                d_var if (variant_chars is None and chars is None) else frozenset(variant_chars or ())
            )
            self._predicted_chars: frozenset[str] = (
                d_pred
                if (predicted_chars is None and chars is None)
                else frozenset(predicted_chars or ())
            )
        else:
            self._chars = dict(chars)
            self._words = dict(words)
            self._simp_trad = dict(simp_trad)
            if word_weights is not None:
                self._word_weights = dict(word_weights)
            else:
                self._word_weights = {w: _DEFAULT_WORD_WEIGHT for w in self._words}
            self._variant_chars = frozenset(variant_chars or ())
            self._predicted_chars = frozenset(predicted_chars or ())

        self._nl_fuzzy = bool(nl_fuzzy)
        self._narrow = bool(narrow)
        self._custom_chars: frozenset[str] = _custom_chars
        self._custom_words: frozenset[str] = _custom_words
        self._max_word_len = max((len(w) for w in self._words), default=1)

    def customize(self, entries: Mapping[str, str | None]) -> ToHakka:
        """Return a new converter with custom word/character overrides applied.

        Pass ``None`` as the value to remove an existing entry.
        """
        new_chars = dict(self._chars)
        new_words = dict(self._words)
        new_word_weights = dict(self._word_weights)
        new_custom_chars = set(self._custom_chars)
        new_custom_words = set(self._custom_words)
        for key, val in entries.items():
            if not key:
                continue
            if len(key) == 1:
                if val is None:
                    new_chars.pop(key, None)
                    new_custom_chars.discard(key)
                else:
                    new_chars[key] = (val.strip(),)
                    new_custom_chars.add(key)
            else:
                if val is None:
                    new_words.pop(key, None)
                    new_word_weights.pop(key, None)
                    new_custom_words.discard(key)
                else:
                    new_words[key] = (val.strip(),)
                    new_word_weights[key] = _CUSTOM_WORD_WEIGHT
                    new_custom_words.add(key)
        return ToHakka(
            chars=new_chars,
            words=new_words,
            simp_trad=self._simp_trad,
            word_weights=new_word_weights,
            variant_chars=self._variant_chars,
            predicted_chars=self._predicted_chars,
            nl_fuzzy=self._nl_fuzzy,
            narrow=self._narrow,
            _custom_chars=frozenset(new_custom_chars),
            _custom_words=frozenset(new_custom_words),
        )

    def _to_trad_str(self, s: str) -> str:
        st = self._simp_trad
        return "".join(st.get(ch, ch) for ch in s)

    def _lookup_word_entry(self, chunk: str) -> tuple[tuple[str, ...], int, str] | None:
        hit = self._words.get(chunk)
        if hit is not None:
            source = "custom" if chunk in self._custom_words else "word"
            return hit, self._word_weights.get(chunk, _DEFAULT_WORD_WEIGHT), source
        trad = self._to_trad_str(chunk)
        if trad != chunk:
            t_hit = self._words.get(trad)
            if t_hit is not None:
                source = "custom" if trad in self._custom_words else "word"
                return t_hit, self._word_weights.get(trad, _DEFAULT_WORD_WEIGHT), source
        return None

    def _char_source(self, resolved_ch: str) -> str:
        if resolved_ch in self._custom_chars:
            return "custom"
        if resolved_ch in self._variant_chars:
            return "variant"
        if resolved_ch in self._predicted_chars:
            return "predicted"
        return "char"

    def _lookup_char_with_source(self, ch: str) -> tuple[tuple[str, ...], str]:
        hit = self._chars.get(ch)
        if hit is not None:
            return hit, self._char_source(ch)
        trad = self._simp_trad.get(ch)
        if trad is not None:
            t_hit = self._chars.get(trad)
            if t_hit is not None:
                return t_hit, self._char_source(trad)
        return (), "oov"

    def _lookup_char_prons(self, ch: str) -> tuple[str, ...] | None:
        prons, source = self._lookup_char_with_source(ch)
        return None if source == "oov" else prons

    def _segment_viterbi(self, text: str) -> tuple[list[int], list[tuple[tuple[str, ...], str] | None]]:
        n = len(text)
        max_len = self._max_word_len
        dp = [0] * (n + 1)
        next_end = list(range(1, n + 2))
        next_end[n] = n
        matched: list[tuple[tuple[str, ...], str] | None] = [None] * n

        for i in range(n - 1, -1, -1):
            best_score = -1
            best_end = i + 1
            best_match: tuple[tuple[str, ...], str] | None = None
            upper = min(max_len, n - i)
            for length in range(upper, 1, -1):
                chunk = text[i : i + length]
                entry = self._lookup_word_entry(chunk)
                if entry is None:
                    continue
                w_prons, w_weight, w_source = entry
                if not w_prons or len(w_prons[0].split()) != length:
                    continue
                cand = (length - 1) * _LEN_UNIT + w_weight + dp[i + length]
                if cand > best_score:
                    best_score = cand
                    best_end = i + length
                    best_match = (w_prons, w_source)

            if dp[i + 1] > best_score:
                best_score = dp[i + 1]
                best_end = i + 1
                best_match = None

            dp[i] = best_score
            next_end[i] = best_end
            matched[i] = best_match

        return next_end, matched

    def get_hakka_tokens(self, text: str, *, nl_fuzzy: bool | None = None) -> list[HakkaToken]:
        """Segment `text` into word/char tokens with provenance source."""
        if not text:
            return []
        use_fuzzy = self._nl_fuzzy if nl_fuzzy is None else nl_fuzzy
        next_end, matched = self._segment_viterbi(text)
        out: list[HakkaToken] = []
        n = len(text)
        i = 0
        while i < n:
            end = next_end[i]
            match = matched[i]
            if match is not None:
                w_prons, w_source = match
                prons = _dedup_nl_fuzzy(w_prons) if use_fuzzy else w_prons
                out.append(HakkaToken(text=text[i:end], prons=prons, source=w_source))
            else:
                ch = text[i]
                c_prons, c_source = self._lookup_char_with_source(ch)
                if use_fuzzy and c_prons:
                    c_prons = _dedup_nl_fuzzy(c_prons)
                out.append(HakkaToken(text=ch, prons=c_prons, source=c_source))
            i = end
        return out

    def get_hakka_candidates(
        self, text: str, *, nl_fuzzy: bool | None = None
    ) -> list[tuple[str, list[str]]]:
        """Convert `text` into per-character `(char, candidates)` pairs in H++."""
        n = len(text)
        if n == 0:
            return []
        use_fuzzy = self._nl_fuzzy if nl_fuzzy is None else nl_fuzzy
        next_end, matched = self._segment_viterbi(text)
        out: list[tuple[str, list[str]]] = []
        i = 0
        while i < n:
            match = matched[i]
            end = next_end[i]
            if match is not None:
                w_prons, _ = match
                length = end - i
                for pos in range(length):
                    ch = text[i + pos]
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
                    if use_fuzzy:
                        cands = list(_dedup_nl_fuzzy(cands))
                    out.append((ch, cands))
            else:
                ch = text[i]
                c_prons = self._lookup_char_prons(ch)
                cands = list(c_prons) if c_prons else []
                if use_fuzzy and cands:
                    cands = list(_dedup_nl_fuzzy(cands))
                out.append((ch, cands))
            i = end

        return out

    def get_hakka_list(
        self, text: str, *, nl_fuzzy: bool | None = None
    ) -> list[tuple[str, str | None]]:
        """Convert `text` into per-character `(char, hpp | None)` pairs."""
        return [
            (ch, cands[0] if cands else None)
            for ch, cands in self.get_hakka_candidates(text, nl_fuzzy=nl_fuzzy)
        ]

    def get_hakka_text(self, text: str, *, nl_fuzzy: bool | None = None) -> str:
        """Annotate `text` inline with H++ readings: ``今(gim1)日(ngid7)``."""
        parts: list[str] = []
        for ch, pron in self.get_hakka_list(text, nl_fuzzy=nl_fuzzy):
            if pron is not None:
                parts.append(f"{ch}({pron})")
            else:
                parts.append(ch)
        return "".join(parts)

    def get_hakka(
        self,
        text: str,
        *,
        nl_fuzzy: bool | None = None,
        toneless: bool = False,
    ) -> str:
        """Return space-separated H++ syllables for recognized characters in `text`."""
        return " ".join(
            strip_tone(pron) if toneless else pron
            for _, pron in self.get_hakka_list(text, nl_fuzzy=nl_fuzzy)
            if pron is not None
        )

    def get_ruby_html(
        self,
        text: str,
        *,
        nl_fuzzy: bool | None = None,
        toneless: bool = False,
    ) -> str:
        """Render `text` as HTML ``<ruby>`` annotations with HTML escaping."""
        parts: list[str] = []
        for ch, pron in self.get_hakka_list(text, nl_fuzzy=nl_fuzzy):
            esc_ch = _escape_html(ch)
            if pron is None:
                parts.append(esc_ch)
            else:
                rt = strip_tone(pron) if toneless else pron
                parts.append(f"<ruby>{esc_ch}<rt>{_escape_html(rt)}</rt></ruby>")
        return "".join(parts)

    def get_ipa_list(
        self,
        text: str,
        *,
        tone_style: str = "class",
        narrow: bool | None = None,
        nl_fuzzy: bool | None = None,
    ) -> list[tuple[str, str | None]]:
        """Convert `text` into per-character `(char, ipa | None)` pairs."""
        use_narrow = self._narrow if narrow is None else narrow
        return [
            (
                ch,
                hpp_to_ipa(pron, tone_style=tone_style, narrow=use_narrow)
                if pron is not None
                else None,
            )
            for ch, pron in self.get_hakka_list(text, nl_fuzzy=nl_fuzzy)
        ]

    def get_ipa_text(
        self,
        text: str,
        *,
        tone_style: str = "class",
        narrow: bool | None = None,
        nl_fuzzy: bool | None = None,
    ) -> str:
        """Annotate `text` inline with IPA readings."""
        parts: list[str] = []
        for ch, pron in self.get_ipa_list(
            text, tone_style=tone_style, narrow=narrow, nl_fuzzy=nl_fuzzy
        ):
            if pron is not None:
                parts.append(f"{ch}[{pron}]")
            else:
                parts.append(ch)
        return "".join(parts)

    def get_ipa(
        self,
        text: str,
        *,
        tone_style: str = "class",
        narrow: bool | None = None,
        nl_fuzzy: bool | None = None,
    ) -> str:
        """Return space-separated IPA syllables for recognized characters in `text`."""
        return " ".join(
            pron
            for _, pron in self.get_ipa_list(
                text, tone_style=tone_style, narrow=narrow, nl_fuzzy=nl_fuzzy
            )
            if pron is not None
        )


_DEFAULT_CONVERTER: ToHakka | None = None


def _default() -> ToHakka:
    global _DEFAULT_CONVERTER
    if _DEFAULT_CONVERTER is None:
        _DEFAULT_CONVERTER = ToHakka()
    return _DEFAULT_CONVERTER


def get_hakka_tokens(text: str, *, nl_fuzzy: bool | None = None) -> list[HakkaToken]:
    return _default().get_hakka_tokens(text, nl_fuzzy=nl_fuzzy)


def get_hakka_list(text: str, *, nl_fuzzy: bool | None = None) -> list[tuple[str, str | None]]:
    return _default().get_hakka_list(text, nl_fuzzy=nl_fuzzy)


def get_hakka_text(text: str, *, nl_fuzzy: bool | None = None) -> str:
    return _default().get_hakka_text(text, nl_fuzzy=nl_fuzzy)


def get_hakka(text: str, *, nl_fuzzy: bool | None = None, toneless: bool = False) -> str:
    return _default().get_hakka(text, nl_fuzzy=nl_fuzzy, toneless=toneless)


def get_ruby_html(text: str, *, nl_fuzzy: bool | None = None, toneless: bool = False) -> str:
    return _default().get_ruby_html(text, nl_fuzzy=nl_fuzzy, toneless=toneless)


def get_hakka_candidates(
    text: str, *, nl_fuzzy: bool | None = None
) -> list[tuple[str, list[str]]]:
    return _default().get_hakka_candidates(text, nl_fuzzy=nl_fuzzy)


def get_ipa_list(
    text: str,
    *,
    tone_style: str = "class",
    narrow: bool | None = None,
    nl_fuzzy: bool | None = None,
) -> list[tuple[str, str | None]]:
    return _default().get_ipa_list(text, tone_style=tone_style, narrow=narrow, nl_fuzzy=nl_fuzzy)


def get_ipa_text(
    text: str,
    *,
    tone_style: str = "class",
    narrow: bool | None = None,
    nl_fuzzy: bool | None = None,
) -> str:
    return _default().get_ipa_text(text, tone_style=tone_style, narrow=narrow, nl_fuzzy=nl_fuzzy)


def get_ipa(
    text: str,
    *,
    tone_style: str = "class",
    narrow: bool | None = None,
    nl_fuzzy: bool | None = None,
) -> str:
    return _default().get_ipa(text, tone_style=tone_style, narrow=narrow, nl_fuzzy=nl_fuzzy)


def customize(entries: Mapping[str, str | None]) -> ToHakka:
    return _default().customize(entries)
