#!/usr/bin/env python3
"""Evaluate `to-hakka` on the frozen 60-sentence G2P benchmark and real corpora."""

from __future__ import annotations

import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _is_han(ch: str) -> bool:
    return (
        "\u3400" <= ch <= "\u4dbf"
        or "\u4e00" <= ch <= "\u9fff"
        or "\uf900" <= ch <= "\ufaff"
        or "\U00020000" <= ch <= "\U000323af"
    )


def _load_benchmark(path: Path) -> list[tuple[str, str, str, str]]:
    rows: list[tuple[str, str, str, str]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        rows.append((parts[0], parts[1], parts[2], parts[3]))
    return rows


def _eval_corpus_coverage(to_hakka_mod: object, name: str, texts: list[str]) -> None:
    han_total = 0
    han_cov = 0
    src_counts: Counter[str] = Counter()
    for text in texts:
        for ch, pr in to_hakka_mod.get_hakka_list(text):  # type: ignore[attr-defined]
            if _is_han(ch):
                han_total += 1
                if pr is not None:
                    han_cov += 1
        for tok in to_hakka_mod.get_hakka_tokens(text):  # type: ignore[attr-defined]
            src_counts[tok.source] += 1
    pct = han_cov / max(1, han_total) * 100
    print(f"[{name}] Han coverage: {han_cov}/{han_total} ({pct:.2f}%) | tokens={dict(sorted(src_counts.items()))}")


def main() -> int:
    sys.path.insert(0, str(ROOT / "python/src"))
    import to_hakka

    bench = _load_benchmark(ROOT / "spec/g2p_benchmark.tsv")
    texts = [row[2] for row in bench]

    js_script = (
        "import fs from 'node:fs';"
        "import { getHakka } from './src/index.js';"
        "const inputs = JSON.parse(fs.readFileSync(0, 'utf8'));"
        "process.stdout.write(JSON.stringify(inputs.map(t => getHakka(t))));"
    )
    proc = subprocess.run(
        ["node", "--input-type=module", "-e", js_script],
        cwd=ROOT / "js",
        input=json.dumps(texts, ensure_ascii=False),
        text=True,
        capture_output=True,
        check=True,
    )
    js_outputs: list[str] = json.loads(proc.stdout)

    total_han = 0
    covered_han = 0
    total_syls = 0
    correct_syls = 0
    sent_exact = 0
    py_js_mismatches = 0
    by_cat: dict[str, list[int]] = defaultdict(lambda: [0, 0])  # [exact, total]

    for (cid, cat, text, expected), js_out in zip(bench, js_outputs, strict=True):
        pairs = to_hakka.get_hakka_list(text)
        for ch, pr in pairs:
            if _is_han(ch):
                total_han += 1
                if pr is not None:
                    covered_han += 1
        py_out = to_hakka.get_hakka(text)
        if py_out != js_out:
            py_js_mismatches += 1
            print(f"PARITY MISMATCH {cid}: py={py_out!r} vs js={js_out!r}")

        exp_syls = expected.split()
        got_syls = py_out.split()
        total_syls += len(exp_syls)
        for i, es in enumerate(exp_syls):
            if i < len(got_syls) and got_syls[i] == es:
                correct_syls += 1

        by_cat[cat][1] += 1
        if py_out == expected:
            sent_exact += 1
            by_cat[cat][0] += 1
        else:
            print(f"FAIL {cid} [{cat}] {text}\n  expected: {expected}\n  got:      {py_out}")

    cov_pct = covered_han / max(1, total_han) * 100
    syl_pct = correct_syls / max(1, total_syls) * 100
    sent_pct = sent_exact / max(1, len(bench)) * 100

    print(
        f"[benchmark] sentences={sent_exact}/{len(bench)} ({sent_pct:.2f}%) | "
        f"syllables={correct_syls}/{total_syls} ({syl_pct:.2f}%) | "
        f"Han cov={covered_han}/{total_han} ({cov_pct:.2f}%) | "
        f"py<->js mismatches={py_js_mismatches}"
    )
    for cat in sorted(by_cat):
        ok, tot = by_cat[cat]
        print(f"  - {cat:18s}: {ok}/{tot} ({ok/max(1,tot)*100:.1f}%)")

    # Optional real continuous corpora diagnostics
    hw_path = ROOT.parent / "hakka-ime-bench/data/hakkawiki24.tsv"
    if hw_path.exists():
        hw_texts = []
        for ln in hw_path.read_text(encoding="utf-8").splitlines():
            if ln.startswith("#"):
                continue
            cols = ln.split("\t")
            hw_texts.append(max(cols, key=lambda c: sum(1 for ch in c if "\u4e00" <= ch <= "\u9fff")))
        _eval_corpus_coverage(to_hakka, "hakkawiki24", hw_texts)

    ep_path = ROOT.parent / "Hakka-Speech/probes/ep001-transcript/ep001.hak.jsonl"
    if ep_path.exists():
        ep_texts = [json.loads(ln)["text"] for ln in ep_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        _eval_corpus_coverage(to_hakka, "ep001", ep_texts)

    if cov_pct < 99.5 or syl_pct < 98.0 or sent_pct < 95.0 or py_js_mismatches > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
