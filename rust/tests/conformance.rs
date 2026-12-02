//! Conformance tests for the 17 G2P vectors in `spec/g2p_vectors.json`,
//! plus custom overrides, candidate inspection, and tone-style checks.

use to_hakka::{
    customize, get_hakka, get_hakka_candidates, get_hakka_list, get_hakka_text, get_ipa,
    get_ipa_list, get_ipa_text, hpp_to_ipa, huiyang_tone_value, ToHakka, ToneStyle,
};

struct Case {
    input: &'static str,
    hakka: &'static str,
    hakka_text: &'static str,
    hakka_list: &'static [(&'static str, Option<&'static str>)],
    ipa_class: &'static str,
    ipa_value: &'static str,
    ipa_chao: &'static str,
}

struct CustomCase {
    overrides: &'static [(&'static str, Option<&'static str>)],
    input: &'static str,
    hakka: &'static str,
}

const CASES: &[Case] = &[
    Case {
        input: "𠊎係客家人",
        hakka: "ngai2 he5 hag7 ga1 ngin2",
        hakka_text: "𠊎(ngai2)係(he5)客(hag7)家(ga1)人(ngin2)",
        hakka_list: &[
            ("𠊎", Some("ngai2")),
            ("係", Some("he5")),
            ("客", Some("hag7")),
            ("家", Some("ga1")),
            ("人", Some("ngin2")),
        ],
        ipa_class: "ŋai2 he5 hak7 ka1 ŋin2",
        ipa_value: "ŋai¹¹ he⁵³ hak¹ ka⁴⁴ ŋin¹¹",
        ipa_chao: "ŋai˩˩ he˥˧ hak˩ ka˦˦ ŋin˩˩",
    },
    Case {
        input: "日頭月光",
        hakka: "ngid7 teu2 ngied8 gong1",
        hakka_text: "日(ngid7)頭(teu2)月(ngied8)光(gong1)",
        hakka_list: &[
            ("日", Some("ngid7")),
            ("頭", Some("teu2")),
            ("月", Some("ngied8")),
            ("光", Some("gong1")),
        ],
        ipa_class: "ŋit7 tʰeu2 ŋiet8 koŋ1",
        ipa_value: "ŋit¹ tʰeu¹¹ ŋiet⁵ koŋ⁴⁴",
        ipa_chao: "ŋit˩ tʰeu˩˩ ŋiet˥ koŋ˦˦",
    },
    Case {
        input: "日头月光",
        hakka: "ngid7 teu2 ngied8 gong1",
        hakka_text: "日(ngid7)头(teu2)月(ngied8)光(gong1)",
        hakka_list: &[
            ("日", Some("ngid7")),
            ("头", Some("teu2")),
            ("月", Some("ngied8")),
            ("光", Some("gong1")),
        ],
        ipa_class: "ŋit7 tʰeu2 ŋiet8 koŋ1",
        ipa_value: "ŋit¹ tʰeu¹¹ ŋiet⁵ koŋ⁴⁴",
        ipa_chao: "ŋit˩ tʰeu˩˩ ŋiet˥ koŋ˦˦",
    },
    Case {
        input: "日頭，食飯！",
        hakka: "ngid7 teu2 sid8 fan5",
        hakka_text: "日(ngid7)頭(teu2)，食(sid8)飯(fan5)！",
        hakka_list: &[
            ("日", Some("ngid7")),
            ("頭", Some("teu2")),
            ("，", None),
            ("食", Some("sid8")),
            ("飯", Some("fan5")),
            ("！", None),
        ],
        ipa_class: "ŋit7 tʰeu2 sit8 fan5",
        ipa_value: "ŋit¹ tʰeu¹¹ sit⁵ fan⁵³",
        ipa_chao: "ŋit˩ tʰeu˩˩ sit˥ fan˥˧",
    },
    Case {
        input: "發夢",
        hakka: "bod7 mung5",
        hakka_text: "發(bod7)夢(mung5)",
        hakka_list: &[("發", Some("bod7")), ("夢", Some("mung5"))],
        ipa_class: "pot7 muŋ5",
        ipa_value: "pot¹ muŋ⁵³",
        ipa_chao: "pot˩ muŋ˥˧",
    },
    Case {
        input: "發燒",
        hakka: "fad7 sau1",
        hakka_text: "發(fad7)燒(sau1)",
        hakka_list: &[("發", Some("fad7")), ("燒", Some("sau1"))],
        ipa_class: "fat7 sau1",
        ipa_value: "fat¹ sau⁴⁴",
        ipa_chao: "fat˩ sau˦˦",
    },
    Case {
        input: "發",
        hakka: "fad7",
        hakka_text: "發(fad7)",
        hakka_list: &[("發", Some("fad7"))],
        ipa_class: "fat7",
        ipa_value: "fat¹",
        ipa_chao: "fat˩",
    },
    Case {
        input: "分數",
        hakka: "fun5 su5",
        hakka_text: "分(fun5)數(su5)",
        hakka_list: &[("分", Some("fun5")), ("數", Some("su5"))],
        ipa_class: "fun5 su5",
        ipa_value: "fun⁵³ su⁵³",
        ipa_chao: "fun˥˧ su˥˧",
    },
    Case {
        input: "分辨",
        hakka: "fun1 pien5",
        hakka_text: "分(fun1)辨(pien5)",
        hakka_list: &[("分", Some("fun1")), ("辨", Some("pien5"))],
        ipa_class: "fun1 pʰien5",
        ipa_value: "fun⁴⁴ pʰien⁵³",
        ipa_chao: "fun˦˦ pʰien˥˧",
    },
    Case {
        input: "分",
        hakka: "fun1",
        hakka_text: "分(fun1)",
        hakka_list: &[("分", Some("fun1"))],
        ipa_class: "fun1",
        ipa_value: "fun⁴⁴",
        ipa_chao: "fun˦˦",
    },
    Case {
        input: "歐洲",
        hakka: "eu1 ziu1",
        hakka_text: "歐(eu1)洲(ziu1)",
        hakka_list: &[("歐", Some("eu1")), ("洲", Some("ziu1"))],
        ipa_class: "eu1 tsiu1",
        ipa_value: "eu⁴⁴ tsiu⁴⁴",
        ipa_chao: "eu˦˦ tsiu˦˦",
    },
    Case {
        input: "欧洲",
        hakka: "eu1 ziu1",
        hakka_text: "欧(eu1)洲(ziu1)",
        hakka_list: &[("欧", Some("eu1")), ("洲", Some("ziu1"))],
        ipa_class: "eu1 tsiu1",
        ipa_value: "eu⁴⁴ tsiu⁴⁴",
        ipa_chao: "eu˦˦ tsiu˦˦",
    },
    Case {
        input: "唔好食",
        hakka: "m1 hau3 sid8",
        hakka_text: "唔(m1)好(hau3)食(sid8)",
        hakka_list: &[
            ("唔", Some("m1")),
            ("好", Some("hau3")),
            ("食", Some("sid8")),
        ],
        ipa_class: "m̩1 hau3 sit8",
        ipa_value: "m̩⁴⁴ hau³¹ sit⁵",
        ipa_chao: "m̩˦˦ hau˧˩ sit˥",
    },
    Case {
        input: "你聽我講",
        hakka: "ni3 tang5 ngo1 gong3",
        hakka_text: "你(ni3)聽(tang5)我(ngo1)講(gong3)",
        hakka_list: &[
            ("你", Some("ni3")),
            ("聽", Some("tang5")),
            ("我", Some("ngo1")),
            ("講", Some("gong3")),
        ],
        ipa_class: "ni3 tʰaŋ5 ŋo1 koŋ3",
        ipa_value: "ni³¹ tʰaŋ⁵³ ŋo⁴⁴ koŋ³¹",
        ipa_chao: "ni˧˩ tʰaŋ˥˧ ŋo˦˦ koŋ˧˩",
    },
    Case {
        input: "腦袋老人藍天南面",
        hakka: "nau3 toi5 lau3 ngin2 lam2 tien1 nam2 mien5",
        hakka_text: "腦(nau3)袋(toi5)老(lau3)人(ngin2)藍(lam2)天(tien1)南(nam2)面(mien5)",
        hakka_list: &[
            ("腦", Some("nau3")),
            ("袋", Some("toi5")),
            ("老", Some("lau3")),
            ("人", Some("ngin2")),
            ("藍", Some("lam2")),
            ("天", Some("tien1")),
            ("南", Some("nam2")),
            ("面", Some("mien5")),
        ],
        ipa_class: "nau3 tʰoi5 lau3 ŋin2 lam2 tʰien1 nam2 mien5",
        ipa_value: "nau³¹ tʰoi⁵³ lau³¹ ŋin¹¹ lam¹¹ tʰien⁴⁴ nam¹¹ mien⁵³",
        ipa_chao: "nau˧˩ tʰoi˥˧ lau˧˩ ŋin˩˩ lam˩˩ tʰien˦˦ nam˩˩ mien˥˧",
    },
    Case {
        input: "豬書頭狗病",
        hakka: "zu1 su1 teu2 geu3 piang5",
        hakka_text: "豬(zu1)書(su1)頭(teu2)狗(geu3)病(piang5)",
        hakka_list: &[
            ("豬", Some("zu1")),
            ("書", Some("su1")),
            ("頭", Some("teu2")),
            ("狗", Some("geu3")),
            ("病", Some("piang5")),
        ],
        ipa_class: "tsu1 su1 tʰeu2 keu3 pʰiaŋ5",
        ipa_value: "tsu⁴⁴ su⁴⁴ tʰeu¹¹ keu³¹ pʰiaŋ⁵³",
        ipa_chao: "tsu˦˦ su˦˦ tʰeu˩˩ keu˧˩ pʰiaŋ˥˧",
    },
    Case {
        input: "Hello 客家話 123！",
        hakka: "hag7 ga1 va5",
        hakka_text: "Hello 客(hag7)家(ga1)話(va5) 123！",
        hakka_list: &[
            ("H", None),
            ("e", None),
            ("l", None),
            ("l", None),
            ("o", None),
            (" ", None),
            ("客", Some("hag7")),
            ("家", Some("ga1")),
            ("話", Some("va5")),
            (" ", None),
            ("1", None),
            ("2", None),
            ("3", None),
            ("！", None),
        ],
        ipa_class: "hak7 ka1 va5",
        ipa_value: "hak¹ ka⁴⁴ va⁵³",
        ipa_chao: "hak˩ ka˦˦ va˥˧",
    },
];

