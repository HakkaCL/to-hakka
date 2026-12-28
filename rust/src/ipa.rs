//! H++ to IPA conversion and syllable helpers for Standard Huiyang Hakka.
//!
//! H++ syllables are made of an optional onset (including glottal `'`),
//! a nucleus (with optional `-nn` nasalization), an optional coda, and an
//! optional tone/sandhi suffix (`1`, `1*`, `1*2`, `01`, `53`).

/// How a H++ tone suffix should be rendered in IPA.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum ToneStyle {
    /// Keep the tone class digit(s), for example `tʰien1`.
    #[default]
    Class,
    /// Use the five-level tone value with superscript digits,
    /// for example `tʰien⁴⁴`.
    Value,
    /// Use the five-level tone value with Chao tone letters,
    /// for example `tʰien˦˦`.
    Chao,
}

/// Return the Standard Huiyang five-level tone value for a tone class.
///
/// The six tone classes of Standard Huiyang Hakka map as follows:
/// `1 -> 44`, `2 -> 11`, `3 -> 31`, `5 -> 53`, `7 -> 1`, and `8 -> 5`.
/// Any other string, including `"4"` and `"6"`, returns `None`.
pub fn huiyang_tone_value(tone: &str) -> Option<&'static str> {
    match tone {
        "1" => Some("44"),
        "2" => Some("11"),
        "3" => Some("31"),
        "5" => Some("53"),
        "7" => Some("1"),
        "8" => Some("5"),
        _ => None,
    }
}

const ONSETS: &[(&str, &str)] = &[
    ("'", "ʔ"),
    ("ng", "ŋ"),
    ("b", "p"),
    ("p", "pʰ"),
    ("m", "m"),
    ("f", "f"),
    ("v", "v"),
    ("d", "t"),
    ("t", "tʰ"),
    ("n", "n"),
    ("l", "l"),
    ("g", "k"),
    ("k", "kʰ"),
    ("h", "h"),
    ("z", "ts"),
    ("c", "tsʰ"),
    ("s", "s"),
];

const CODAS: &[(&str, &str)] = &[
    ("ng", "ŋ"),
    ("m", "m"),
    ("n", "n"),
    ("b", "p"),
    ("d", "t"),
    ("g", "k"),
];

fn palatalize_onset(onset: &str) -> Option<&'static str> {
    match onset {
        "g" => Some("c"),
        "k" => Some("cʰ"),
        "h" => Some("ç"),
        "ng" => Some("ɲ"),
        _ => None,
    }
}

fn syllabic_ipa(base: &str) -> Option<&'static str> {
    match base {
        "m" => Some("m̩"),
        "n" => Some("n̩"),
        "ng" => Some("ŋ̍"),
        _ => None,
    }
}

fn split_hpp_tone(s: &str) -> (&str, &str) {
    let bytes = s.as_bytes();
    let mut end = bytes.len();
    while end > 0 && bytes[end - 1].is_ascii_digit() {
        end -= 1;
    }
    if end > 0 && bytes[end - 1] == b'*' {
        let mut start = end - 1;
        let has_leading_digits = start > 0 && bytes[start - 1].is_ascii_digit();
        while start > 0 && bytes[start - 1].is_ascii_digit() {
            start -= 1;
        }
        if has_leading_digits {
            return (&s[..start], &s[start..]);
        }
    }
    if end < bytes.len() {
        return (&s[..end], &s[end..]);
    }
    (s, "")
}

fn resolve_tone_value(tone: &str) -> Option<&str> {
    if let Some((base_t, target_t)) = tone.split_once('*') {
        let chosen = if target_t.is_empty() {
            base_t
        } else {
            target_t
        };
        return resolve_tone_value(chosen);
    }
    if let Some(mapped) = huiyang_tone_value(tone) {
        return Some(mapped);
    }
    if tone.len() >= 2 && tone.bytes().all(|b| (b'1'..=b'5').contains(&b)) {
        return Some(tone);
    }
    None
}

fn superscript_digit(c: char) -> char {
    match c {
        '0' => '⁰',
        '1' => '¹',
        '2' => '²',
        '3' => '³',
        '4' => '⁴',
        '5' => '⁵',
        '6' => '⁶',
        '7' => '⁷',
        '8' => '⁸',
        '9' => '⁹',
        _ => c,
    }
}

fn chao_digit(c: char) -> char {
    match c {
        '1' => '˩',
        '2' => '˨',
        '3' => '˧',
        '4' => '˦',
        '5' => '˥',
        _ => c,
    }
}

/// Remove trailing H++ tone/sandhi digits from a syllable.
pub fn strip_tone(syllable: &str) -> &str {
    let s = syllable.trim();
    if s.is_empty() {
        return "";
    }
    let (base, _) = split_hpp_tone(s);
    if base.is_empty() {
        s
    } else {
        base
    }
}

