//! Conformance tests for the 81 G2P vectors in `spec/g2p_vectors.json`,
//! plus custom overrides, candidate inspection, Viterbi DP, and tone-style checks.

use to_hakka::{
    apply_nl_fuzzy, customize, get_hakka, get_hakka_candidates, get_hakka_list, get_hakka_text,
    get_hakka_tokens, get_ipa, get_ipa_list, get_ipa_text, get_ruby_html, hpp_to_ipa,
    hpp_to_ipa_narrow, huiyang_tone_value, strip_tone, ToHakka, TokenSource, ToneStyle,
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
        hakka_list: &[("𠊎", Some("ngai2")), ("係", Some("he5")), ("客", Some("hag7")), ("家", Some("ga1")), ("人", Some("ngin2"))],
        ipa_class: "ŋai2 he5 hak7 ka1 ŋin2",
        ipa_value: "ŋai¹¹ he⁵³ hak¹ ka⁴⁴ ŋin¹¹",
        ipa_chao: "ŋai˩˩ he˥˧ hak˩ ka˦˦ ŋin˩˩",
    },
    Case {
        input: "日頭月光",
        hakka: "ngid7 teu2 ngied8 gong1",
        hakka_text: "日(ngid7)頭(teu2)月(ngied8)光(gong1)",
        hakka_list: &[("日", Some("ngid7")), ("頭", Some("teu2")), ("月", Some("ngied8")), ("光", Some("gong1"))],
        ipa_class: "ŋit7 tʰeu2 ŋiet8 koŋ1",
        ipa_value: "ŋit¹ tʰeu¹¹ ŋiet⁵ koŋ⁴⁴",
        ipa_chao: "ŋit˩ tʰeu˩˩ ŋiet˥ koŋ˦˦",
    },
    Case {
        input: "日头月光",
        hakka: "ngid7 teu2 ngied8 gong1",
        hakka_text: "日(ngid7)头(teu2)月(ngied8)光(gong1)",
        hakka_list: &[("日", Some("ngid7")), ("头", Some("teu2")), ("月", Some("ngied8")), ("光", Some("gong1"))],
        ipa_class: "ŋit7 tʰeu2 ŋiet8 koŋ1",
        ipa_value: "ŋit¹ tʰeu¹¹ ŋiet⁵ koŋ⁴⁴",
        ipa_chao: "ŋit˩ tʰeu˩˩ ŋiet˥ koŋ˦˦",
    },
    Case {
        input: "日頭，食飯！",
        hakka: "ngid7 teu2 sid8 fan5",
        hakka_text: "日(ngid7)頭(teu2)，食(sid8)飯(fan5)！",
        hakka_list: &[("日", Some("ngid7")), ("頭", Some("teu2")), ("，", None), ("食", Some("sid8")), ("飯", Some("fan5")), ("！", None)],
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
        hakka_list: &[("唔", Some("m1")), ("好", Some("hau3")), ("食", Some("sid8"))],
        ipa_class: "m̩1 hau3 sit8",
        ipa_value: "m̩⁴⁴ hau³¹ sit⁵",
        ipa_chao: "m̩˦˦ hau˧˩ sit˥",
    },
    Case {
        input: "你聽我講",
        hakka: "ni3 tang5 ngo1 gong3",
        hakka_text: "你(ni3)聽(tang5)我(ngo1)講(gong3)",
        hakka_list: &[("你", Some("ni3")), ("聽", Some("tang5")), ("我", Some("ngo1")), ("講", Some("gong3"))],
        ipa_class: "ni3 tʰaŋ5 ŋo1 koŋ3",
        ipa_value: "ni³¹ tʰaŋ⁵³ ŋo⁴⁴ koŋ³¹",
        ipa_chao: "ni˧˩ tʰaŋ˥˧ ŋo˦˦ koŋ˧˩",
    },
    Case {
        input: "腦袋老人藍天南面",
        hakka: "nau3 toi5 lau3 ngin2 lam2 tien1 nam2 mien5",
        hakka_text: "腦(nau3)袋(toi5)老(lau3)人(ngin2)藍(lam2)天(tien1)南(nam2)面(mien5)",
        hakka_list: &[("腦", Some("nau3")), ("袋", Some("toi5")), ("老", Some("lau3")), ("人", Some("ngin2")), ("藍", Some("lam2")), ("天", Some("tien1")), ("南", Some("nam2")), ("面", Some("mien5"))],
        ipa_class: "nau3 tʰoi5 lau3 ŋin2 lam2 tʰien1 nam2 mien5",
        ipa_value: "nau³¹ tʰoi⁵³ lau³¹ ŋin¹¹ lam¹¹ tʰien⁴⁴ nam¹¹ mien⁵³",
        ipa_chao: "nau˧˩ tʰoi˥˧ lau˧˩ ŋin˩˩ lam˩˩ tʰien˦˦ nam˩˩ mien˥˧",
    },
    Case {
        input: "豬書頭狗病",
        hakka: "zu1 su1 teu2 geu3 piang5",
        hakka_text: "豬(zu1)書(su1)頭(teu2)狗(geu3)病(piang5)",
        hakka_list: &[("豬", Some("zu1")), ("書", Some("su1")), ("頭", Some("teu2")), ("狗", Some("geu3")), ("病", Some("piang5"))],
        ipa_class: "tsu1 su1 tʰeu2 keu3 pʰiaŋ5",
        ipa_value: "tsu⁴⁴ su⁴⁴ tʰeu¹¹ keu³¹ pʰiaŋ⁵³",
        ipa_chao: "tsu˦˦ su˦˦ tʰeu˩˩ keu˧˩ pʰiaŋ˥˧",
    },
    Case {
        input: "Hello 客家話 123！",
        hakka: "hag7 ga1 va5",
        hakka_text: "Hello 客(hag7)家(ga1)話(va5) 123！",
        hakka_list: &[("H", None), ("e", None), ("l", None), ("l", None), ("o", None), (" ", None), ("客", Some("hag7")), ("家", Some("ga1")), ("話", Some("va5")), (" ", None), ("1", None), ("2", None), ("3", None), ("！", None)],
        ipa_class: "hak7 ka1 va5",
        ipa_value: "hak¹ ka⁴⁴ va⁵³",
        ipa_chao: "hak˩ ka˦˦ va˥˧",
    },
    Case {
        input: "頭髮",
        hakka: "teu2 fad7",
        hakka_text: "頭(teu2)髮(fad7)",
        hakka_list: &[("頭", Some("teu2")), ("髮", Some("fad7"))],
        ipa_class: "tʰeu2 fat7",
        ipa_value: "tʰeu¹¹ fat¹",
        ipa_chao: "tʰeu˩˩ fat˩",
    },
    Case {
        input: "头发",
        hakka: "teu2 fad7",
        hakka_text: "头(teu2)发(fad7)",
        hakka_list: &[("头", Some("teu2")), ("发", Some("fad7"))],
        ipa_class: "tʰeu2 fat7",
        ipa_value: "tʰeu¹¹ fat¹",
        ipa_chao: "tʰeu˩˩ fat˩",
    },
    Case {
        input: "發展",
        hakka: "fad7 zien3",
        hakka_text: "發(fad7)展(zien3)",
        hakka_list: &[("發", Some("fad7")), ("展", Some("zien3"))],
        ipa_class: "fat7 tsien3",
        ipa_value: "fat¹ tsien³¹",
        ipa_chao: "fat˩ tsien˧˩",
    },
    Case {
        input: "发展",
        hakka: "fad7 zien3",
        hakka_text: "发(fad7)展(zien3)",
        hakka_list: &[("发", Some("fad7")), ("展", Some("zien3"))],
        ipa_class: "fat7 tsien3",
        ipa_value: "fat¹ tsien³¹",
        ipa_chao: "fat˩ tsien˧˩",
    },
    Case {
        input: "發現",
        hakka: "fad7 hien5",
        hakka_text: "發(fad7)現(hien5)",
        hakka_list: &[("發", Some("fad7")), ("現", Some("hien5"))],
        ipa_class: "fat7 hien5",
        ipa_value: "fat¹ hien⁵³",
        ipa_chao: "fat˩ hien˥˧",
    },
    Case {
        input: "发现",
        hakka: "fad7 hien5",
        hakka_text: "发(fad7)现(hien5)",
        hakka_list: &[("发", Some("fad7")), ("现", Some("hien5"))],
        ipa_class: "fat7 hien5",
        ipa_value: "fat¹ hien⁵³",
        ipa_chao: "fat˩ hien˥˧",
    },
    Case {
        input: "神聖",
        hakka: "sin2 sin5",
        hakka_text: "神(sin2)聖(sin5)",
        hakka_list: &[("神", Some("sin2")), ("聖", Some("sin5"))],
        ipa_class: "sin2 sin5",
        ipa_value: "sin¹¹ sin⁵³",
        ipa_chao: "sin˩˩ sin˥˧",
    },
    Case {
        input: "神圣",
        hakka: "sin2 sin5",
        hakka_text: "神(sin2)圣(sin5)",
        hakka_list: &[("神", Some("sin2")), ("圣", Some("sin5"))],
        ipa_class: "sin2 sin5",
        ipa_value: "sin¹¹ sin⁵³",
        ipa_chao: "sin˩˩ sin˥˧",
    },
    Case {
        input: "婦女",
        hakka: "fu5 ng3",
        hakka_text: "婦(fu5)女(ng3)",
        hakka_list: &[("婦", Some("fu5")), ("女", Some("ng3"))],
        ipa_class: "fu5 ŋ̍3",
        ipa_value: "fu⁵³ ŋ̍³¹",
        ipa_chao: "fu˥˧ ŋ̍˧˩",
    },
    Case {
        input: "妇女",
        hakka: "fu5 ng3",
        hakka_text: "妇(fu5)女(ng3)",
        hakka_list: &[("妇", Some("fu5")), ("女", Some("ng3"))],
        ipa_class: "fu5 ŋ̍3",
        ipa_value: "fu⁵³ ŋ̍³¹",
        ipa_chao: "fu˥˧ ŋ̍˧˩",
    },
    Case {
        input: "寧靜",
        hakka: "nen2 cin5",
        hakka_text: "寧(nen2)靜(cin5)",
        hakka_list: &[("寧", Some("nen2")), ("靜", Some("cin5"))],
        ipa_class: "nen2 tsʰin5",
        ipa_value: "nen¹¹ tsʰin⁵³",
        ipa_chao: "nen˩˩ tsʰin˥˧",
    },
    Case {
        input: "宁静",
        hakka: "nen2 cin5",
        hakka_text: "宁(nen2)静(cin5)",
        hakka_list: &[("宁", Some("nen2")), ("静", Some("cin5"))],
        ipa_class: "nen2 tsʰin5",
        ipa_value: "nen¹¹ tsʰin⁵³",
        ipa_chao: "nen˩˩ tsʰin˥˧",
    },
    Case {
        input: "價格",
        hakka: "ga5 gag7",
        hakka_text: "價(ga5)格(gag7)",
        hakka_list: &[("價", Some("ga5")), ("格", Some("gag7"))],
        ipa_class: "ka5 kak7",
        ipa_value: "ka⁵³ kak¹",
        ipa_chao: "ka˥˧ kak˩",
    },
    Case {
        input: "价格",
        hakka: "ga5 gag7",
        hakka_text: "价(ga5)格(gag7)",
        hakka_list: &[("价", Some("ga5")), ("格", Some("gag7"))],
        ipa_class: "ka5 kak7",
        ipa_value: "ka⁵³ kak¹",
        ipa_chao: "ka˥˧ kak˩",
    },
    Case {
        input: "兒童",
        hakka: "i2 tung2",
        hakka_text: "兒(i2)童(tung2)",
        hakka_list: &[("兒", Some("i2")), ("童", Some("tung2"))],
        ipa_class: "i2 tʰuŋ2",
        ipa_value: "i¹¹ tʰuŋ¹¹",
        ipa_chao: "i˩˩ tʰuŋ˩˩",
    },
    Case {
        input: "儿童",
        hakka: "i2 tung2",
        hakka_text: "儿(i2)童(tung2)",
        hakka_list: &[("儿", Some("i2")), ("童", Some("tung2"))],
        ipa_class: "i2 tʰuŋ2",
        ipa_value: "i¹¹ tʰuŋ¹¹",
        ipa_chao: "i˩˩ tʰuŋ˩˩",
    },
    Case {
        input: "什麼",
        hakka: "sib8 mo1",
        hakka_text: "什(sib8)麼(mo1)",
        hakka_list: &[("什", Some("sib8")), ("麼", Some("mo1"))],
        ipa_class: "sip8 mo1",
        ipa_value: "sip⁵ mo⁴⁴",
        ipa_chao: "sip˥ mo˦˦",
    },
    Case {
        input: "什么",
        hakka: "sib8 mo1",
        hakka_text: "什(sib8)么(mo1)",
        hakka_list: &[("什", Some("sib8")), ("么", Some("mo1"))],
        ipa_class: "sip8 mo1",
        ipa_value: "sip⁵ mo⁴⁴",
        ipa_chao: "sip˥ mo˦˦",
    },
    Case {
        input: "怎麼",
        hakka: "zen1 mo1",
        hakka_text: "怎(zen1)麼(mo1)",
        hakka_list: &[("怎", Some("zen1")), ("麼", Some("mo1"))],
        ipa_class: "tsen1 mo1",
        ipa_value: "tsen⁴⁴ mo⁴⁴",
        ipa_chao: "tsen˦˦ mo˦˦",
    },
    Case {
        input: "怎么",
        hakka: "zen1 mo1",
        hakka_text: "怎(zen1)么(mo1)",
        hakka_list: &[("怎", Some("zen1")), ("么", Some("mo1"))],
        ipa_class: "tsen1 mo1",
        ipa_value: "tsen⁴⁴ mo⁴⁴",
        ipa_chao: "tsen˦˦ mo˦˦",
    },
    Case {
        input: "歷史",
        hakka: "lid8 su3",
        hakka_text: "歷(lid8)史(su3)",
        hakka_list: &[("歷", Some("lid8")), ("史", Some("su3"))],
        ipa_class: "lit8 su3",
        ipa_value: "lit⁵ su³¹",
        ipa_chao: "lit˥ su˧˩",
    },
    Case {
        input: "历史",
        hakka: "lid8 su3",
        hakka_text: "历(lid8)史(su3)",
        hakka_list: &[("历", Some("lid8")), ("史", Some("su3"))],
        ipa_class: "lit8 su3",
        ipa_value: "lit⁵ su³¹",
        ipa_chao: "lit˥ su˧˩",
    },
    Case {
        input: "壓力",
        hakka: "eb7 lid8",
        hakka_text: "壓(eb7)力(lid8)",
        hakka_list: &[("壓", Some("eb7")), ("力", Some("lid8"))],
        ipa_class: "ep7 lit8",
        ipa_value: "ep¹ lit⁵",
        ipa_chao: "ep˩ lit˥",
    },
    Case {
        input: "压力",
        hakka: "eb7 lid8",
        hakka_text: "压(eb7)力(lid8)",
        hakka_list: &[("压", Some("eb7")), ("力", Some("lid8"))],
        ipa_class: "ep7 lit8",
        ipa_value: "ep¹ lit⁵",
        ipa_chao: "ep˩ lit˥",
    },
    Case {
        input: "社會",
        hakka: "sa1 fui5",
        hakka_text: "社(sa1)會(fui5)",
        hakka_list: &[("社", Some("sa1")), ("會", Some("fui5"))],
        ipa_class: "sa1 fui5",
        ipa_value: "sa⁴⁴ fui⁵³",
        ipa_chao: "sa˦˦ fui˥˧",
    },
    Case {
        input: "開會",
        hakka: "hoi1 fui5",
        hakka_text: "開(hoi1)會(fui5)",
        hakka_list: &[("開", Some("hoi1")), ("會", Some("fui5"))],
        ipa_class: "hoi1 fui5",
        ipa_value: "hoi⁴⁴ fui⁵³",
        ipa_chao: "hoi˦˦ fui˥˧",
    },
    Case {
        input: "委員會",
        hakka: "vui1 ien2 fui5",
        hakka_text: "委(vui1)員(ien2)會(fui5)",
        hakka_list: &[("委", Some("vui1")), ("員", Some("ien2")), ("會", Some("fui5"))],
        ipa_class: "vui1 ien2 fui5",
        ipa_value: "vui⁴⁴ ien¹¹ fui⁵³",
        ipa_chao: "vui˦˦ ien˩˩ fui˥˧",
    },
    Case {
        input: "會員",
        hakka: "fui5 ien2",
        hakka_text: "會(fui5)員(ien2)",
        hakka_list: &[("會", Some("fui5")), ("員", Some("ien2"))],
        ipa_class: "fui5 ien2",
        ipa_value: "fui⁵³ ien¹¹",
        ipa_chao: "fui˥˧ ien˩˩",
    },
    Case {
        input: "會唔會",
        hakka: "voi5 m1 voi5",
        hakka_text: "會(voi5)唔(m1)會(voi5)",
        hakka_list: &[("會", Some("voi5")), ("唔", Some("m1")), ("會", Some("voi5"))],
        ipa_class: "voi5 m̩1 voi5",
        ipa_value: "voi⁵³ m̩⁴⁴ voi⁵³",
        ipa_chao: "voi˥˧ m̩˦˦ voi˥˧",
    },
    Case {
        input: "会唔会",
        hakka: "voi5 m1 voi5",
        hakka_text: "会(voi5)唔(m1)会(voi5)",
        hakka_list: &[("会", Some("voi5")), ("唔", Some("m1")), ("会", Some("voi5"))],
        ipa_class: "voi5 m̩1 voi5",
        ipa_value: "voi⁵³ m̩⁴⁴ voi⁵³",
        ipa_chao: "voi˥˧ m̩˦˦ voi˥˧",
    },
    Case {
        input: "會不會",
        hakka: "voi5 bud7 voi5",
        hakka_text: "會(voi5)不(bud7)會(voi5)",
        hakka_list: &[("會", Some("voi5")), ("不", Some("bud7")), ("會", Some("voi5"))],
        ipa_class: "voi5 put7 voi5",
        ipa_value: "voi⁵³ put¹ voi⁵³",
        ipa_chao: "voi˥˧ put˩ voi˥˧",
    },
    Case {
        input: "我會去",
        hakka: "ngo1 voi5 hi5",
        hakka_text: "我(ngo1)會(voi5)去(hi5)",
        hakka_list: &[("我", Some("ngo1")), ("會", Some("voi5")), ("去", Some("hi5"))],
        ipa_class: "ŋo1 voi5 hi5",
        ipa_value: "ŋo⁴⁴ voi⁵³ hi⁵³",
        ipa_chao: "ŋo˦˦ voi˥˧ hi˥˧",
    },
    Case {
        input: "幹活",
        hakka: "gon5 fad8",
        hakka_text: "幹(gon5)活(fad8)",
        hakka_list: &[("幹", Some("gon5")), ("活", Some("fad8"))],
        ipa_class: "kon5 fat8",
        ipa_value: "kon⁵³ fat⁵",
        ipa_chao: "kon˥˧ fat˥",
    },
    Case {
        input: "干活",
        hakka: "gon5 fad8",
        hakka_text: "干(gon5)活(fad8)",
        hakka_list: &[("干", Some("gon5")), ("活", Some("fad8"))],
        ipa_class: "kon5 fat8",
        ipa_value: "kon⁵³ fat⁵",
        ipa_chao: "kon˥˧ fat˥",
    },
    Case {
        input: "乾淨",
        hakka: "gon1 ciang5",
        hakka_text: "乾(gon1)淨(ciang5)",
        hakka_list: &[("乾", Some("gon1")), ("淨", Some("ciang5"))],
        ipa_class: "kon1 tsʰiaŋ5",
        ipa_value: "kon⁴⁴ tsʰiaŋ⁵³",
        ipa_chao: "kon˦˦ tsʰiaŋ˥˧",
    },
    Case {
        input: "干净",
        hakka: "gon1 ciang5",
        hakka_text: "干(gon1)净(ciang5)",
        hakka_list: &[("干", Some("gon1")), ("净", Some("ciang5"))],
        ipa_class: "kon1 tsʰiaŋ5",
        ipa_value: "kon⁴⁴ tsʰiaŋ⁵³",
        ipa_chao: "kon˦˦ tsʰiaŋ˥˧",
    },
    Case {
        input: "隻雞",
        hakka: "zag7 gai1",
        hakka_text: "隻(zag7)雞(gai1)",
        hakka_list: &[("隻", Some("zag7")), ("雞", Some("gai1"))],
        ipa_class: "tsak7 kai1",
        ipa_value: "tsak¹ kai⁴⁴",
        ipa_chao: "tsak˩ kai˦˦",
    },
    Case {
        input: "只鸡",
        hakka: "zag7 gai1",
        hakka_text: "只(zag7)鸡(gai1)",
        hakka_list: &[("只", Some("zag7")), ("鸡", Some("gai1"))],
        ipa_class: "tsak7 kai1",
        ipa_value: "tsak¹ kai⁴⁴",
        ipa_chao: "tsak˩ kai˦˦",
    },
    Case {
        input: "松樹",
        hakka: "cung2 su5",
        hakka_text: "松(cung2)樹(su5)",
        hakka_list: &[("松", Some("cung2")), ("樹", Some("su5"))],
        ipa_class: "tsʰuŋ2 su5",
        ipa_value: "tsʰuŋ¹¹ su⁵³",
        ipa_chao: "tsʰuŋ˩˩ su˥˧",
    },
    Case {
        input: "松树",
        hakka: "cung2 su5",
        hakka_text: "松(cung2)树(su5)",
        hakka_list: &[("松", Some("cung2")), ("树", Some("su5"))],
        ipa_class: "tsʰuŋ2 su5",
        ipa_value: "tsʰuŋ¹¹ su⁵³",
        ipa_chao: "tsʰuŋ˩˩ su˥˧",
    },
    Case {
        input: "輕鬆",
        hakka: "kiang1 sung1",
        hakka_text: "輕(kiang1)鬆(sung1)",
        hakka_list: &[("輕", Some("kiang1")), ("鬆", Some("sung1"))],
        ipa_class: "kʰiaŋ1 suŋ1",
        ipa_value: "kʰiaŋ⁴⁴ suŋ⁴⁴",
        ipa_chao: "kʰiaŋ˦˦ suŋ˦˦",
    },
    Case {
        input: "轻松",
        hakka: "kiang1 sung1",
        hakka_text: "轻(kiang1)松(sung1)",
        hakka_list: &[("轻", Some("kiang1")), ("松", Some("sung1"))],
        ipa_class: "kʰiaŋ1 suŋ1",
        ipa_value: "kʰiaŋ⁴⁴ suŋ⁴⁴",
        ipa_chao: "kʰiaŋ˦˦ suŋ˦˦",
    },
    Case {
        input: "關係",
        hakka: "gan1 he5",
        hakka_text: "關(gan1)係(he5)",
        hakka_list: &[("關", Some("gan1")), ("係", Some("he5"))],
        ipa_class: "kan1 he5",
        ipa_value: "kan⁴⁴ he⁵³",
        ipa_chao: "kan˦˦ he˥˧",
    },
    Case {
        input: "关系",
        hakka: "gan1 he5",
        hakka_text: "关(gan1)系(he5)",
        hakka_list: &[("关", Some("gan1")), ("系", Some("he5"))],
        ipa_class: "kan1 he5",
        ipa_value: "kan⁴⁴ he⁵³",
        ipa_chao: "kan˦˦ he˥˧",
    },
    Case {
        input: "我系客家人",
        hakka: "ngo1 he5 hag7 ga1 ngin2",
        hakka_text: "我(ngo1)系(he5)客(hag7)家(ga1)人(ngin2)",
        hakka_list: &[("我", Some("ngo1")), ("系", Some("he5")), ("客", Some("hag7")), ("家", Some("ga1")), ("人", Some("ngin2"))],
        ipa_class: "ŋo1 he5 hak7 ka1 ŋin2",
        ipa_value: "ŋo⁴⁴ he⁵³ hak¹ ka⁴⁴ ŋin¹¹",
        ipa_chao: "ŋo˦˦ he˥˧ hak˩ ka˦˦ ŋin˩˩",
    },
    Case {
        input: "系統",
        hakka: "hi5 tung3",
        hakka_text: "系(hi5)統(tung3)",
        hakka_list: &[("系", Some("hi5")), ("統", Some("tung3"))],
        ipa_class: "hi5 tʰuŋ3",
        ipa_value: "hi⁵³ tʰuŋ³¹",
        ipa_chao: "hi˥˧ tʰuŋ˧˩",
    },
    Case {
        input: "系统",
        hakka: "hi5 tung3",
        hakka_text: "系(hi5)统(tung3)",
        hakka_list: &[("系", Some("hi5")), ("统", Some("tung3"))],
        ipa_class: "hi5 tʰuŋ3",
        ipa_value: "hi⁵³ tʰuŋ³¹",
        ipa_chao: "hi˥˧ tʰuŋ˧˩",
    },
    Case {
        input: "恢復",
        hakka: "foi1 fug8",
        hakka_text: "恢(foi1)復(fug8)",
        hakka_list: &[("恢", Some("foi1")), ("復", Some("fug8"))],
        ipa_class: "foi1 fuk8",
        ipa_value: "foi⁴⁴ fuk⁵",
        ipa_chao: "foi˦˦ fuk˥",
    },
    Case {
        input: "恢复",
        hakka: "foi1 fug8",
        hakka_text: "恢(foi1)复(fug8)",
        hakka_list: &[("恢", Some("foi1")), ("复", Some("fug8"))],
        ipa_class: "foi1 fuk8",
        ipa_value: "foi⁴⁴ fuk⁵",
        ipa_chao: "foi˦˦ fuk˥",
    },
    Case {
        input: "重複",
        hakka: "cung2 fug7",
        hakka_text: "重(cung2)複(fug7)",
        hakka_list: &[("重", Some("cung2")), ("複", Some("fug7"))],
        ipa_class: "tsʰuŋ2 fuk7",
        ipa_value: "tsʰuŋ¹¹ fuk¹",
        ipa_chao: "tsʰuŋ˩˩ fuk˩",
    },
    Case {
        input: "重复",
        hakka: "cung2 fug7",
        hakka_text: "重(cung2)复(fug7)",
        hakka_list: &[("重", Some("cung2")), ("复", Some("fug7"))],
        ipa_class: "tsʰuŋ2 fuk7",
        ipa_value: "tsʰuŋ¹¹ fuk¹",
        ipa_chao: "tsʰuŋ˩˩ fuk˩",
    },
    Case {
        input: "屋邨",
        hakka: "vug7 cun1",
        hakka_text: "屋(vug7)邨(cun1)",
        hakka_list: &[("屋", Some("vug7")), ("邨", Some("cun1"))],
        ipa_class: "vuk7 tsʰun1",
        ipa_value: "vuk¹ tsʰun⁴⁴",
        ipa_chao: "vuk˩ tsʰun˦˦",
    },
    Case {
        input: "綫索",
        hakka: "sien5 sog7",
        hakka_text: "綫(sien5)索(sog7)",
        hakka_list: &[("綫", Some("sien5")), ("索", Some("sog7"))],
        ipa_class: "sien5 sok7",
        ipa_value: "sien⁵³ sok¹",
        ipa_chao: "sien˥˧ sok˩",
    },
    Case {
        input: "麪包",
        hakka: "mien5 bau1",
        hakka_text: "麪(mien5)包(bau1)",
        hakka_list: &[("麪", Some("mien5")), ("包", Some("bau1"))],
        ipa_class: "mien5 pau1",
        ipa_value: "mien⁵³ pau⁴⁴",
        ipa_chao: "mien˥˧ pau˦˦",
    },
    Case {
        input: "好尞",
        hakka: "hau3 liau5",
        hakka_text: "好(hau3)尞(liau5)",
        hakka_list: &[("好", Some("hau3")), ("尞", Some("liau5"))],
        ipa_class: "hau3 liau5",
        ipa_value: "hau³¹ liau⁵³",
        ipa_chao: "hau˧˩ liau˥˧",
    },
    Case {
        input: "做麼个",
        hakka: "zo5 mo1 ge5",
        hakka_text: "做(zo5)麼(mo1)个(ge5)",
        hakka_list: &[("做", Some("zo5")), ("麼", Some("mo1")), ("个", Some("ge5"))],
        ipa_class: "tso5 mo1 ke5",
        ipa_value: "tso⁵³ mo⁴⁴ ke⁵³",
        ipa_chao: "tso˥˧ mo˦˦ ke˥˧",
    },
    Case {
        input: "我當時",
        hakka: "ngo1 dong1 si2",
        hakka_text: "我(ngo1)當(dong1)時(si2)",
        hakka_list: &[("我", Some("ngo1")), ("當", Some("dong1")), ("時", Some("si2"))],
        ipa_class: "ŋo1 toŋ1 si2",
        ipa_value: "ŋo⁴⁴ toŋ⁴⁴ si¹¹",
        ipa_chao: "ŋo˦˦ toŋ˦˦ si˩˩",
    },
    Case {
        input: "一時間",
        hakka: "id7 si2 gan1",
        hakka_text: "一(id7)時(si2)間(gan1)",
        hakka_list: &[("一", Some("id7")), ("時", Some("si2")), ("間", Some("gan1"))],
        ipa_class: "it7 si2 kan1",
        ipa_value: "it¹ si¹¹ kan⁴⁴",
        ipa_chao: "it˩ si˩˩ kan˦˦",
    },
    Case {
        input: "大學生",
        hakka: "tai5 hog8 sang1",
        hakka_text: "大(tai5)學(hog8)生(sang1)",
        hakka_list: &[("大", Some("tai5")), ("學", Some("hog8")), ("生", Some("sang1"))],
        ipa_class: "tʰai5 hok8 saŋ1",
        ipa_value: "tʰai⁵³ hok⁵ saŋ⁴⁴",
        ipa_chao: "tʰai˥˧ hok˥ saŋ˦˦",
    },
    Case {
        input: "中學生",
        hakka: "zung1 hog8 sang1",
        hakka_text: "中(zung1)學(hog8)生(sang1)",
        hakka_list: &[("中", Some("zung1")), ("學", Some("hog8")), ("生", Some("sang1"))],
        ipa_class: "tsuŋ1 hok8 saŋ1",
        ipa_value: "tsuŋ⁴⁴ hok⁵ saŋ⁴⁴",
        ipa_chao: "tsuŋ˦˦ hok˥ saŋ˦˦",
    },
    Case {
        input: "小學生",
        hakka: "siau3 hog8 sang1",
        hakka_text: "小(siau3)學(hog8)生(sang1)",
        hakka_list: &[("小", Some("siau3")), ("學", Some("hog8")), ("生", Some("sang1"))],
        ipa_class: "siau3 hok8 saŋ1",
        ipa_value: "siau³¹ hok⁵ saŋ⁴⁴",
        ipa_chao: "siau˧˩ hok˥ saŋ˦˦",
    },
    Case {
        input: "一定唔會",
        hakka: "id7 tin5 m1 voi5",
        hakka_text: "一(id7)定(tin5)唔(m1)會(voi5)",
        hakka_list: &[("一", Some("id7")), ("定", Some("tin5")), ("唔", Some("m1")), ("會", Some("voi5"))],
        ipa_class: "it7 tʰin5 m̩1 voi5",
        ipa_value: "it¹ tʰin⁵³ m̩⁴⁴ voi⁵³",
        ipa_chao: "it˩ tʰin˥˧ m̩˦˦ voi˥˧",
    },
    Case {
        input: "總會痛",
        hakka: "zung3 voi5 tung5",
        hakka_text: "總(zung3)會(voi5)痛(tung5)",
        hakka_list: &[("總", Some("zung3")), ("會", Some("voi5")), ("痛", Some("tung5"))],
        ipa_class: "tsuŋ3 voi5 tʰuŋ5",
        ipa_value: "tsuŋ³¹ voi⁵³ tʰuŋ⁵³",
        ipa_chao: "tsuŋ˧˩ voi˥˧ tʰuŋ˥˧",
    },
    Case {
        input: "間中都會",
        hakka: "gan5 zung1 du1 voi5",
        hakka_text: "間(gan5)中(zung1)都(du1)會(voi5)",
        hakka_list: &[("間", Some("gan5")), ("中", Some("zung1")), ("都", Some("du1")), ("會", Some("voi5"))],
        ipa_class: "kan5 tsuŋ1 tu1 voi5",
        ipa_value: "kan⁵³ tsuŋ⁴⁴ tu⁴⁴ voi⁵³",
        ipa_chao: "kan˥˧ tsuŋ˦˦ tu˦˦ voi˥˧",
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
fn all_g2p_vectors() {
    assert_eq!(
        CASES.len(),
        81,
        "the conformance suite must cover 81 vectors"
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

    let override_viterbi = customize([("我當", Some("ngo1 dong5"))]);
    assert_eq!(override_viterbi.get_hakka("我當時"), "ngo1 dong5 si2");
    let reset_viterbi = override_viterbi.customize([("我當", None::<&str>)]);
    assert_eq!(reset_viterbi.get_hakka("我當時"), "ngo1 dong1 si2");

    let from_function = customize([("唔", Some("m2"))]);
    assert_eq!(from_function.get_hakka("唔"), "m2");
}

#[test]
fn viterbi_and_simplified_parity() {
    assert_eq!(get_hakka("我當時"), "ngo1 dong1 si2");
    assert_eq!(get_hakka("一時間"), "id7 si2 gan1");
    assert_eq!(get_hakka("大學生"), "tai5 hog8 sang1");
    assert_eq!(get_hakka("头发"), get_hakka("頭髮"));
    assert_eq!(get_hakka("干活"), get_hakka("幹活"));
    assert_eq!(get_hakka("只鸡"), get_hakka("隻雞"));
    assert_eq!(get_hakka("松树"), get_hakka("松樹"));
    assert_eq!(get_hakka("我系客家人"), "ngo1 he5 hag7 ga1 ngin2");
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

    assert_eq!(huiyang_tone_value("1"), Some("44"));
    assert_eq!(huiyang_tone_value("2"), Some("11"));
    assert_eq!(huiyang_tone_value("3"), Some("31"));
    assert_eq!(huiyang_tone_value("5"), Some("53"));
    assert_eq!(huiyang_tone_value("7"), Some("1"));
    assert_eq!(huiyang_tone_value("8"), Some("5"));
    assert_eq!(huiyang_tone_value("4"), None);
    assert_eq!(huiyang_tone_value(""), None);
}

#[test]
fn phase2_extended_ipa_nl_fuzzy_tokens_and_ruby() {
    assert_eq!(hpp_to_ipa("tien1*2", ToneStyle::Value), "tʰien¹¹");
    assert_eq!(hpp_to_ipa("tien1*", ToneStyle::Chao), "tʰien˦˦");
    assert_eq!(hpp_to_ipa("tien01", ToneStyle::Value), "tʰien01");
    assert_eq!(hpp_to_ipa("tien53", ToneStyle::Chao), "tʰien˥˧");
    assert_eq!(hpp_to_ipa("'iu1", ToneStyle::Class), "ʔiu1");
    assert_eq!(hpp_to_ipa("sann1", ToneStyle::Class), "sa\u{0303}1");
    assert_eq!(hpp_to_ipa("mh1", ToneStyle::Value), "m̩ʔ⁴⁴");
    assert_eq!(hpp_to_ipa_narrow("ngid7", ToneStyle::Value, true), "ɲit̚¹");
    assert_eq!(hpp_to_ipa_narrow("hag7", ToneStyle::Value, true), "hak̚¹");
    assert_eq!(hpp_to_ipa_narrow("gi1", ToneStyle::Class, true), "ci1");
    assert_eq!(hpp_to_ipa_narrow("hi5", ToneStyle::Class, true), "çi5");
    assert_eq!(strip_tone("tien1*2"), "tien");
    assert_eq!(strip_tone("1"), "1");
    assert_eq!(apply_nl_fuzzy("nau3"), "lau3");
    assert_eq!(apply_nl_fuzzy("ngin2"), "ngin2");
    assert_eq!(apply_nl_fuzzy("n3"), "n3");

    let fuzzy = ToHakka::new().with_nl_fuzzy(true);
    assert_eq!(
        fuzzy.get_hakka("腦袋老人藍天南面"),
        "lau3 toi5 lau3 ngin2 lam2 tien1 lam2 mien5"
    );
    let narrow = ToHakka::new().with_narrow_ipa(true);
    assert_eq!(narrow.get_ipa("日", ToneStyle::Value), "ɲit̚¹");

    let custom = customize([("測試詞", Some("ced7 ci5 cu2")), ("𠊎", Some("ngai2"))]);
    let tokens = custom.get_hakka_tokens("日頭食邨飆測試詞𠊎！");
    let find_src = |target: &str| {
        tokens
            .iter()
            .find(|tok| tok.text == target)
            .map(|tok| tok.source)
    };
    assert_eq!(find_src("日頭"), Some(TokenSource::Word));
    assert_eq!(find_src("食"), Some(TokenSource::Char));
    assert_eq!(find_src("邨"), Some(TokenSource::Variant));
    assert_eq!(find_src("飆"), Some(TokenSource::Predicted));
    assert_eq!(find_src("測試詞"), Some(TokenSource::Custom));
    assert_eq!(find_src("𠊎"), Some(TokenSource::Custom));
    assert_eq!(find_src("！"), Some(TokenSource::Oov));
    assert_eq!(get_hakka_tokens("日頭")[0].source.as_str(), "word");

    assert_eq!(
        get_ruby_html("日頭<b>&\"'</b>"),
        "<ruby>日<rt>ngid7</rt></ruby><ruby>頭<rt>teu2</rt></ruby>&lt;b&gt;&amp;&quot;&#x27;&lt;/b&gt;"
    );
    assert_eq!(
        ToHakka::new().get_ruby_html_toneless("日頭"),
        "<ruby>日<rt>ngid</rt></ruby><ruby>頭<rt>teu</rt></ruby>"
    );
}