const CUSTOM_CASES: &[CustomCase] = &[CustomCase {
    overrides: &[("唔", Some("m2")), ("客家話", Some("hag7 ga1 fa5"))],
    input: "唔係客家話",
    hakka: "m1 he5 hag7 ga1 fa5",
}];

fn expected_pairs(items: &[(&str, Option<&str>)]) -> Vec<(char, Option<String>)> {
    items
        .iter()
        .map(|&(text, pron)| {
            let mut chars = text.chars();
            let ch = chars.next().expect("test case entry must not be empty");
            assert!(
                chars.next().is_none(),
                "test case entry must be one character: {}",
                text
            );
            (ch, pron.map(|value| value.to_string()))
        })
        .collect()
}

#[test]
fn all_seventeen_g2p_vectors() {
    assert_eq!(
        CASES.len(),
        17,
        "the conformance suite must cover 17 vectors"
    );

    let converter = ToHakka::new();
    for case in CASES {
        assert_eq!(
            converter.get_hakka(case.input),
            case.hakka,
            "hakka mismatch for {:?}",
            case.input
        );
        assert_eq!(
            converter.get_hakka_text(case.input),
            case.hakka_text,
            "hakka_text mismatch for {:?}",
            case.input
        );
        assert_eq!(
            converter.get_hakka_list(case.input),
            expected_pairs(case.hakka_list),
            "hakka_list mismatch for {:?}",
            case.input
        );
        assert_eq!(
            converter.get_ipa(case.input, ToneStyle::Class),
            case.ipa_class,
            "ipa_class mismatch for {:?}",
            case.input
        );
        assert_eq!(
            converter.get_ipa(case.input, ToneStyle::Value),
            case.ipa_value,
            "ipa_value mismatch for {:?}",
            case.input
        );
        assert_eq!(
            converter.get_ipa(case.input, ToneStyle::Chao),
            case.ipa_chao,
            "ipa_chao mismatch for {:?}",
            case.input
        );
    }
}

