"""Tests for `to-hakka` Standard Huiyang G2P library and CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import to_hakka
from to_hakka.cli import main

_SPEC_PATH = Path(__file__).resolve().parents[2] / "spec" / "g2p_vectors.json"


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


def test_spec_g2p_vectors() -> None:
    spec = json.loads(_SPEC_PATH.read_text(encoding="utf-8"))
    assert len(spec["cases"]) == 81
    for case in spec["cases"]:
        text = case["input"]
        assert to_hakka.get_hakka(text) == case["hakka"], f"hakka mismatch for {text!r}"
        assert to_hakka.get_hakka_text(text) == case["hakka_text"]
        assert [[c, p] for c, p in to_hakka.get_hakka_list(text)] == case["hakka_list"]
        assert to_hakka.get_ipa(text, tone_style="class") == case["ipa_class"]
        assert to_hakka.get_ipa(text, tone_style="value") == case["ipa_value"]
        assert to_hakka.get_ipa(text, tone_style="chao") == case["ipa_chao"]

    for custom_case in spec["custom_cases"]:
        custom = to_hakka.customize(custom_case["overrides"])
        assert custom.get_hakka(custom_case["input"]) == custom_case["hakka"]


def test_viterbi_and_simplified_parity() -> None:
    assert to_hakka.get_hakka("我當時") == "ngo1 dong1 si2"
    assert to_hakka.get_hakka("一時間") == "id7 si2 gan1"
    assert to_hakka.get_hakka("大學生") == "tai5 hog8 sang1"
    assert to_hakka.get_hakka("中學生") == "zung1 hog8 sang1"
    assert to_hakka.get_hakka("小學生") == "siau3 hog8 sang1"

    assert to_hakka.get_hakka("头发") == to_hakka.get_hakka("頭髮") == "teu2 fad7"
    assert to_hakka.get_hakka("发展") == to_hakka.get_hakka("發展") == "fad7 zien3"
    assert to_hakka.get_hakka("发现") == to_hakka.get_hakka("發現") == "fad7 hien5"
    assert to_hakka.get_hakka("干活") == to_hakka.get_hakka("幹活") == "gon5 fad8"
    assert to_hakka.get_hakka("干净") == to_hakka.get_hakka("乾淨") == "gon1 ciang5"
    assert to_hakka.get_hakka("只鸡") == to_hakka.get_hakka("隻雞") == "zag7 gai1"
    assert to_hakka.get_hakka("松树") == to_hakka.get_hakka("松樹") == "cung2 su5"
    assert to_hakka.get_hakka("我系客家人") == "ngo1 he5 hag7 ga1 ngin2"

    assert to_hakka.get_hakka("社會") == "sa1 fui5"
    assert to_hakka.get_hakka("開會") == "hoi1 fui5"
    assert to_hakka.get_hakka("委員會") == "vui1 ien2 fui5"
    assert to_hakka.get_hakka("會唔會") == "voi5 m1 voi5"
    assert to_hakka.get_hakka("会唔会") == "voi5 m1 voi5"
    assert to_hakka.get_hakka("我會去") == "ngo1 voi5 hi5"

    assert to_hakka.get_hakka("屋邨") == "vug7 cun1"
    assert to_hakka.get_hakka("綫索") == "sien5 sog7"
    assert to_hakka.get_hakka("麪包") == "mien5 bau1"
    assert to_hakka.get_hakka("好尞") == "hau3 liau5"
    assert to_hakka.get_hakka("做麼个") == "zo5 mo1 ge5"


def test_customize_word_weight_and_deletion() -> None:
    custom = to_hakka.customize({"我當": "ngo1 dong5"})
    assert custom.get_hakka("我當時") == "ngo1 dong5 si2"
    removed = custom.customize({"我當": None})
    assert removed.get_hakka("我當時") == "ngo1 dong1 si2"

    no_dream = to_hakka.customize({"發夢": None})
    assert no_dream.get_hakka("發夢") == "fad7 mung5"


def test_extended_hpp_ipa_and_narrow() -> None:
    assert to_hakka.hpp_to_ipa("tien1*2", tone_style="value") == "tʰien¹¹"
    assert to_hakka.hpp_to_ipa("tien1*", tone_style="chao") == "tʰien˦˦"
    assert to_hakka.hpp_to_ipa("tien01", tone_style="value") == "tʰien01"
    assert to_hakka.hpp_to_ipa("tien53", tone_style="chao") == "tʰien˥˧"
    assert to_hakka.hpp_to_ipa("'iu1", tone_style="class") == "ʔiu1"
    assert to_hakka.hpp_to_ipa("sann1", tone_style="class") == "sa\u03031"
    assert to_hakka.hpp_to_ipa("mh1", tone_style="value") == "m̩ʔ⁴⁴"
    assert to_hakka.hpp_to_ipa("1", tone_style="class") == "1"

    assert to_hakka.hpp_to_ipa("ngid7", tone_style="value", narrow=True) == "ɲit̚¹"
    assert to_hakka.hpp_to_ipa("hag7", tone_style="value", narrow=True) == "hak̚¹"
    assert to_hakka.hpp_to_ipa("gi1", tone_style="class", narrow=True) == "ci1"
    assert to_hakka.hpp_to_ipa("hi5", tone_style="class", narrow=True) == "çi5"
    assert to_hakka.strip_tone("tien1*2") == "tien"
    assert to_hakka.strip_tone("ngid7") == "ngid"
    assert to_hakka.strip_tone("1") == "1"


def test_nl_fuzzy_tokens_and_ruby() -> None:
    assert to_hakka.apply_nl_fuzzy("nau3") == "lau3"
    assert to_hakka.apply_nl_fuzzy("nam2") == "lam2"
    assert to_hakka.apply_nl_fuzzy("ngin2") == "ngin2"
    assert to_hakka.apply_nl_fuzzy("n3") == "n3"
    assert (
        to_hakka.get_hakka("腦袋老人藍天南面", nl_fuzzy=True)
        == "lau3 toi5 lau3 ngin2 lam2 tien1 lam2 mien5"
    )
    # Preserves ngin2 and n3
    assert to_hakka.get_hakka("人", nl_fuzzy=True) == "ngin2"

    # All 6 TokenSource values: word, char, variant, predicted, custom, oov
    custom = to_hakka.customize({"測試詞": "ced7 ci5 cu2", "𠊎": "ngai2"})
    toks = custom.get_hakka_tokens("日頭食邨飆測試詞𠊎！")
    by_text = {t.text: t.source for t in toks}
    assert by_text["日頭"] == "word"
    assert by_text["食"] == "char"
    assert by_text["邨"] == "variant"
    assert by_text["飆"] == "predicted"
    assert by_text["測試詞"] == "custom"
    assert by_text["𠊎"] == "custom"
    assert by_text["！"] == "oov"

    assert (
        to_hakka.get_ruby_html("日頭<b>&\"'</b>")
        == "<ruby>日<rt>ngid7</rt></ruby><ruby>頭<rt>teu2</rt></ruby>"
        "&lt;b&gt;&amp;&quot;&#x27;&lt;/b&gt;"
    )
    assert (
        to_hakka.get_ruby_html("日頭", toneless=True)
        == "<ruby>日<rt>ngid</rt></ruby><ruby>頭<rt>teu</rt></ruby>"
    )


def test_cli_phase2(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    import io

    assert main(["日頭", "--format", "ruby"]) == 0
    assert (
        capsys.readouterr().out.strip()
        == "<ruby>日<rt>ngid7</rt></ruby><ruby>頭<rt>teu2</rt></ruby>"
    )

    assert main(["日頭月光", "--format", "toneless"]) == 0
    assert capsys.readouterr().out.strip() == "ngid teu ngied gong"

    assert main(["腦袋人", "--nl-fuzzy"]) == 0
    assert capsys.readouterr().out.strip() == "lau3 toi5 ngin2"

    assert main(["日", "--format", "ipa-value", "--narrow"]) == 0
    assert capsys.readouterr().out.strip() == "ɲit̚¹"

    assert main(["日頭！", "--json", "--tokens"]) == 0
    toks = json.loads(capsys.readouterr().out)
    assert [t["source"] for t in toks] == ["word", "oov"]

    monkeypatch.setattr("sys.stdin", io.StringIO("日頭\n食飯\n"))
    assert main(["--stdin", "--format", "toneless"]) == 0
    assert capsys.readouterr().out == "ngid teu\nsid fan\n"
