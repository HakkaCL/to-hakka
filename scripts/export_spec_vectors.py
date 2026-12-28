#!/usr/bin/env python3
"""Export cross-language conformance test vectors for `to-hakka` (Python/JS/Rust)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    sys.path.insert(0, str(ROOT / "python/src"))
    import to_hakka
    texts = [
        # Original 17 conformance vectors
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
        # Simplified/Traditional parity & Cat-A primary reading fixes
        "頭髮",
        "头发",
        "發展",
        "发展",
        "發現",
        "发现",
        "神聖",
        "神圣",
        "婦女",
        "妇女",
        "寧靜",
        "宁静",
        "價格",
        "价格",
        "兒童",
        "儿童",
        "什麼",
        "什么",
        "怎麼",
        "怎么",
        "歷史",
        "历史",
        "壓力",
        "压力",
        # Modern 會 wenbai split (nominal fui5 vs modal voi5)
        "社會",
        "開會",
        "委員會",
        "會員",
        "會唔會",
        "会唔会",
        "會不會",
        "我會去",
        # 1-to-many Simplified disambiguation
        "幹活",
        "干活",
        "乾淨",
        "干净",
        "隻雞",
        "只鸡",
        "松樹",
        "松树",
        "輕鬆",
        "轻松",
        "關係",
        "关系",
        "我系客家人",
        "系統",
        "系统",
        "恢復",
        "恢复",
        "重複",
        "重复",
        # Variant borrow & Pan-Hakka core
        "屋邨",
        "綫索",
        "麪包",
        "好尞",
        "做麼个",
        # Viterbi DP segmentation & runtime HKILANG fixes
        "我當時",
        "一時間",
        "大學生",
        "中學生",
        "小學生",
        "一定唔會",
        "總會痛",
        "間中都會",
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
