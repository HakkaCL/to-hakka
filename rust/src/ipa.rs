//! H++ to IPA conversion for Standard Huiyang Hakka.
//!
//! H++ syllables are made of an optional onset, a nucleus, an optional
//! coda, and an optional tone digit. The IPA output keeps the tone digit in
//! [`ToneStyle::Class`], expands it to a five-level contour in
//! [`ToneStyle::Value`], or renders that contour with Chao letters in
//! [`ToneStyle::Chao`].

/// How a H++ tone digit should be rendered in IPA.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum ToneStyle {
    /// Keep the tone class digit, for example `tʰien1`.
    #[default]
    Class,
    /// Use the Huiyang five-level tone value with superscript digits,
    /// for example `tʰien⁴⁴`.
    Value,
    /// Use the Huiyang five-level tone value with Chao tone letters,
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
    ("h", "ʔ"),
];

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

/// Convert one Standard Huiyang H++ syllable to IPA.
///
/// The input may contain surrounding whitespace. A trailing ASCII tone digit
/// is optional and is rendered according to `tone_style`.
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
    let s = syllable.trim();
    if s.is_empty() {
        return String::new();
    }

    let mut base = s;
    let mut tone: Option<&str> = None;
    if let Some(last) = s.chars().next_back() {
        if last.is_ascii_digit() {
            let start = s.len() - last.len_utf8();
            tone = Some(&s[start..]);
            base = &s[..start];
        }
    }

    let seg = if base == "m" {
        "m̩".to_string()
    } else if base == "n" {
        "n̩".to_string()
    } else if base == "ng" {
        "ŋ̍".to_string()
    } else {
        let mut onset_ipa = "";
        let mut rest = base;
        for &(hpp_onset, ipa_onset) in ONSETS {
            if let Some(after_onset) = rest.strip_prefix(hpp_onset) {
                onset_ipa = ipa_onset;
                rest = after_onset;
                break;
            }
        }

        let mut coda_ipa = "";
        for &(hpp_coda, ipa_coda) in CODAS {
            if let Some(before_coda) = rest.strip_suffix(hpp_coda) {
                if !before_coda.is_empty() {
                    coda_ipa = ipa_coda;
                    rest = before_coda;
                    break;
                }
            }
        }

        let nucleus = rest.replace("ii", "ɿ");
        format!("{onset_ipa}{nucleus}{coda_ipa}")
    };

    let tone = match tone {
        Some(tone) => tone,
        None => return seg,
    };

    if tone_style == ToneStyle::Class {
        return format!("{seg}{tone}");
    }

    let tone_value = match huiyang_tone_value(tone) {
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

/// Backward-compatible alias for [`hpp_to_ipa`].
pub fn hps_to_ipa(syllable: &str, tone_style: ToneStyle) -> String {
    hpp_to_ipa(syllable, tone_style)
}