#[test]
fn module_level_api_matches_g2p_vectors() {
    for case in CASES {
        assert_eq!(get_hakka(case.input), case.hakka);
        assert_eq!(get_hakka_text(case.input), case.hakka_text);
        assert_eq!(get_hakka_list(case.input), expected_pairs(case.hakka_list));
        assert_eq!(get_ipa(case.input, ToneStyle::Class), case.ipa_class);
        assert_eq!(get_ipa(case.input, ToneStyle::Value), case.ipa_value);
        assert_eq!(get_ipa(case.input, ToneStyle::Chao), case.ipa_chao);
    }
}

#[test]
fn candidate_lists_and_ipa_lists() {
    let converter = ToHakka::new();

    let candidates = converter.get_hakka_candidates("食");
    assert_eq!(candidates.len(), 1);
    assert_eq!(candidates[0].0, '食');
    assert_eq!(candidates[0].1, vec!["sid8".to_string(), "ci5".to_string()]);

    let default_candidates = get_hakka_candidates("𠊎");
    assert_eq!(default_candidates.len(), 1);
    assert_eq!(default_candidates[0].0, '𠊎');
    assert_eq!(default_candidates[0].1, vec!["ngai2".to_string()]);

    assert_eq!(
        converter.get_ipa_list("日頭，", ToneStyle::Class),
        vec![
            ('日', Some("ŋit7".to_string())),
            ('頭', Some("tʰeu2".to_string())),
            ('，', None),
        ]
    );
    assert_eq!(
        get_ipa_list("天人", ToneStyle::Value),
        vec![
            ('天', Some("tʰien⁴⁴".to_string())),
            ('人', Some("ŋin¹¹".to_string())),
        ]
    );
    assert_eq!(
        get_ipa_text("天人", ToneStyle::Value),
        "天[tʰien⁴⁴]人[ŋin¹¹]"
    );
}

