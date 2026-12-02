#!/usr/bin/env python3
"""Export cross-language conformance test vectors for `to-hakka` (Python/JS/Rust)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python/src"))

import to_hakka  # noqa: E402


def main() -> None:
    texts = [
        "𠊎係客家人",
        "日頭月光",
        "日头月光",
        "日頭，食飯！",
        "發夢",
        "發燒",
        "發",
        "分數",
        "分辨",
        "分",
        "歐洲",
        "欧洲",
        "唔好食",
        "你聽我講",
        "腦袋老人藍天南面",
        "豬書頭狗病",
        "Hello 客家話 123！",
    ]
    cases = []
    for text in texts:
        cases.append(
            {
                "input": text,
                "hakka": to_hakka.get_hakka(text),
                "hakka_text": to_hakka.get_hakka_text(text),
                "hakka_list": [[c, p] for c, p in to_hakka.get_hakka_list(text)],
                "ipa_class": to_hakka.get_ipa(text, tone_style="class"),
                "ipa_value": to_hakka.get_ipa(text, tone_style="value"),
                "ipa_chao": to_hakka.get_ipa(text, tone_style="chao"),
            }
        )

    custom = to_hakka.customize({"唔": "m2", "客家話": "hag7 ga1 fa5"})
    custom_cases = [
        {
            "overrides": {"唔": "m2", "客家話": "hag7 ga1 fa5"},
            "input": "唔係客家話",
            "hakka": custom.get_hakka("唔係客家話"),
        }
    ]

    (ROOT / "spec/g2p_vectors.json").write_text(
        json.dumps({"cases": cases, "custom_cases": custom_cases}, ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )
    print(f"Exported {len(cases)} G2P + {len(custom_cases)} custom vectors.")


if __name__ == "__main__":
    main()