/// Fold leading `n-` (excluding `ng-` and syllabic `n`) to `l-`.
pub fn apply_nl_fuzzy(syllable: &str) -> String {
    let s = syllable.trim();
    if s.is_empty() {
        return String::new();
    }
    let (base, tone) = split_hpp_tone(s);
    if base.starts_with('n') && !base.starts_with("ng") && base != "n" {
        return format!("l{}{tone}", &base[1..]);
    }
    s.to_string()
}

/// Convert one Standard Huiyang H++ syllable to broad IPA.
///
/// The input may contain surrounding whitespace. A trailing ASCII tone/sandhi
/// suffix is optional and is rendered according to `tone_style`.
///
/// # Examples
///
/// ```
/// use to_hakka::{hpp_to_ipa, ToneStyle};
///
/// assert_eq!(hpp_to_ipa("tien1", ToneStyle::Class), "tʰien1");
/// assert_eq!(hpp_to_ipa("tien1", ToneStyle::Value), "tʰien⁴⁴");
/// assert_eq!(hpp_to_ipa("tien1", ToneStyle::Chao), "tʰien˦˦");
/// assert_eq!(hpp_to_ipa("m1", ToneStyle::Value), "m̩⁴⁴");
/// ```
pub fn hpp_to_ipa(syllable: &str, tone_style: ToneStyle) -> String {
    hpp_to_ipa_narrow(syllable, tone_style, false)
}

/// Convert one Standard Huiyang H++ syllable to broad or narrow IPA.
///
/// When `narrow` is `true`, checked stop codas (`b/d/g`) are marked unreleased
/// (`p̚/t̚/k̚`) and velars (`g/k/h/ng`) palatalize before `i` (`c/cʰ/ç/ɲ`).
pub fn hpp_to_ipa_narrow(syllable: &str, tone_style: ToneStyle, narrow: bool) -> String {
    let s = syllable.trim();
    if s.is_empty() {
        return String::new();
    }

    let (base, tone) = split_hpp_tone(s);
    if base.is_empty() {
        return s.to_string();
    }

    let seg = if let Some(sc) = syllabic_ipa(base) {
        sc.to_string()
    } else if let Some(stem) = base.strip_suffix('h').and_then(syllabic_ipa) {
        format!("{stem}ʔ")
    } else {
        let mut hpp_onset = "";
        let mut ipa_onset = "";
        let mut rest = base;
        for &(cand_onset, cand_ipa) in ONSETS {
            if let Some(after_onset) = rest.strip_prefix(cand_onset) {
                if !after_onset.is_empty() && after_onset != "h" {
                    hpp_onset = cand_onset;
                    ipa_onset = cand_ipa;
                    rest = after_onset;
                    break;
                }
            }
        }

        let mut hpp_coda = "";
        let mut ipa_coda = String::new();
        if rest.len() > 1 {
            if let Some(before_h) = rest.strip_suffix('h') {
                hpp_coda = "h";
                ipa_coda.push('ʔ');
                rest = before_h;
            }
        }

        let mut nasalized = false;
        if rest.len() > 2 {
            if let Some(before_nn) = rest.strip_suffix("nn") {
                nasalized = true;
                rest = before_nn;
            }
        }

        if hpp_coda.is_empty() {
            for &(cand_coda, cand_ipa) in CODAS {
                if let Some(before_coda) = rest.strip_suffix(cand_coda) {
                    if !before_coda.is_empty() {
                        hpp_coda = cand_coda;
                        ipa_coda.push_str(cand_ipa);
                        rest = before_coda;
                        break;
                    }
                }
            }
        }

        if narrow {
            if rest.starts_with('i') && !rest.starts_with("ii") {
                if let Some(pal) = palatalize_onset(hpp_onset) {
                    ipa_onset = pal;
                }
            }
            if matches!(hpp_coda, "b" | "d" | "g") {
                ipa_coda.push('\u{031a}');
            }
        }

        let mut nucleus = rest.replace("ii", "ɿ");
        if nasalized {
            nucleus.push('\u{0303}');
        }
        format!("{ipa_onset}{nucleus}{ipa_coda}")
    };

    if tone.is_empty() {
        return seg;
    }

    if tone_style == ToneStyle::Class {
        return format!("{seg}{tone}");
    }

    let tone_value = match resolve_tone_value(tone) {
        Some(value) => value,
        None => return format!("{seg}{tone}"),
    };

    let rendered = if tone_style == ToneStyle::Value {
        tone_value.chars().map(superscript_digit).collect::<String>()
    } else {
        tone_value.chars().map(chao_digit).collect::<String>()
    };

    let mut out = seg;
    out.push_str(&rendered);
    out
}
