#!/usr/bin/env python3
"""Compile the Standard Huiyang lexicon for `to-hakka` and `hakka`.

Standard Huiyang (General Huiyang / Xin-Hui standard):
- Six tones: 1 (44), 2 (11), 3 (31), 5 (53), 7 (1), 8 (5)
- Preserves n / l distinction (`n` for Middle Chinese Ni/Niang initials, `l` for Lai)
- Preserves medial `i` in Division III/IV rimes (`ien`/`ied`: 天 tien1, 月 ngied8)
- Preserves `u` in Yu-III dental/palatal initials (豬 zu1, 書 su1)
- Preserves `eu` in Liu rime group (頭 teu2, 狗 geu3), unifying 歐-series to `eu` (歐 eu1, 嘔 eu3, 漚 eu5)
- Voiced departing tone (古濁去) merges into departing tone 5 (病 piang5, 飯 fan5)

Primary lexical backbone:
- Hakka-Char-Tables `hongkong-newterritories` (11,816 unique chars, 99.4% core coverage)
- Hakka-Word-Tables `hongkong-newterritories` (26,634 curated first-hand words)
- Supplemented with missing Huiyang-specific characters from `huiyang-danshui`,
  `huiyang-1987`, and `huidong-daling`
- `n` / `l` restoration verified across 7 n/l-distinguishing curated Hakka tables,
  8 n/l-distinguishing MCPDict varieties (incl. Sabah Huiyang Hakka), and Guangyun
- Polyphonic default readings ranked empirically using word-corpus frequency
  and Huiyang consensus tie-breaking, with a small curated override list for
  standalone functional morphemes.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

_PY_SRC = Path(__file__).resolve().parents[1] / "python" / "src"
if str(_PY_SRC) not in sys.path:
    sys.path.insert(0, str(_PY_SRC))
from to_hakka.ipa import hpp_to_ipa  # noqa: E402

HANZI_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U000323af]")
_SPLIT_ONSETS: tuple[str, ...] = (
    "ng", "b", "p", "m", "f", "v", "d", "t", "n", "l", "g", "k", "h", "z", "c", "s",
)
STANDARD_CHAR_REL_SOURCES: tuple[str, ...] = (
    "hongkong-newterritories/香港新界.tsv",
    "huiyang-1987/惠陽1987.tsv",
    "huiyang-danshui/惠陽淡水.tsv",
    "huidong-daling/惠東大嶺.tsv",
)

# Curated standalone primary reading overrides where compound-word counts in
# HKILANG skew away from the canonical standalone character reading.
STANDALONE_PRIMARY_OVERRIDES: dict[str, str] = {
    "的": "did7",  # 單字「的」通常讀陰入 did7
    "分": "fun1",  # 單字「分」（分開／一分）讀陰平 fun1；複合詞（分數/充分）仍由詞表匹配 fun5
    "發": "fad7",  # 單字「發」通用文讀 fad7；口語詞（發夢/發冷）仍由詞表匹配 bod7
    "知": "zi1",   # 單字「知」讀陰平 zi1（口語亦讀 di1）
    "坐": "co1",   # 客語「坐」常用讀 co1（亦作 co5）
    "會": "voi5",  # 客語能願動詞「會」讀 voi5；名詞「會議/開會」由詞表匹配 fui5
    "重": "cung5", # 輕重之「重」cung5；重複詞由詞表匹配 cung2
    "還": "han2",  # 副詞「還」han2
}

# Canonical Hakka orthography glyph variants missing from HKILANG char table
# (same morpheme & exact reading verified across Hakka-Char-Tables).
HAKKA_VARIANT_CHARS: dict[str, list[str]] = {
    "𠊎": ["ngai2"],  # First-person pronoun variant of 厓 (ngai2)
}

# Curated edge-case guards for n/l restoration:
# - FORCE_N_CHARS: verified n-initial Hakka/Huiyang morphemes (incl. Sabah Huiyang `諗 nem3`, `燶 nung1`)
# - FORCE_L_CHARS: verified Lai/Duan initials kept as l-initial (consistent with `吝 lin5`, `懶 lan1`)
FORCE_N_CHARS: frozenset[str] = frozenset({"燶", "㶶", "諗", "攆", "撵", "嬝", "氖", "吶", "呐"})
FORCE_L_CHARS: frozenset[str] = frozenset({"嬾", "襠", "裆", "藺", "蔺", "躪", "躏"})

NL_CORE_TABLES: tuple[tuple[str, str, int], ...] = (
    ("hy87", "huiyang-1987/惠陽1987.tsv", 2),
    ("hd", "huidong-daling/惠東大嶺.tsv", 2),
    ("mx", "meixian/梅縣.tsv", 1),
    ("xn", "xingning/興寧.tsv", 1),
    ("wh", "wuhua/五華.tsv", 1),
    ("db", "dabu-baihou/大埔百侯.tsv", 1),
    ("ct", "changting/長汀.tsv", 1),
)

NL_MCPDICT_VARIETIES: tuple[str, ...] = (
    "臺灣四縣腔",
    "臺灣海陸腔",
    "梅縣",
    "平遠",
    "蕉嶺",
    "亞庇客家話",
    "1900梅惠",
    "1926綜合",
)

# Normalize OpenCC s2t Kangxi/variant targets to modern HKILANG Traditional orthography.
OPENCC_TARGET_NORMALIZE: dict[str, str] = {
    "爲": "為",
    "衆": "眾",
    "啓": "啟",
    "麪": "麵",
    "綫": "線",
    "眞": "真",
    "敎": "教",
    "僞": "偽",
    "羣": "群",
    "峯": "峰",
}

# Source chars preferred verbatim by HKILANG Traditional words (excluded from simp_trad).
HKILANG_PREFERRED_SOURCE_CHARS: frozenset[str] = frozenset(
    {"卧", "台", "吁", "吃", "岩", "岳", "户", "灶", "熏", "痴", "粽", "葱", "虱", "霉", "峰", "群"}
)

# Standalone simplified chars that intentionally keep their own primary reading while
# ambiguous compounds resolve via simp_trad / simplified word aliases.
KEEP_SIMP_PRIMARY_CHARS: frozenset[str] = frozenset({"干"})

DEFAULT_WORD_WEIGHT = 10
MODERN_DELTA_WEIGHT_FLOOR = 60


def normalize_huiyang_syllable(syl: str) -> str:
    """Apply base Standard Huiyang normalization (glottal `'iu` -> `eu`) to one H++ syllable."""
    s = syl.strip()
    if not s:
        return s
    # Unify 歐-series glottal `'iu` -> `eu` (matching Huiyang 1987 & Liu rime `eu`)
    if s.startswith("'iu") and len(s) >= 4 and s[3:].isdigit():
        return "eu" + s[3:]
    return s


def restore_n_onset(syl: str) -> str:
    """Restore `l-` onset to `n-` for a verified n-initial character."""
    if syl.startswith("l"):
        return "n" + syl[1:]
    return syl


def load_tsv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def build_simp_trad_map(char_tables_dir: Path) -> dict[str, str]:
    """Extract deterministic simplified -> traditional single-char map across core tables."""
    work_map = char_tables_dir.parent / "Hakka-Char-Tables-Work" / "data" / "_簡繁對應.tsv"
    s2t_candidates: dict[str, Counter[str]] = defaultdict(Counter)

    if work_map.exists():
        with work_map.open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f, delimiter="\t"):
                direction = row.get("方向", "").strip()
                src = row.get("來源字", "").strip()
                dst = row.get("對應字", "").strip()
                if len(src) != 1 or len(dst) != 1 or src == dst:
                    continue
                if direction == "繁→簡":
                    s2t_candidates[dst][src] += 10
                elif direction == "簡→繁":
                    s2t_candidates[src][dst] += 10

    for tsv in sorted((char_tables_dir / "data").glob("*/*.tsv")):
        rows = load_tsv(tsv)
        if not rows:
            continue
        ck = next(iter(rows[0].keys()))
        by_pron_trad: dict[str, list[str]] = defaultdict(list)
        by_pron_simp: dict[str, list[str]] = defaultdict(list)
        for r in rows:
            ch = r[ck]
            form = r.get("字形", "")
            kp = r.get("客拼", "")
            if len(ch) != 1 or not kp:
                continue
            if form == "繁":
                by_pron_trad[kp].append(ch)
            elif form == "簡":
                by_pron_simp[kp].append(ch)
        for kp, simps in by_pron_simp.items():
            trads = by_pron_trad.get(kp, [])
            if len(set(simps)) == 1 and len(set(trads)) == 1:
                s, t = simps[0], trads[0]
                if s != t:
                    s2t_candidates[s][t] += 1

    result: dict[str, str] = {}
    for s, counter in sorted(s2t_candidates.items()):
        top = counter.most_common(2)
        if len(top) == 1 or top[0][1] > top[1][1]:
            result[s] = top[0][0]
    return result


def build_n_onset_char_set(
    char_tables_dir: Path,
    mcpdict_dir: Path,
    guangyun_csv: Path,
    simp_trad: dict[str, str],
    candidate_chars: set[str],
) -> set[str]:
    """Identify n-initial characters deterministically using Hakka tables + MCPDict + Guangyun."""
    core_votes: dict[str, Counter[str]] = defaultdict(Counter)
    for _name, rel_path, weight in NL_CORE_TABLES:
        path = char_tables_dir / "data" / rel_path
        if not path.exists():
            continue
        seen: dict[str, set[str]] = defaultdict(set)
        rows = load_tsv(path)
        ck = next(iter(rows[0].keys()))
        for r in rows:
            on = r.get("聲母", "")
            if on in ("n", "l"):
                seen[r[ck]].add(on)
        for ch, ons in seen.items():
            for on in ons:
                core_votes[ch][on] += weight

    mcp_votes: dict[str, Counter[str]] = defaultdict(Counter)
    for var_name in NL_MCPDICT_VARIETIES:
        tsv = mcpdict_dir / "data" / f"{var_name}.tsv"
        if not tsv.exists():
            continue
        seen = defaultdict(set)
        for line in tsv.read_text(encoding="utf-8").splitlines():
            if not line or line.startswith("#") or "\t" not in line:
                continue
            parts = line.split("\t")
            if len(parts) < 2:
                continue
            ch = parts[0]
            for seg in parts[1].replace(",", " ").split():
                clean = seg.lstrip("-=+*@?")
                if clean.startswith("n") and not clean.startswith("n̩"):
                    seen[ch].add("n")
                elif clean.startswith("l"):
                    seen[ch].add("l")
        for ch, ons in seen.items():
            for on in ons:
                mcp_votes[ch][on] += 1

    gy_initials: dict[str, set[str]] = defaultdict(set)
    if guangyun_csv.exists():
        with guangyun_csv.open(encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                ch = r.get("字頭", "").strip()
                pos = r.get("音韻地位", "").strip()
                if ch and pos:
                    gy_initials[ch].add(pos[0])

    n_chars: set[str] = set()
    for ch in candidate_chars:
        if ch in FORCE_L_CHARS:
            continue
        if ch in FORCE_N_CHARS:
            n_chars.add(ch)
            continue

        cands = [ch]
        if ch in simp_trad:
            cands.append(simp_trad[ch])

        cn = max(core_votes[c]["n"] for c in cands)
        cl = max(core_votes[c]["l"] for c in cands)
        mn = max(mcp_votes[c]["n"] for c in cands)
        ml = max(mcp_votes[c]["l"] for c in cands)
        gy: set[str] = set()
        for c in cands:
            gy |= gy_initials[c]
        gy_n = bool(gy & {"泥", "娘", "孃"})
        gy_l = "來" in gy

        tot_n = cn + mn
        tot_l = cl + ml
        if tot_n > 0 and tot_l == 0:
            n_chars.add(ch)
        elif tot_n > 0 and tot_l > 0:
            if gy_n and not gy_l and tot_n >= 2:
                n_chars.add(ch)
            elif gy_l and not gy_n and tot_l >= 2:
                continue
            elif tot_n >= tot_l * 2:
                n_chars.add(ch)
        elif tot_n == 0 and tot_l == 0 and gy_n and not gy_l:
            n_chars.add(ch)

    return n_chars


def split_hpp_syllable(syl: str) -> tuple[str, str, str]:
    """Split a Standard Huiyang H++ syllable into `(onset, rime, tone)`."""
    s = syl.strip()
    if not s:
        return "", "", ""
    tone = s[-1] if s[-1].isdigit() else ""
    base = s[:-1] if tone else s
    if base in ("m", "n", "ng"):
        return "", base, tone
    for onset in _SPLIT_ONSETS:
        if base.startswith(onset):
            return onset, base[len(onset) :], tone
    return "", base, tone


def export_standard_tsvs(
    *,
    chars_ranked: dict[str, list[str]],
    words_map: dict[str, list[str]],
    char_tables_dir: Path,
    word_tables_dir: Path,
    out_dir: Path,
) -> dict[str, int]:
    """Export headed 10-col char / 7-col word TSVs matching Hakka-Char/Word-Tables.

    Compact runtime TSVs (`data/huiyang_{chars,words}.tsv`) stay untouched for
    zero-impact Python/JS/Rust runtimes, while `data/standard/` exposes full
    `字形`, `UCODE`, `聲母`/`韻母`/`聲調`, `音標`, `字數`, `類型`, `來源`, `註釋`.
    """
    trad_char_allow: set[str] = {"𠊎"}
    trad_pairs: set[tuple[str, str]] = {("𠊎", "ngai2")}
    simp_only_pairs: set[tuple[str, str]] = set()
    char_forms: dict[str, set[str]] = defaultdict(set)

    for rel in STANDARD_CHAR_REL_SOURCES:
        p = char_tables_dir / "data" / rel
        if not p.exists():
            continue
        rows = load_tsv(p)
        if not rows:
            continue
        ck = next(iter(rows[0].keys()))
        for r in rows:
            ch = r[ck].strip()
            kp = r.get("客拼", "").strip()
            form = r.get("字形", "").strip()
            if len(ch) != 1 or not kp:
                continue
            char_forms[ch].add(form)
            norm_p = ("eu" + kp[3:]) if kp.startswith("'iu") else kp
            if form in ("繁", "通"):
                trad_char_allow.add(ch)
                trad_pairs.add((ch, norm_p))
                if norm_p.startswith("l"):
                    trad_pairs.add((ch, "n" + norm_p[1:]))
            elif form == "簡":
                simp_only_pairs.add((ch, norm_p))
                if norm_p.startswith("l"):
                    simp_only_pairs.add((ch, "n" + norm_p[1:]))
    simp_only_pairs -= trad_pairs

    hk_word_types: dict[str, str] = {}
    hk_wp = word_tables_dir / "data/hongkong-newterritories/香港新界.tsv"
    if hk_wp.exists():
        for r in load_tsv(hk_wp):
            wk = next(iter(r.keys()))
            w = r[wk].strip()
            if w and w not in hk_word_types:
                hk_word_types[w] = r.get("類型", "詞").strip() or "詞"

    # Non-frame Traditional words contribute their characters to trad_char_allow
    for word in words_map:
        if "□" in word or "…" in word:
            continue
        han = HANZI_RE.findall(word)
        if len(han) < 2:
            continue
        if hk_word_types.get(word, "詞") == "框式":
            continue
        trad_char_allow.update(han)

    std_dir = out_dir / "data" / "standard"
    std_dir.mkdir(parents=True, exist_ok=True)
    std_chars_tsv = std_dir / "惠陽標準_chars.tsv"
    std_words_tsv = std_dir / "惠陽標準_words.tsv"

    n_char_rows = 0
    n_trad_char_rows = 0
    with std_chars_tsv.open("w", encoding="utf-8", newline="\n") as f:
        f.write("#字\t字形\tUCODE\t客拼\t聲母\t韻母\t聲調\t音標\t來源\t註釋\n")
        for ch, prons in chars_ranked.items():
            forms = char_forms.get(ch, set())
            is_strict_trad = ("繁" in forms) and ("通" not in forms)
            ucode = f"U+{ord(ch):04X}"
            kept_idx = 0
            for raw_p in prons:
                p = raw_p.strip()
                if not p:
                    continue
                if ch in trad_char_allow and (ch, p) not in simp_only_pairs:
                    form = "繁" if is_strict_trad else "通"
                    n_trad_char_rows += 1
                    note = "" if kept_idx == 0 else "又讀"
                    kept_idx += 1
                else:
                    form = "簡"
                    note = ""
                onset, rime, tone = split_hpp_syllable(p)
                ipa = hpp_to_ipa(p, tone_style="class")
                f.write(
                    f"{ch}\t{form}\t{ucode}\t{p}\t{onset}\t{rime}\t{tone}\t{ipa}\tto-hakka標準惠陽\t{note}\n"
                )
                n_char_rows += 1

    n_word_rows = 0
    with std_words_tsv.open("w", encoding="utf-8", newline="\n") as f:
        f.write("#詞\t客拼\t音標\t字數\t類型\t來源\t註釋\n")
        for word, prons in sorted(words_map.items()):
            etype = hk_word_types.get(word, "詞")
            han_len = len(HANZI_RE.findall(word))
            for idx, raw_p in enumerate(prons):
                p = raw_p.strip()
                if not p:
                    continue
                ipa = " ".join(hpp_to_ipa(tok, tone_style="class") for tok in p.split())
                note = "" if idx == 0 else "又讀"
                f.write(f"{word}\t{p}\t{ipa}\t{han_len}\t{etype}\tto-hakka標準惠陽\t{note}\n")
                n_word_rows += 1

    return {
        "standard_char_rows": n_char_rows,
        "standard_trad_char_rows": n_trad_char_rows,
        "standard_word_rows": n_word_rows,
        "standard_chars_kb": round(std_chars_tsv.stat().st_size / 1024, 1),
        "standard_words_kb": round(std_words_tsv.stat().st_size / 1024, 1),
    }


def _load_compact_tsv(path: Path) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or "\t" not in line:
            continue
        key, prons_str = line.split("\t", 1)
        key = key.strip()
        prons = [p.strip() for p in prons_str.split("|") if p.strip()]
        if key and prons:
            out[key] = prons
    return out


def _read_upstream_tsv(path: Path) -> list[list[str]]:
    rows: list[list[str]] = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#") or "\t" not in line:
            continue
        rows.append([part.strip() for part in line.split("\t")])
    return rows


def build_clean_simp_trad_map(
    runtime_chars: dict[str, list[str]],
    runtime_words: dict[str, list[str]],
    fallback_path: Path,
) -> tuple[dict[str, str], str]:
    """Build clean OpenCC s2t BMP map normalized to HKILANG Traditional orthography."""
    try:
        import opencc  # type: ignore[import-not-found]
    except ImportError:
        print("WARNING: opencc not installed; falling back to existing simp_trad.tsv", file=sys.stderr)
        if fallback_path.exists():
            out: dict[str, str] = {}
            for line in fallback_path.read_text(encoding="utf-8").splitlines():
                if not line or "\t" not in line:
                    continue
                s, t = line.split("\t", 1)
                out[s.strip()] = t.strip()
            return out, "fallback_tsv"
        return {}, "empty"

    s2t = opencc.OpenCC("s2t")
    word_chars: set[str] = {ch for w in runtime_words for ch in w}
    clean_st: dict[str, str] = {}
    for cp in range(0x3400, 0xA000):
        s = chr(cp)
        if s in HKILANG_PREFERRED_SOURCE_CHARS:
            continue
        t = s2t.convert(s)
        if len(t) != 1:
            continue
        t = OPENCC_TARGET_NORMALIZE.get(t, t)
        if t == s:
            continue
        if t in runtime_chars or t in word_chars:
            clean_st[s] = t
    return clean_st, "opencc_s2t_clean"


def load_corpus_priors(path: Path) -> dict[str, float]:
    priors: dict[str, float] = {}
    if not path.exists():
        return priors
    with path.open(encoding="utf-8") as f:
        hdr = f.readline().strip().split("\t")
        if "balanced_ppm" not in hdr:
            return priors
        ppm_idx = hdr.index("balanced_ppm")
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) <= ppm_idx:
                continue
            w = parts[0].strip()
            if not w:
                continue
            try:
                ppm = float(parts[ppm_idx])
            except ValueError:
                continue
            if ppm > priors.get(w, 0.0):
                priors[w] = ppm
    return priors


def quantize_word_weight(ppm: float, *, floor: int = DEFAULT_WORD_WEIGHT) -> int:
    if ppm > 0.0:
        wt = max(20, min(255, int(round(20.0 * math.log10(ppm * 100.0 + 1.0) + 20.0))))
        return max(floor, wt)
    return floor


def _load_n_onset_cache(path: Path) -> set[str]:
    chars: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if len(s) == 1:
            chars.add(s)
    return chars


def _save_n_onset_cache(path: Path, n_chars: set[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write("# Verified Standard Huiyang n-onset characters (Ni/Niang initials preserved vs Lai).\n")
        f.write("# Generated deterministically from Hakka-Char-Tables, 8 MCPDict varieties, and Guangyun.\n")
        f.write("# Regenerate with: python3 scripts/build_huiyang_lexicon.py --refresh-nl-cache\n")
        for ch in sorted(n_chars):
            f.write(ch + "\n")


def build_lexicon(
    char_tables_dir: Path,
    word_tables_dir: Path,
    mcpdict_dir: Path,
    guangyun_csv: Path,
    out_dir: Path,
    *,
    corpus_priors_path: Path | None = None,
    upstream_dir: Path | None = None,
    refresh_nl_cache: bool = False,
    standard_only: bool = False,
) -> dict[str, int | float | str]:
    hk_char_path = char_tables_dir / "data/hongkong-newterritories/香港新界.tsv"
    hk_word_path = word_tables_dir / "data/hongkong-newterritories/香港新界.tsv"
    ds_char_path = char_tables_dir / "data/huiyang-danshui/惠陽淡水.tsv"
    hy87_char_path = char_tables_dir / "data/huiyang-1987/惠陽1987.tsv"
    hd_char_path = char_tables_dir / "data/huidong-daling/惠東大嶺.tsv"
    up_dir = upstream_dir or (out_dir / "upstream")
    nl_cache_path = up_dir / "nl_n_onset_chars.txt"

    # 1. Load or build verified n-onset char set (Clean-Room cache avoids private paths)
    if nl_cache_path.exists() and not refresh_nl_cache:
        n_onset_chars = _load_n_onset_cache(nl_cache_path)
        nl_source = "upstream_cache"
        raw_chars = load_tsv(hk_char_path)
        ck_hk = next(iter(raw_chars[0].keys()))
        raw_words = load_tsv(hk_word_path)
        wk_hk = next(iter(raw_words[0].keys()))
    else:
        l1_simp_trad = build_simp_trad_map(char_tables_dir)
        raw_chars = load_tsv(hk_char_path)
        ck_hk = next(iter(raw_chars[0].keys()))
        raw_words = load_tsv(hk_word_path)
        wk_hk = next(iter(raw_words[0].keys()))

        candidate_chars: set[str] = {r[ck_hk].strip() for r in raw_chars if len(r[ck_hk].strip()) == 1}
        for r in raw_words:
            for ch in r[wk_hk].strip():
                candidate_chars.add(ch)
        for path in (ds_char_path, hy87_char_path, hd_char_path):
            rows = load_tsv(path)
            ck = next(iter(rows[0].keys()))
            for r in rows:
                ch = r[ck].strip()
                if len(ch) == 1:
                    candidate_chars.add(ch)

        n_onset_chars = build_n_onset_char_set(
            char_tables_dir, mcpdict_dir, guangyun_csv, l1_simp_trad, candidate_chars
        )
        if refresh_nl_cache or not nl_cache_path.exists():
            _save_n_onset_cache(nl_cache_path, n_onset_chars)
        nl_source = "recomputed"

    def norm_char_syl(ch: str, syl: str) -> str:
        s = normalize_huiyang_syllable(syl)
        if ch in n_onset_chars:
            return restore_n_onset(s)
        return s

    # 3. Load & normalize HK words with per-character n/l restoration
    layer1_words_map: dict[str, list[str]] = defaultdict(list)
    word_char_freq: dict[str, Counter[str]] = defaultdict(Counter)
    word_n_tokens_restored = 0

    for r in raw_words:
        word = r[wk_hk].strip()
        raw_syls = [normalize_huiyang_syllable(t) for t in r["客拼"].split()]
        if not word or not raw_syls:
            continue
        if len(word) == len(raw_syls):
            fixed_syls = []
            for ch, syl in zip(word, raw_syls, strict=True):
                ns = restore_n_onset(syl) if ch in n_onset_chars else syl
                if ns != syl:
                    word_n_tokens_restored += 1
                fixed_syls.append(ns)
            pron = " ".join(fixed_syls)
            for ch, syl in zip(word, fixed_syls, strict=True):
                word_char_freq[ch][syl] += 1
        else:
            pron = " ".join(raw_syls)

        if pron not in layer1_words_map[word]:
            layer1_words_map[word].append(pron)

    # 4. Load Huiyang consensus support counts (Danshui, HY1987, Huidong)
    hy_support: dict[str, Counter[str]] = defaultdict(Counter)
    hy_extra_chars: dict[str, list[str]] = defaultdict(list)
    for path in (ds_char_path, hy87_char_path, hd_char_path):
        rows = load_tsv(path)
        ck = next(iter(rows[0].keys()))
        for r in rows:
            ch = r[ck].strip()
            if len(ch) != 1 or not r["客拼"].strip():
                continue
            pron = norm_char_syl(ch, r["客拼"])
            hy_support[ch][pron] += 1
            if pron not in hy_extra_chars[ch]:
                hy_extra_chars[ch].append(pron)

    # 5. Load HK char table and apply Standard Huiyang normalization + n/l restoration
    chars_raw: dict[str, list[str]] = defaultdict(list)
    for r in raw_chars:
        ch = r[ck_hk].strip()
        if len(ch) != 1 or not r["客拼"].strip():
            continue
        pron = norm_char_syl(ch, r["客拼"])
        if pron not in chars_raw[ch]:
            chars_raw[ch].append(pron)

    # 6. Supplement missing characters from Huiyang tables & standard Hakka variants
    supplemented = 0
    for ch, prons in hy_extra_chars.items():
        if ch not in chars_raw:
            chars_raw[ch] = list(prons)
            supplemented += 1
    for ch, prons in HAKKA_VARIANT_CHARS.items():
        if ch not in chars_raw:
            chars_raw[ch] = list(prons)
            supplemented += 1

    # 7. Ensure every character occurring in a valid word has its reading in chars_raw
    for ch, counter in word_char_freq.items():
        if ch not in chars_raw:
            chars_raw[ch] = [p for p, _ in counter.most_common()]

    # 8. Rank polyphonic readings by: override -> word corpus freq -> Huiyang support -> original order
    layer1_chars_ranked: dict[str, list[str]] = {}
    for ch, prons in sorted(chars_raw.items()):
        if len(prons) == 1:
            layer1_chars_ranked[ch] = prons
            continue
        override = STANDALONE_PRIMARY_OVERRIDES.get(ch)
        wf = word_char_freq.get(ch, Counter())
        hs = hy_support.get(ch, Counter())

        def sort_key(
            item: tuple[int, str],
            *,
            override: str | None = override,
            wf: Counter[str] = wf,
            hs: Counter[str] = hs,
        ) -> tuple[int, int, int, int]:
            idx, p = item
            is_override = 0 if (override and p == override) else 1
            return (is_override, -wf.get(p, 0), -hs.get(p, 0), idx)

        layer1_chars_ranked[ch] = [p for _, p in sorted(enumerate(prons), key=sort_key)]

    # 9. Export pure Layer-1 standard TSVs BEFORE applying ANY runtime G2P overlay!
    std_stats = export_standard_tsvs(
        chars_ranked=layer1_chars_ranked,
        words_map=layer1_words_map,
        char_tables_dir=char_tables_dir,
        word_tables_dir=word_tables_dir,
        out_dir=out_dir,
    )
    if standard_only:
        return {"nl_source": nl_source, "n_onset_cache_size": len(n_onset_chars), **std_stats}

    # 10. Apply runtime G2P overlays (strictly isolated from data/standard/)
    runtime_chars: dict[str, list[str]] = {k: list(v) for k, v in layer1_chars_ranked.items()}
    runtime_words: dict[str, list[str]] = {k: list(v) for k, v in layer1_words_map.items()}
    variant_chars: set[str] = set()
    predicted_chars: set[str] = set()

    # 10a. Char supplement (尞, secondary 个:ge5, TshetUinh missing common chars)
    char_supp_added = 0
    for row in _read_upstream_tsv(up_dir / "char_supplement.tsv"):
        if len(row) < 2:
            continue
        ch, syl = row[0], row[1]
        src = row[2] if len(row) >= 3 else ""
        if len(ch) != 1 or not syl:
            continue
        if ch not in runtime_chars:
            runtime_chars[ch] = [syl]
            char_supp_added += 1
            if src == "tshetuinh_common":
                predicted_chars.add(ch)
        elif syl not in runtime_chars[ch]:
            runtime_chars[ch].append(syl)
            char_supp_added += 1

    # 10b. Traditional-to-Traditional variant borrow (邨<-村, 綫<-線, 麪<-麵, etc.)
    variant_added = 0
    for row in _read_upstream_tsv(up_dir / "variant_borrow.tsv"):
        if len(row) < 2:
            continue
        variant, src = row[0], row[1]
        if len(variant) == 1 and variant not in runtime_chars and src in runtime_chars:
            runtime_chars[variant] = list(runtime_chars[src])
            variant_chars.add(variant)
            variant_added += 1

    # 10c. Build clean OpenCC s2t simp_trad map & eliminate Cat-A simp/trad primary divergences
    clean_simp_trad, st_source = build_clean_simp_trad_map(
        runtime_chars, runtime_words, out_dir / "data" / "simp_trad.tsv"
    )
    simp_chars_pruned = 0
    simp_chars_reordered = 0
    for s, t in sorted(clean_simp_trad.items()):
        if s in KEEP_SIMP_PRIMARY_CHARS or s in variant_chars or t not in runtime_chars:
            continue
        trad_prons = runtime_chars[t]
        old_simp_prons = runtime_chars.get(s, [])
        merged = list(trad_prons) + [p for p in old_simp_prons if p not in trad_prons]
        if merged == trad_prons:
            if s in runtime_chars:
                runtime_chars.pop(s, None)
                simp_chars_pruned += 1
        else:
            if runtime_chars.get(s) != merged:
                runtime_chars[s] = merged
                simp_chars_reordered += 1

    def lookup_runtime_char(ch: str) -> list[str]:
        if ch in runtime_chars:
            return runtime_chars[ch]
        t = clean_simp_trad.get(ch)
        if t and t in runtime_chars:
            return runtime_chars[t]
        return []

    # 10d. Curated runtime word fixes (never mutates data/standard/)
    runtime_fixes_applied = 0
    for row in _read_upstream_tsv(up_dir / "runtime_word_fixes.tsv"):
        if len(row) < 2:
            continue
        w, pron = row[0], row[1]
        if not w or not pron:
            continue
        runtime_words[w] = [pron]
        runtime_fixes_applied += 1

    # 10e. Curated modern_delta.tsv (strictly non-overwriting & attested-reading validated)
    modern_delta_words: set[str] = set()
    for row in _read_upstream_tsv(up_dir / "modern_delta.tsv"):
        if len(row) < 2:
            continue
        w, pron = row[0], row[1]
        if not w or not pron or w in runtime_words:
            continue
        syls = pron.split()
        if len(syls) != len(w):
            raise ValueError(f"modern_delta length mismatch: {w!r} -> {pron!r}")
        for ch, syl in zip(w, syls, strict=True):
            cands = lookup_runtime_char(ch)
            if syl not in cands:
                raise ValueError(
                    f"modern_delta unattested reading in {w!r}: {ch}:{syl} not in {cands}"
                )
        runtime_words[w] = [pron]
        modern_delta_words.add(w)

    # 10f. Quantized 1-byte Viterbi weights from corpus_priors.tsv
    cp_path = corpus_priors_path or (out_dir.parent / "rime-hakka/data/corpus_priors.tsv")
    corpus_priors = load_corpus_priors(cp_path)
    word_weights: dict[str, int] = {}
    for w in runtime_words:
        floor = MODERN_DELTA_WEIGHT_FLOOR if w in modern_delta_words else DEFAULT_WORD_WEIGHT
        word_weights[w] = quantize_word_weight(corpus_priors.get(w, 0.0), floor=floor)

    # 10g. Auto-generate compact Simplified word aliases for OpenCC t2s collisions
    simp_aliases_added = 0
    simp_alias_collisions = 0
    try:
        import opencc  # type: ignore[import-not-found]
    except ImportError:
        opencc = None
    if opencc is not None:
        t2s = opencc.OpenCC("t2s")
        alias_cands: dict[str, list[tuple[int, str, list[str]]]] = defaultdict(list)
        for w, prons in runtime_words.items():
            sw = t2s.convert(w)
            if sw == w or sw in runtime_words:
                continue
            mapped = "".join(clean_simp_trad.get(c, c) for c in sw)
            if mapped in runtime_words:
                continue
            alias_cands[sw].append((word_weights[w], w, prons))
        for sw in sorted(alias_cands):
            cands = alias_cands[sw]
            if len(cands) > 1:
                simp_alias_collisions += 1
            cands.sort(key=lambda item: (-item[0], item[1]))
            best_wt, _best_w, best_prons = cands[0]
            runtime_words[sw] = list(best_prons)
            word_weights[sw] = best_wt
            simp_aliases_added += 1

    # 11. Serialize compact runtime tables
    data_dir = out_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    chars_tsv = data_dir / "huiyang_chars.tsv"
    with chars_tsv.open("w", encoding="utf-8", newline="\n") as f:
        for ch, prons in sorted(runtime_chars.items()):
            tag = ""
            if ch in variant_chars:
                tag = "\tv"
            elif ch in predicted_chars:
                tag = "\tp"
            f.write(f"{ch}\t{'|'.join(prons)}{tag}\n")

    words_tsv = data_dir / "huiyang_words.tsv"
    words_omitted_prons = 0
    js_words_compact: dict[str, int | str] = {}
    with words_tsv.open("w", encoding="utf-8", newline="\n") as f:
        for word, prons in sorted(runtime_words.items()):
            wt = word_weights[word]
            can_omit = False
            if len(prons) == 1:
                syls = prons[0].split()
                if len(syls) == len(word):
                    char_primaries = []
                    all_ok = True
                    for ch in word:
                        cp = lookup_runtime_char(ch)
                        if not cp:
                            all_ok = False
                            break
                        char_primaries.append(cp[0])
                    if all_ok and char_primaries == syls:
                        can_omit = True
            if can_omit:
                f.write(f"{word}\t\t{wt}\n")
                js_words_compact[word] = wt
                words_omitted_prons += 1
            else:
                joined = "|".join(prons)
                f.write(f"{word}\t{joined}\t{wt}\n")
                js_words_compact[word] = f"{wt}|{joined}"

    simp_tsv = data_dir / "simp_trad.tsv"
    with simp_tsv.open("w", encoding="utf-8", newline="\n") as f:
        for s, t in sorted(clean_simp_trad.items()):
            f.write(f"{s}\t{t}\n")

    # 12. Sync compact TSVs to python/ and rust/ ONLY; clean redundant TSVs from js/data/
    py_data = out_dir / "python/src/to_hakka/data"
    rs_data = out_dir / "rust/data"
    for d in (py_data, rs_data):
        d.mkdir(parents=True, exist_ok=True)
        shutil.copy2(chars_tsv, d / "huiyang_chars.tsv")
        shutil.copy2(words_tsv, d / "huiyang_words.tsv")
        shutil.copy2(simp_tsv, d / "simp_trad.tsv")

    js_data = out_dir / "js/data"
    js_data.mkdir(parents=True, exist_ok=True)
    for stale in ("huiyang_chars.tsv", "huiyang_words.tsv", "simp_trad.tsv"):
        stale_path = js_data / stale
        if stale_path.exists():
            stale_path.unlink()

    js_bundle = {
        "version": 2,
        "dialect": "huiyang",
        "scheme": "hpp",
        "tones": {
            "1": "44",
            "2": "11",
            "3": "31",
            "5": "53",
            "7": "1",
            "8": "5",
        },
        "chars": {ch: "|".join(ps) for ch, ps in sorted(runtime_chars.items())},
        "variantChars": "".join(sorted(variant_chars)),
        "predictedChars": "".join(sorted(predicted_chars)),
        "words": js_words_compact,
        "simpTrad": dict(sorted(clean_simp_trad.items())),
    }
    (js_data / "huiyang.json").write_text(
        json.dumps(js_bundle, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    n_chars_in_lex = sum(
        1
        for ps in runtime_chars.values()
        if any(p.startswith("n") and not p.startswith("ng") and p[:-1] != "n" for p in ps)
    )

    return {
        "unique_chars": len(runtime_chars),
        "n_onset_chars": n_chars_in_lex,
        "nl_source": nl_source,
        "n_onset_cache_size": len(n_onset_chars),
        "word_n_tokens_restored": word_n_tokens_restored,
        "supplemented_huiyang_chars": supplemented,
        "char_supplement_added": char_supp_added,
        "variant_borrow_added": variant_added,
        "variant_chars_tagged": len(variant_chars),
        "predicted_chars_tagged": len(predicted_chars),
        "simp_trad_source": st_source,
        "simp_trad_pairs": len(clean_simp_trad),
        "simp_chars_pruned": simp_chars_pruned,
        "simp_chars_reordered": simp_chars_reordered,
        "runtime_word_fixes": runtime_fixes_applied,
        "modern_delta_added": len(modern_delta_words),
        "simp_aliases_added": simp_aliases_added,
        "simp_alias_collisions": simp_alias_collisions,
        "unique_words": len(runtime_words),
        "total_word_entries": sum(len(v) for v in runtime_words.values()),
        "words_omitted_prons": words_omitted_prons,
        "chars_tsv_kb": round(chars_tsv.stat().st_size / 1024, 1),
        "words_tsv_kb": round(words_tsv.stat().st_size / 1024, 1),
        "simp_trad_tsv_kb": round(simp_tsv.stat().st_size / 1024, 1),
        "js_json_kb": round((js_data / "huiyang.json").stat().st_size / 1024, 1),
        **std_stats,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Standard Huiyang lexicon.")
    root = Path(__file__).resolve().parents[1]
    parser.add_argument("--char-tables", type=Path, default=root.parent / "Hakka-Char-Tables")
    parser.add_argument("--word-tables", type=Path, default=root.parent / "Hakka-Word-Tables")
    parser.add_argument("--mcpdict", type=Path, default=root.parent / "Hagngi-Data/web/mcpdict")
    parser.add_argument(
        "--guangyun",
        type=Path,
        default=root.parent / "Hakka-Char-Tables-Work/external/nk2028/廣韻.csv",
    )
    parser.add_argument(
        "--corpus-priors",
        type=Path,
        default=root.parent / "rime-hakka/data/corpus_priors.tsv",
    )
    parser.add_argument("--upstream-dir", type=Path, default=root / "upstream")
    parser.add_argument("--out-dir", type=Path, default=root)
    parser.add_argument(
        "--refresh-nl-cache",
        action="store_true",
        help="Recompute upstream/nl_n_onset_chars.txt from Hakka-Char-Tables + MCPDict + Guangyun.",
    )
    parser.add_argument(
        "--standard-only",
        action="store_true",
        help="Regenerate only data/standard/ 10-col/7-col TSVs directly from Layer-1 tables.",
    )
    args = parser.parse_args()

    stats = build_lexicon(
        args.char_tables,
        args.word_tables,
        args.mcpdict,
        args.guangyun,
        args.out_dir,
        corpus_priors_path=args.corpus_priors,
        upstream_dir=args.upstream_dir,
        refresh_nl_cache=args.refresh_nl_cache,
        standard_only=args.standard_only,
    )
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
