"""Tests for `to-hakka` Standard Huiyang G2P library and CLI."""

from __future__ import annotations

import json

import pytest
import to_hakka
from to_hakka.cli import main


def test_basic_huiyang_conversion() -> None:
    assert to_hakka.get_hakka("𠊎係客家人") == "ngai2 he5 hag7 ga1 ngin2"
    assert to_hakka.get_hakka("日頭月光") == "ngid7 teu2 ngied8 gong1"
    assert to_hakka.get_hakka("食飯") == "sid8 fan5"
    assert to_hakka.get_hakka("歐洲") == "eu1 ziu1"
    assert to_hakka.get_hakka("天") == "tien1"
    assert to_hakka.get_hakka("腦袋老人藍天南面") == "nau3 toi5 lau3 ngin2 lam2 tien1 nam2 mien5"
    assert to_hakka.get_hakka("你聽我講") == "ni3 tang5 ngo1 gong3"
    assert to_hakka.get_hakka("豬書頭狗病") == "zu1 su1 teu2 geu3 piang5"


def test_simplified_traditional_parity() -> None:
    assert to_hakka.get_hakka("日头月光") == to_hakka.get_hakka("日頭月光")
    assert to_hakka.get_hakka("吃饭") == to_hakka.get_hakka("吃飯")
    assert to_hakka.get_hakka("欧洲") == to_hakka.get_hakka("歐洲")
    assert to_hakka.get_hakka("知识") == to_hakka.get_hakka("知識")


def test_word_level_polyphone_disambiguation() -> None:
    # 發夢 -> bod7 mung5 (colloquial word), whereas standalone 發 -> fad7
    assert to_hakka.get_hakka("發夢") == "bod7 mung5"
    assert to_hakka.get_hakka("發燒") == "fad7 sau1"
    assert to_hakka.get_hakka("發") == "fad7"

    # 分數 -> fun5 su5 (word), 分辨 -> fun1 pien5 (word), standalone 分 -> fun1
    assert to_hakka.get_hakka("分數") == "fun5 su5"
    assert to_hakka.get_hakka("分辨") == "fun1 pien5"
    assert to_hakka.get_hakka("分") == "fun1"


def test_list_text_and_candidates_api() -> None:
    pairs = to_hakka.get_hakka_list("日頭，食飯！")
    assert pairs == [
        ("日", "ngid7"),
        ("頭", "teu2"),
        ("，", None),
        ("食", "sid8"),
        ("飯", "fan5"),
        ("！", None),
    ]
    assert to_hakka.get_hakka_text("日頭，食飯！") == "日(ngid7)頭(teu2)，食(sid8)飯(fan5)！"

    cands = to_hakka.get_hakka_candidates("食")
    assert cands[0][0] == "食"
    assert cands[0][1][0] == "sid8"
    assert "ci5" in cands[0][1]


def test_ipa_styles() -> None:
    assert to_hakka.get_ipa("天人", tone_style="class") == "tʰien1 ŋin2"
    assert to_hakka.get_ipa("天人", tone_style="value") == "tʰien⁴⁴ ŋin¹¹"
    assert to_hakka.get_ipa("天人", tone_style="chao") == "tʰien˦˦ ŋin˩˩"
    assert to_hakka.get_ipa_text("天人", tone_style="value") == "天[tʰien⁴⁴]人[ŋin¹¹]"
    assert to_hakka.hpp_to_ipa("m1", tone_style="value") == "m̩⁴⁴"
    assert to_hakka.hpp_to_ipa("ng2", tone_style="chao") == "ŋ̍˩˩"
    assert to_hakka.hps_to_ipa("ng2", tone_style="chao") == "ŋ̍˩˩"

    with pytest.raises(ValueError, match="Unsupported tone_style"):
        to_hakka.hpp_to_ipa("tien1", tone_style="invalid")


def test_customize_overrides() -> None:
    custom = to_hakka.customize({"唔": "m2", "客家話": "hag7 ga1 fa5"})
    assert custom.get_hakka("唔") == "m2"
    assert custom.get_hakka("客家話") == "hag7 ga1 fa5"
    # Default singleton remains untouched
    assert to_hakka.get_hakka("唔") == "m1"

    removed = custom.customize({"唔": None})
    assert removed.get_hakka_list("唔") == [("唔", None)]


def test_cli(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["日頭月光"]) == 0
    assert capsys.readouterr().out.strip() == "ngid7 teu2 ngied8 gong1"

    assert main(["日頭", "--inline"]) == 0
    assert capsys.readouterr().out.strip() == "日(ngid7)頭(teu2)"

    assert main(["天人", "--format", "ipa-value"]) == 0
    assert capsys.readouterr().out.strip() == "tʰien⁴⁴ ŋin¹¹"

    assert main(["食飯", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert rows == [{"char": "食", "pron": "sid8"}, {"char": "飯", "pron": "fan5"}]
