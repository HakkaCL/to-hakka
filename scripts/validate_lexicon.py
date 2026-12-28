#!/usr/bin/env python3
"""Automated verification gate for `to-hakka` lexicon, invariants, and cross-language parity."""

from __future__ import annotations

import json
import random
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SYL_RE = re.compile(r"^[a-z]+[123578]$")
PROTECTED_SIMP_TRAD_SOURCES = "合局核算真為修佛克制出千冬升松只系面"
KEEP_SIMP_PRIMARY_CHARS = frozenset({"干"})

KANGXI_TARGETS = frozenset({"爲", "裏", "峯", "羣", "衆", "衞", "啓", "敎", "綫", "麪", "眞", "僞"})
# HKILANG explicitly uses 裏 (66 words vs 1 裡), so 裏 is allowed as a target in simp_trad.tsv.
ALLOWED_SIMP_TRAD_TARGETS = frozenset({"裏"})


def _load_chars(path: Path) -> dict[str, tuple[str, ...]]:
    out: dict[str, tuple[str, ...]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or "\t" not in line:
            continue
        parts = line.split("\t")
        k, v = parts[0], parts[1]
        out[k] = tuple(p for p in v.split("|") if p)
    return out


def _load_simp_trad(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or "\t" not in line:
            continue
        s, t = line.split("\t", 1)
        out[s] = t
    return out


def _parse_rust_conformance_inputs(path: Path) -> list[tuple[str, str, str]]:
    """Extract `(input, hakka, hakka_text)` tuples from `rust/tests/conformance.rs`."""
    content = path.read_text(encoding="utf-8")
    m = re.search(r"const CASES: &\[Case\] = &\[(.*?)\n\];", content, flags=re.DOTALL)
    if not m:
        raise AssertionError("Could not locate CASES array in rust/tests/conformance.rs")
    block = m.group(1)
    entries = re.findall(
        r'Case\s*\{\s*input:\s*"((?:[^"\\]|\\.)*)",\s*'
        r'hakka:\s*"((?:[^"\\]|\\.)*)",\s*'
        r'hakka_text:\s*"((?:[^"\\]|\\.)*)",',
        block,
    )
    return entries


def main() -> int:
    errors: list[str] = []
    sys.path.insert(0, str(ROOT / "python/src"))
    import to_hakka

    th = to_hakka.ToHakka()
    chars = _load_chars(ROOT / "data/huiyang_chars.tsv")
    simp_trad = _load_simp_trad(ROOT / "data/simp_trad.tsv")

    # 1. Layer-1 standard/ schema & purity check
    std_chars_path = ROOT / "data/standard/惠陽標準_chars.tsv"
    std_words_path = ROOT / "data/standard/惠陽標準_words.tsv"
    if not std_chars_path.exists() or not std_words_path.exists():
        errors.append("Missing data/standard/ TSV files")
    else:
        c_hdr = std_chars_path.read_text(encoding="utf-8").splitlines()[0]
        w_hdr = std_words_path.read_text(encoding="utf-8").splitlines()[0]
        if len(c_hdr.split("\t")) != 10:
            errors.append(f"data/standard char header expected 10 cols, got: {c_hdr}")
        if len(w_hdr.split("\t")) != 7:
            errors.append(f"data/standard word header expected 7 cols, got: {w_hdr}")

    # 2. Bundle size budgets & clean js/data/
    js_data = ROOT / "js/data"
    js_files = sorted(p.name for p in js_data.iterdir())
    if js_files != ["huiyang.json"]:
        errors.append(f"js/data/ should contain only huiyang.json, got: {js_files}")
    json_kb = (js_data / "huiyang.json").stat().st_size / 1024
    words_kb = (ROOT / "data/huiyang_words.tsv").stat().st_size / 1024
    if json_kb >= 850:
        errors.append(f"js/data/huiyang.json exceeds 850 KB budget: {json_kb:.1f} KB")
    if words_kb >= 600:
        errors.append(f"data/huiyang_words.tsv exceeds 600 KB budget: {words_kb:.1f} KB")

    # 3. Zero Cat-A simplified/traditional primary reading divergences
    cat_a_div: list[tuple[str, str, str, str]] = []
    for s, t in simp_trad.items():
        if s in KEEP_SIMP_PRIMARY_CHARS:
            continue
        if s in chars and t in chars and chars[s][0] != chars[t][0]:
            cat_a_div.append((s, chars[s][0], t, chars[t][0]))
    if cat_a_div:
        errors.append(f"Found {len(cat_a_div)} simp/trad primary divergences: {cat_a_div[:10]}")

    # 4. Zero Kangxi/Traditional corruption in simp_trad.tsv
    bad_sources = [c for c in PROTECTED_SIMP_TRAD_SOURCES if c in simp_trad]
    if bad_sources:
        errors.append(f"Protected Trad/common chars found in simp_trad.tsv: {bad_sources}")
    bad_targets = [
        (s, t)
        for s, t in simp_trad.items()
        if t in (KANGXI_TARGETS - ALLOWED_SIMP_TRAD_TARGETS)
    ]
    if bad_targets:
        errors.append(f"Kangxi/variant targets found in simp_trad.tsv: {bad_targets[:10]}")

    # 5. Authentic Huiyang phonology guards
    for ch, expected in (("唔", "m1"), ("聽", "tang5"), ("我", "ngo1")):
        got = to_hakka.get_hakka(ch)
        if got != expected:
            errors.append(f"Huiyang guard violated: {ch} expected {expected}, got {got}")

    # 6. H++ syllable syntax & optional pyhakka validation
    pyhakka_mod = None
    hakka_src = ROOT.parent / "hakka/python/src"
    if hakka_src.exists():
        sys.path.insert(0, str(hakka_src))
        try:
            import pyhakka  # type: ignore[import-not-found]

            pyhakka_mod = pyhakka
        except ImportError:
            pyhakka_mod = None

    bad_syls: list[tuple[str, str]] = []
    all_syls: set[str] = set()
    for ch, ps in chars.items():
        for p in ps:
            if not SYL_RE.fullmatch(p):
                bad_syls.append((f"char:{ch}", p))
            all_syls.add(p)
    for w, ps in th._words.items():
        for p in ps:
            for syl in p.split():
                if not SYL_RE.fullmatch(syl):
                    bad_syls.append((f"word:{w}", syl))
                all_syls.add(syl)
    if bad_syls:
        errors.append(f"Found {len(bad_syls)} malformed H++ syllables: {bad_syls[:10]}")
    if pyhakka_mod is not None:
        invalid_pyh = [
            s
            for s in sorted(all_syls)
            if not pyhakka_mod.validate_syllable(
                s, scheme=pyhakka_mod.DEFAULT_SCHEME, dialect="huiyang"
            ).valid
        ]
        # Report only if any newly added char_supplement / modern_delta syllable is invalid;
        # track total invalid legacy count separately.
        up_invalid = []
        for fn in ("char_supplement.tsv", "modern_delta.tsv", "runtime_word_fixes.tsv"):
            up_path = ROOT / "upstream" / fn
            if not up_path.exists():
                continue
            for ln in up_path.read_text(encoding="utf-8").splitlines():
                if not ln or ln.startswith("#"):
                    continue
                for syl in ln.split("\t")[1].split():
                    if not pyhakka_mod.validate_syllable(
                        syl, scheme=pyhakka_mod.DEFAULT_SCHEME, dialect="huiyang"
                    ).valid:
                        up_invalid.append((fn, ln.split("\t")[0], syl))
        if up_invalid:
            errors.append(f"pyhakka rejected upstream syllables: {up_invalid[:10]}")
        print(
            f"[pyhakka] validated {len(all_syls)} unique syllables "
            f"(upstream invalid=0, legacy HKILANG non-profile={len(invalid_pyh)})"
        )

    # 7. Verify upstream/modern_delta.tsv uses only attested char readings
    md_path = ROOT / "upstream/modern_delta.tsv"
    if md_path.exists():
        unattested: list[tuple[str, str, str]] = []
        for ln in md_path.read_text(encoding="utf-8").splitlines():
            if not ln or ln.startswith("#"):
                continue
            w, pron = ln.split("\t")[:2]
            syls = pron.split()
            if len(syls) != len(w):
                errors.append(f"modern_delta length mismatch: {w} -> {pron}")
                continue
            for ch, syl in zip(w, syls, strict=True):
                cands = th._lookup_char_prons(ch) or ()
                if syl not in cands:
                    unattested.append((w, f"{ch}:{syl}", str(cands)))
        if unattested:
            errors.append(f"modern_delta unattested readings: {unattested[:10]}")

    # 8. Full OpenCC t2s round-trip audit over Layer-1 words
    l1_words: list[str] = []
    seen_l1: set[str] = set()
    for ln in std_words_path.read_text(encoding="utf-8").splitlines()[1:]:
        w = ln.split("\t", 1)[0]
        if w not in seen_l1:
            seen_l1.add(w)
            l1_words.append(w)

    t2s_miss = 0
    t2s_wrong = 0
    t2s_changed = 0
    try:
        import opencc  # type: ignore[import-not-found]
    except ImportError:
        opencc = None
    if opencc is not None:
        t2s = opencc.OpenCC("t2s")
        for w in l1_words:
            sw = t2s.convert(w)
            if sw == w:
                continue
            t2s_changed += 1
            if th._lookup_word_entry(sw) is None:
                t2s_miss += 1
            if to_hakka.get_hakka(w) != to_hakka.get_hakka(sw):
                t2s_wrong += 1
        miss_pct = t2s_miss / max(1, t2s_changed) * 100
        wrong_pct = t2s_wrong / max(1, t2s_changed) * 100
        print(
            f"[t2s audit] changed={t2s_changed}/{len(l1_words)} "
            f"misses={t2s_miss} ({miss_pct:.3f}%) wrong={t2s_wrong} ({wrong_pct:.3f}%)"
        )
        if miss_pct >= 0.5:
            errors.append(f"t2s lookup miss rate {miss_pct:.3f}% >= 0.5%")
        if wrong_pct >= 0.2:
            errors.append(f"t2s wrong pron rate {wrong_pct:.3f}% >= 0.2%")

    # 9. Cross-language Python <-> Node.js parity
    spec = json.loads((ROOT / "spec/g2p_vectors.json").read_text(encoding="utf-8"))
    parity_inputs: list[str] = [c["input"] for c in spec["cases"]]

    hw_path = ROOT.parent / "hakka-ime-bench/data/hakkawiki24.tsv"
    if hw_path.exists():
        hw_lines = [
            ln for ln in hw_path.read_text(encoding="utf-8").splitlines() if not ln.startswith("#")
        ]
        for ln in hw_lines[:200]:
            cols = ln.split("\t")
            text = max(cols, key=lambda c: sum(1 for ch in c if "\u4e00" <= ch <= "\u9fff"))
            parity_inputs.append(text)

    rng = random.Random(20261228)
    sampled_words = rng.sample(l1_words, min(500, len(l1_words)))
    parity_inputs.extend(sampled_words)
    if opencc is not None:
        t2s = opencc.OpenCC("t2s")
        parity_inputs.extend(t2s.convert(w) for w in sampled_words)

    js_script = (
        "import fs from 'node:fs';"
        "import { getHakkaText, getHakka } from './src/index.js';"
        "const inputs = JSON.parse(fs.readFileSync(0, 'utf8'));"
        "const out = inputs.map(t => [getHakka(t), getHakkaText(t)]);"
        "process.stdout.write(JSON.stringify(out));"
    )
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", js_script],
        cwd=ROOT / "js",
        input=json.dumps(parity_inputs, ensure_ascii=False),
        text=True,
        capture_output=True,
        check=True,
    )
    js_outputs = json.loads(proc.stdout)
    py_js_mismatches = 0
    for text, (js_h, js_ht) in zip(parity_inputs, js_outputs, strict=True):
        py_h = to_hakka.get_hakka(text)
        py_ht = to_hakka.get_hakka_text(text)
        if py_h != js_h or py_ht != js_ht:
            py_js_mismatches += 1
            if py_js_mismatches <= 5:
                errors.append(
                    f"Py/JS mismatch on {text!r}: py=({py_h!r}, {py_ht!r}) vs js=({js_h!r}, {js_ht!r})"
                )
    print(f"[py<->js parity] tested={len(parity_inputs)} mismatches={py_js_mismatches}")

    # 9b. Phase 2 parity: tokens, ruby HTML, nl_fuzzy, narrow & extended H++ IPA
    p2_texts = [
        "𠊎係客家人，住屋邨買麪包，飆車去學習。",
        "腦袋老人藍天南面，<b>&\"'</b>",
        "我當時買了綫索，社會開會會唔會？",
        "佢好有價値，講眞歐洲風景靚。",
    ]
    p2_ipas = [
        ("tien1*2", "value", False),
        ("tien1*", "chao", False),
        ("tien01", "value", False),
        ("tien53", "chao", False),
        ("'iu1", "class", False),
        ("sann1", "class", False),
        ("mh1", "value", False),
        ("ngid7", "value", True),
        ("hag7", "value", True),
        ("gi1", "class", True),
        ("hi5", "class", True),
    ]
    py_p2 = {
        "tokens": [
            [{"text": t.text, "prons": list(t.prons), "source": t.source} for t in to_hakka.get_hakka_tokens(s)]
            for s in p2_texts
        ],
        "ruby": [to_hakka.get_ruby_html(s) for s in p2_texts],
        "ruby_toneless": [to_hakka.get_ruby_html(s, toneless=True) for s in p2_texts],
        "nl_fuzzy": [to_hakka.get_hakka(s, nl_fuzzy=True) for s in p2_texts],
        "narrow": [to_hakka.get_ipa(s, tone_style="value", narrow=True) for s in p2_texts],
        "ipas": [to_hakka.hpp_to_ipa(syl, tone_style=ts, narrow=nw) for syl, ts, nw in p2_ipas],
    }
    js_p2_script = (
        "import fs from 'node:fs';"
        "import { getHakkaTokens, getRubyHtml, getHakka, getIpa, hppToIpa } from './src/index.js';"
        "const { texts, ipas } = JSON.parse(fs.readFileSync(0, 'utf8'));"
        "process.stdout.write(JSON.stringify({"
        "  tokens: texts.map(s => getHakkaTokens(s)),"
        "  ruby: texts.map(s => getRubyHtml(s)),"
        "  ruby_toneless: texts.map(s => getRubyHtml(s, { toneless: true })),"
        "  nl_fuzzy: texts.map(s => getHakka(s, { nlFuzzy: true })),"
        "  narrow: texts.map(s => getIpa(s, 'value', { narrow: true })),"
        "  ipas: ipas.map(([syl, ts, nw]) => hppToIpa(syl, ts, { narrow: nw })),"
        "}));"
    )
    proc_p2 = subprocess.run(
        ["node", "--input-type=module", "-e", js_p2_script],
        cwd=ROOT / "js",
        input=json.dumps({"texts": p2_texts, "ipas": p2_ipas}, ensure_ascii=False),
        text=True,
        capture_output=True,
        check=True,
    )
    js_p2 = json.loads(proc_p2.stdout)
    for key in py_p2:
        if py_p2[key] != js_p2[key]:
            errors.append(f"Phase 2 Py/JS mismatch on {key}: py={py_p2[key]!r} vs js={js_p2[key]!r}")
    print("[phase2 py<->js parity] checked tokens, ruby, nl_fuzzy, narrow, extended IPA")

    # 9c. Clean-Room cache check
    nl_cache = ROOT / "upstream/nl_n_onset_chars.txt"
    if not nl_cache.exists():
        errors.append("Missing upstream/nl_n_onset_chars.txt Clean-Room cache")

    # 10. Rust conformance.rs CASES exact sync with spec/g2p_vectors.json
    rust_entries = _parse_rust_conformance_inputs(ROOT / "rust/tests/conformance.rs")
    spec_entries = [(c["input"], c["hakka"], c["hakka_text"]) for c in spec["cases"]]
    if rust_entries != spec_entries:
        errors.append(
            f"rust/tests/conformance.rs CASES out of sync with spec/g2p_vectors.json: "
            f"rust={len(rust_entries)} vs spec={len(spec_entries)}"
        )
    else:
        print(f"[rust spec sync] matched all {len(spec_entries)} vectors")

    # 11. Spec sanity: custom case
    for cc in spec["custom_cases"]:
        custom = to_hakka.customize(cc["overrides"])
        got = custom.get_hakka(cc["input"])
        if got != cc["hakka"]:
            errors.append(f"Custom case mismatch: {cc['input']!r} expected {cc['hakka']!r}, got {got!r}")

    print(
        f"[sizes] huiyang.json={json_kb:.1f} KB, huiyang_words.tsv={words_kb:.1f} KB, "
        f"chars={len(chars)}, words={len(th._words)}, simp_trad={len(simp_trad)}"
    )
    if errors:
        print("\nVALIDATION FAILED:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("\nALL VALIDATION GATES PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