#[test]
fn custom_cases_and_none_deletion() {
    assert_eq!(
        CUSTOM_CASES.len(),
        1,
        "the conformance suite must cover one custom case"
    );
    let spec = &CUSTOM_CASES[0];
    let custom = ToHakka::new().customize(spec.overrides.iter().copied());

    assert_eq!(custom.get_hakka(spec.input), spec.hakka);
    assert_eq!(custom.get_hakka("唔"), "m2");
    assert_eq!(custom.get_hakka("客家話"), "hag7 ga1 fa5");

    assert_eq!(get_hakka("唔"), "m1");

    let removed = custom.customize([("唔", None::<&str>)]);
    assert_eq!(removed.get_hakka_list("唔"), vec![('唔', None::<String>)]);
    assert_eq!(removed.get_hakka("客家話"), "hag7 ga1 fa5");

    let removed_word = custom.customize([("客家話", None::<&str>)]);
    assert_eq!(
        removed_word.get_hakka_list("客家話"),
        vec![
            ('客', Some("hag7".to_string())),
            ('家', Some("ga1".to_string())),
            ('話', Some("va5".to_string())),
        ]
    );

    let from_function = customize([("唔", Some("m2"))]);
    assert_eq!(from_function.get_hakka("唔"), "m2");
}

#[test]
fn ipa_syllable_and_tone_helpers() {
    assert_eq!(hpp_to_ipa("tien1", ToneStyle::Class), "tʰien1");
    assert_eq!(hpp_to_ipa("tien1", ToneStyle::Value), "tʰien⁴⁴");
    assert_eq!(hpp_to_ipa("tien1", ToneStyle::Chao), "tʰien˦˦");
    assert_eq!(hpp_to_ipa("m1", ToneStyle::Value), "m̩⁴⁴");
    assert_eq!(hpp_to_ipa("n3", ToneStyle::Class), "n̩3");
    assert_eq!(hpp_to_ipa("ng2", ToneStyle::Chao), "ŋ̍˩˩");
    assert_eq!(hpp_to_ipa("ngid7", ToneStyle::Class), "ŋit7");
    assert_eq!(hpp_to_ipa("  ngid7  ", ToneStyle::Value), "ŋit¹");
    assert_eq!(hpp_to_ipa("", ToneStyle::Chao), "");
    assert_eq!(hpp_to_ipa("1", ToneStyle::Class), "1");
    assert_eq!(to_hakka::hps_to_ipa("tien1", ToneStyle::Class), "tʰien1");

    assert_eq!(huiyang_tone_value("1"), Some("44"));
    assert_eq!(huiyang_tone_value("2"), Some("11"));
    assert_eq!(huiyang_tone_value("3"), Some("31"));
    assert_eq!(huiyang_tone_value("5"), Some("53"));
    assert_eq!(huiyang_tone_value("7"), Some("1"));
    assert_eq!(huiyang_tone_value("8"), Some("5"));
    assert_eq!(huiyang_tone_value("4"), None);
    assert_eq!(huiyang_tone_value(""), None);
}
