//! Core Standard Huiyang Hakka grapheme-to-phoneme engine.
//!
//! The converter uses deterministic weighted Viterbi dynamic programming over
//! a word lexicon, then falls back to character readings with provenance
//! tracking. Simplified Chinese input is bridged to the traditional forms used
//! by the lexicons. All indexing is performed on `Vec<char>`, so astral-plane
//! Han characters such as `𠊎` (U+2028E) are treated as single units.

use std::collections::{HashMap, HashSet};
use std::sync::{Arc, OnceLock};

use crate::ipa::{apply_nl_fuzzy, hpp_to_ipa_narrow, strip_tone, ToneStyle};

const LEN_UNIT: i64 = 1000;
const DEFAULT_WORD_WEIGHT: i64 = 10;
const CUSTOM_WORD_WEIGHT: i64 = 1_000_000;

/// Provenance source of a segmented [`HakkaToken`].
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TokenSource {
    /// Multi-character word matched from the built-in lexicon.
    Word,
    /// Single character matched from attested character readings.
    Char,
    /// Single character borrowed from Traditional variant table.
    Variant,
    /// Single character predicted from Middle Chinese (`Hakka-TshetUinh`).
    Predicted,
    /// Entry supplied via [`ToHakka::customize`].
    Custom,
    /// Unrecognized character (punctuation, ASCII, or missing Hanzi).
    Oov,
}

impl TokenSource {
    /// Return the lowercase string tag shared across Python, JS, and Rust.
    pub fn as_str(&self) -> &'static str {
        match self {
            TokenSource::Word => "word",
            TokenSource::Char => "char",
            TokenSource::Variant => "variant",
            TokenSource::Predicted => "predicted",
            TokenSource::Custom => "custom",
            TokenSource::Oov => "oov",
        }
    }
}

/// One segmented token emitted by [`ToHakka::get_hakka_tokens`].
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HakkaToken {
    /// Exact input substring for this token.
    pub text: String,
    /// Candidate H++ readings (empty for [`TokenSource::Oov`]).
    pub prons: Vec<String>,
    /// Provenance source.
    pub source: TokenSource,
}

#[derive(Debug)]
struct Tables {
    chars: Arc<HashMap<char, Vec<String>>>,
    words: Arc<HashMap<String, Vec<String>>>,
    word_weights: Arc<HashMap<String, i64>>,
    simp_trad: Arc<HashMap<char, char>>,
    variant_chars: Arc<HashSet<char>>,
    predicted_chars: Arc<HashSet<char>>,
}

static TABLES: OnceLock<Tables> = OnceLock::new();

fn escape_html(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    for ch in text.chars() {
        match ch {
            '&' => out.push_str("&amp;"),
            '<' => out.push_str("&lt;"),
            '>' => out.push_str("&gt;"),
            '"' => out.push_str("&quot;"),
            '\'' => out.push_str("&#x27;"),
            other => out.push(other),
        }
    }
    out
}

fn dedup_nl_fuzzy(prons: &[String]) -> Vec<String> {
    let mut out: Vec<String> = Vec::with_capacity(prons.len());
    for pron in prons {
        let mapped = pron
            .split_whitespace()
            .map(apply_nl_fuzzy)
            .collect::<Vec<String>>()
            .join(" ");
        if !out.iter().any(|existing| existing == &mapped) {
            out.push(mapped);
        }
    }
    out
}

struct CharTableData {
    chars: HashMap<char, Vec<String>>,
    variant_chars: HashSet<char>,
    predicted_chars: HashSet<char>,
}

struct Segmentation<'a> {
    next_end: Vec<usize>,
    matched: Vec<Option<(&'a [String], TokenSource)>>,
}

fn load_char_table(source: &str) -> CharTableData {
    let mut out: HashMap<char, Vec<String>> = HashMap::new();
    let mut variant_chars: HashSet<char> = HashSet::new();
    let mut predicted_chars: HashSet<char> = HashSet::new();
    for line in source.lines() {
        let mut parts = line.split('\t');
        let key = match parts.next() {
            Some(k) if !k.is_empty() => k,
            _ => continue,
        };
        let values = match parts.next() {
            Some(v) => v,
            None => continue,
        };
        let tag = parts.next().unwrap_or("");
        let mut key_chars = key.chars();
        let ch = match key_chars.next() {
            Some(ch) => ch,
            None => continue,
        };
        if key_chars.next().is_some() {
            continue;
        }
        let readings: Vec<String> = values
            .split('|')
            .filter(|value| !value.is_empty())
            .map(|value| value.to_string())
            .collect();
        out.insert(ch, readings);
        if tag == "v" {
            variant_chars.insert(ch);
        } else if tag == "p" {
            predicted_chars.insert(ch);
        }
    }
    CharTableData {
        chars: out,
        variant_chars,
        predicted_chars,
    }
}

fn expand_default_pron(
    word: &str,
    chars: &HashMap<char, Vec<String>>,
    simp_trad: &HashMap<char, char>,
) -> Option<String> {
    let mut syllables: Vec<&str> = Vec::new();
    for ch in word.chars() {
        let readings = match chars.get(&ch) {
            Some(hit) => hit,
            None => simp_trad.get(&ch).copied().and_then(|t| chars.get(&t))?,
        };
        let first = readings.first()?;
        syllables.push(first.as_str());
    }
    Some(syllables.join(" "))
}

fn load_word_table(
    source: &str,
    chars: &HashMap<char, Vec<String>>,
    simp_trad: &HashMap<char, char>,
) -> (HashMap<String, Vec<String>>, HashMap<String, i64>) {
    let mut words: HashMap<String, Vec<String>> = HashMap::new();
    let mut weights: HashMap<String, i64> = HashMap::new();
    for line in source.lines() {
        let (key, rest) = match line.split_once('\t') {
            Some(parts) => parts,
            None => continue,
        };
        if key.is_empty() {
            continue;
        }
        let (raw_prons, weight) = match rest.split_once('\t') {
            Some((prons_part, wt_part)) => {
                let wt = wt_part.parse::<i64>().unwrap_or(DEFAULT_WORD_WEIGHT);
                (prons_part, wt)
            }
            None => (rest, DEFAULT_WORD_WEIGHT),
        };
        let readings: Vec<String> = if raw_prons.is_empty() {
            match expand_default_pron(key, chars, simp_trad) {
                Some(expanded) => vec![expanded],
                None => continue,
            }
        } else {
            raw_prons
                .split('|')
                .filter(|value| !value.is_empty())
                .map(|value| value.to_string())
                .collect()
        };
        if !readings.is_empty() {
            words.insert(key.to_string(), readings);
            weights.insert(key.to_string(), weight);
        }
    }
    (words, weights)
}

fn load_simp_trad_table(source: &str) -> HashMap<char, char> {
    let mut out: HashMap<char, char> = HashMap::new();
    for line in source.lines() {
        let (simplified, traditional) = match line.split_once('\t') {
            Some(parts) => parts,
            None => continue,
        };
        let mut simplified_chars = simplified.chars();
        let mut traditional_chars = traditional.chars();
        let simplified_ch = match simplified_chars.next() {
            Some(ch) => ch,
            None => continue,
        };
        let traditional_ch = match traditional_chars.next() {
            Some(ch) => ch,
            None => continue,
        };
        if simplified_chars.next().is_none() && traditional_chars.next().is_none() {
            out.insert(simplified_ch, traditional_ch);
        }
    }
    out
}

fn default_tables() -> &'static Tables {
    TABLES.get_or_init(|| {
        let char_data = load_char_table(include_str!("../data/huiyang_chars.tsv"));
        let simp_trad = load_simp_trad_table(include_str!("../data/simp_trad.tsv"));
        let (words, word_weights) = load_word_table(
            include_str!("../data/huiyang_words.tsv"),
            &char_data.chars,
            &simp_trad,
        );
        Tables {
            chars: Arc::new(char_data.chars),
            words: Arc::new(words),
            word_weights: Arc::new(word_weights),
            simp_trad: Arc::new(simp_trad),
            variant_chars: Arc::new(char_data.variant_chars),
            predicted_chars: Arc::new(char_data.predicted_chars),
        }
    })
}

/// Standard Huiyang Hakka text-to-romanization converter.
///
/// A converter owns copy-on-write views of the default character lexicon,
/// word lexicon, word weights, provenance sets, and simplified-to-traditional
/// table. Cloning a converter is cheap; [`ToHakka::customize`] only clones a
/// table when it is modified.
#[derive(Clone, Debug)]
pub struct ToHakka {
    chars: Arc<HashMap<char, Vec<String>>>,
    words: Arc<HashMap<String, Vec<String>>>,
    word_weights: Arc<HashMap<String, i64>>,
    simp_trad: Arc<HashMap<char, char>>,
    variant_chars: Arc<HashSet<char>>,
    predicted_chars: Arc<HashSet<char>>,
    custom_chars: Arc<HashSet<char>>,
    custom_words: Arc<HashSet<String>>,
    nl_fuzzy: bool,
    narrow_ipa: bool,
    max_word_len: usize,
}

impl ToHakka {
    /// Create a converter backed by the embedded default lexicons.
    pub fn new() -> Self {
        let tables = default_tables();
        Self::from_parts(
            Arc::clone(&tables.chars),
            Arc::clone(&tables.words),
            Arc::clone(&tables.word_weights),
            Arc::clone(&tables.simp_trad),
            Arc::clone(&tables.variant_chars),
            Arc::clone(&tables.predicted_chars),
            Arc::new(HashSet::new()),
            Arc::new(HashSet::new()),
            false,
            false,
        )
    }

    #[allow(clippy::too_many_arguments)]
    fn from_parts(
        chars: Arc<HashMap<char, Vec<String>>>,
        words: Arc<HashMap<String, Vec<String>>>,
        word_weights: Arc<HashMap<String, i64>>,
        simp_trad: Arc<HashMap<char, char>>,
        variant_chars: Arc<HashSet<char>>,
        predicted_chars: Arc<HashSet<char>>,
        custom_chars: Arc<HashSet<char>>,
        custom_words: Arc<HashSet<String>>,
        nl_fuzzy: bool,
        narrow_ipa: bool,
    ) -> Self {
        let max_word_len = words
            .keys()
            .map(|word| word.chars().count())
            .max()
            .unwrap_or(1);
        Self {
            chars,
            words,
            word_weights,
            simp_trad,
            variant_chars,
            predicted_chars,
            custom_chars,
            custom_words,
            nl_fuzzy,
            narrow_ipa,
            max_word_len,
        }
    }

    /// Return a new converter with one-way `n- -> l-` folding enabled or disabled.
    pub fn with_nl_fuzzy(&self, enabled: bool) -> Self {
        let mut next = self.clone();
        next.nl_fuzzy = enabled;
        next
    }

    /// Return a new converter with narrow IPA output enabled or disabled.
    pub fn with_narrow_ipa(&self, enabled: bool) -> Self {
        let mut next = self.clone();
        next.narrow_ipa = enabled;
        next
    }

    /// Return a new converter with custom word/character entries applied.
    pub fn customize<I, K, V>(&self, entries: I) -> Self
    where
        I: IntoIterator<Item = (K, Option<V>)>,
        K: AsRef<str>,
        V: AsRef<str>,
    {
        let mut chars = Arc::clone(&self.chars);
        let mut words = Arc::clone(&self.words);
        let mut word_weights = Arc::clone(&self.word_weights);
        let mut custom_chars = Arc::clone(&self.custom_chars);
        let mut custom_words = Arc::clone(&self.custom_words);
        let simp_trad = Arc::clone(&self.simp_trad);
        let variant_chars = Arc::clone(&self.variant_chars);
        let predicted_chars = Arc::clone(&self.predicted_chars);

        for (key, value) in entries {
            let key = key.as_ref();
            if key.is_empty() {
                continue;
            }

            if key.chars().count() == 1 {
                let ch = match key.chars().next() {
                    Some(ch) => ch,
                    None => continue,
                };
                match value {
                    Some(value) => {
                        let reading = value.as_ref().trim().to_string();
                        Arc::make_mut(&mut chars).insert(ch, vec![reading]);
                        Arc::make_mut(&mut custom_chars).insert(ch);
                    }
                    None => {
                        Arc::make_mut(&mut chars).remove(&ch);
                        Arc::make_mut(&mut custom_chars).remove(&ch);
                    }
                }
            } else {
                match value {
                    Some(value) => {
                        let reading = value.as_ref().trim().to_string();
                        Arc::make_mut(&mut words).insert(key.to_string(), vec![reading]);
                        Arc::make_mut(&mut word_weights)
                            .insert(key.to_string(), CUSTOM_WORD_WEIGHT);
                        Arc::make_mut(&mut custom_words).insert(key.to_string());
                    }
                    None => {
                        Arc::make_mut(&mut words).remove(key);
                        Arc::make_mut(&mut word_weights).remove(key);
                        Arc::make_mut(&mut custom_words).remove(key);
                    }
                }
            }
        }

        Self::from_parts(
            chars,
            words,
            word_weights,
            simp_trad,
            variant_chars,
            predicted_chars,
            custom_chars,
            custom_words,
            self.nl_fuzzy,
            self.narrow_ipa,
        )
    }

    fn to_trad_str(&self, text: &str) -> String {
        text.chars()
            .map(|ch| self.simp_trad.get(&ch).copied().unwrap_or(ch))
            .collect()
    }

    fn lookup_word_entry(&self, chunk: &str) -> Option<(&[String], i64, TokenSource)> {
        if let Some(hit) = self.words.get(chunk) {
            let weight = self
                .word_weights
                .get(chunk)
                .copied()
                .unwrap_or(DEFAULT_WORD_WEIGHT);
            let source = if self.custom_words.contains(chunk) {
                TokenSource::Custom
            } else {
                TokenSource::Word
            };
            return Some((hit.as_slice(), weight, source));
        }
        let traditional = self.to_trad_str(chunk);
        if traditional.as_str() != chunk {
            if let Some(hit) = self.words.get(traditional.as_str()) {
                let weight = self
                    .word_weights
                    .get(traditional.as_str())
                    .copied()
                    .unwrap_or(DEFAULT_WORD_WEIGHT);
                let source = if self.custom_words.contains(traditional.as_str()) {
                    TokenSource::Custom
                } else {
                    TokenSource::Word
                };
                return Some((hit.as_slice(), weight, source));
            }
        }
        None
    }

    fn char_source(&self, resolved: char) -> TokenSource {
        if self.custom_chars.contains(&resolved) {
            TokenSource::Custom
        } else if self.variant_chars.contains(&resolved) {
            TokenSource::Variant
        } else if self.predicted_chars.contains(&resolved) {
            TokenSource::Predicted
        } else {
            TokenSource::Char
        }
    }

    fn lookup_char_with_source(&self, ch: char) -> (Option<&[String]>, TokenSource) {
        if let Some(hit) = self.chars.get(&ch) {
            return (Some(hit.as_slice()), self.char_source(ch));
        }
        if let Some(traditional) = self.simp_trad.get(&ch).copied() {
            if let Some(hit) = self.chars.get(&traditional) {
                return (Some(hit.as_slice()), self.char_source(traditional));
            }
        }
        (None, TokenSource::Oov)
    }

    fn lookup_char_prons(&self, ch: char) -> Option<&[String]> {
        self.lookup_char_with_source(ch).0
    }

    fn segment_viterbi(&self, text_chars: &[char]) -> Segmentation<'_> {
        let n = text_chars.len();
        let mut dp: Vec<i64> = vec![0; n + 1];
        let mut next_end: Vec<usize> = (1..=n + 1).collect();
        next_end[n] = n;
        let mut matched: Vec<Option<(&[String], TokenSource)>> = vec![None; n];

        for i in (0..n).rev() {
            let mut best_score: i64 = -1;
            let mut best_end: usize = i + 1;
            let mut best_match: Option<(&[String], TokenSource)> = None;
            let upper = self.max_word_len.min(n - i);

            if upper >= 2 {
                for length in (2..=upper).rev() {
                    let chunk: String = text_chars[i..i + length].iter().copied().collect();
                    let (word_prons, weight, source) = match self.lookup_word_entry(&chunk) {
                        Some(entry) => entry,
                        None => continue,
                    };
                    let primary = match word_prons.first() {
                        Some(primary) => primary,
                        None => continue,
                    };
                    if primary.split_whitespace().count() != length {
                        continue;
                    }
                    let cand = (length as i64 - 1) * LEN_UNIT + weight + dp[i + length];
                    if cand > best_score {
                        best_score = cand;
                        best_end = i + length;
                        best_match = Some((word_prons, source));
                    }
                }
            }

            if dp[i + 1] > best_score {
                best_score = dp[i + 1];
                best_end = i + 1;
                best_match = None;
            }

            dp[i] = best_score;
            next_end[i] = best_end;
            matched[i] = best_match;
        }

        Segmentation { next_end, matched }
    }

    /// Segment `text` into word/character tokens with provenance source.
    pub fn get_hakka_tokens(&self, text: &str) -> Vec<HakkaToken> {
        let text_chars: Vec<char> = text.chars().collect();
        let n = text_chars.len();
        if n == 0 {
            return Vec::new();
        }
        let seg = self.segment_viterbi(&text_chars);
        let mut out: Vec<HakkaToken> = Vec::new();
        let mut i: usize = 0;

        while i < n {
            let end = seg.next_end[i];
            if let Some((word_prons, source)) = seg.matched[i] {
                let tok_text: String = text_chars[i..end].iter().copied().collect();
                let prons = if self.nl_fuzzy {
                    dedup_nl_fuzzy(word_prons)
                } else {
                    word_prons.to_vec()
                };
                out.push(HakkaToken {
                    text: tok_text,
                    prons,
                    source,
                });
            } else {
                let ch = text_chars[i];
                let (char_prons, source) = self.lookup_char_with_source(ch);
                let prons = match char_prons {
                    Some(ps) if self.nl_fuzzy => dedup_nl_fuzzy(ps),
                    Some(ps) => ps.to_vec(),
                    None => Vec::new(),
                };
                out.push(HakkaToken {
                    text: ch.to_string(),
                    prons,
                    source,
                });
            }
            i = end;
        }

        out
    }

    /// Convert `text` into per-character `(char, candidates)` pairs in H++.
    pub fn get_hakka_candidates(&self, text: &str) -> Vec<(char, Vec<String>)> {
        let text_chars: Vec<char> = text.chars().collect();
        let n = text_chars.len();
        if n == 0 {
            return Vec::new();
        }
        let seg = self.segment_viterbi(&text_chars);
        let mut out: Vec<(char, Vec<String>)> = Vec::with_capacity(n);
        let mut i: usize = 0;

        while i < n {
            let end = seg.next_end[i];
            if let Some((word_prons, _)) = seg.matched[i] {
                let length = end - i;
                for (pos, &ch) in text_chars[i..end].iter().enumerate() {
                    let mut cands: Vec<String> = Vec::new();
                    for word_pron in word_prons {
                        let syllables: Vec<&str> = word_pron.split_whitespace().collect();
                        if syllables.len() == length
                            && !cands.iter().any(|cand| cand.as_str() == syllables[pos])
                        {
                            cands.push(syllables[pos].to_string());
                        }
                    }

                    if let Some(char_prons) = self.lookup_char_prons(ch) {
                        for char_pron in char_prons {
                            if !cands
                                .iter()
                                .any(|cand| cand.as_str() == char_pron.as_str())
                            {
                                cands.push(char_pron.clone());
                            }
                        }
                    }

                    let final_cands = if self.nl_fuzzy {
                        dedup_nl_fuzzy(&cands)
                    } else {
                        cands
                    };
                    out.push((ch, final_cands));
                }
            } else {
                let ch = text_chars[i];
                let cands = match self.lookup_char_prons(ch) {
                    Some(prons) if self.nl_fuzzy => dedup_nl_fuzzy(prons),
                    Some(prons) => prons.to_vec(),
                    None => Vec::new(),
                };
                out.push((ch, cands));
            }
            i = end;
        }

        out
    }

    /// Convert `text` into per-character `(char, hpp | None)` pairs.
    pub fn get_hakka_list(&self, text: &str) -> Vec<(char, Option<String>)> {
        self.get_hakka_candidates(text)
            .into_iter()
            .map(|(ch, cands)| (ch, cands.into_iter().next()))
            .collect()
    }

    /// Annotate `text` inline with H++ readings, for example `今(gim1)日(ngid7)`.
    pub fn get_hakka_text(&self, text: &str) -> String {
        let mut out = String::new();
        for (ch, pron) in self.get_hakka_list(text) {
            out.push(ch);
            if let Some(pron) = pron {
                out.push('(');
                out.push_str(&pron);
                out.push(')');
            }
        }
        out
    }

    /// Return space-separated H++ syllables for recognized characters.
    pub fn get_hakka(&self, text: &str) -> String {
        let mut parts: Vec<String> = Vec::new();
        for (_, pron) in self.get_hakka_list(text) {
            if let Some(pron) = pron {
                parts.push(pron);
            }
        }
        parts.join(" ")
    }

    /// Render `text` as HTML `<ruby>` annotations with HTML escaping.
    pub fn get_ruby_html(&self, text: &str) -> String {
        self.render_ruby(text, false)
    }

    /// Render `text` as HTML `<ruby>` annotations with tone digits stripped.
    pub fn get_ruby_html_toneless(&self, text: &str) -> String {
        self.render_ruby(text, true)
    }

    fn render_ruby(&self, text: &str, toneless: bool) -> String {
        let mut out = String::new();
        for (ch, pron) in self.get_hakka_list(text) {
            let mut ch_buf = [0u8; 4];
            let esc_ch = escape_html(ch.encode_utf8(&mut ch_buf));
            if let Some(pron) = pron {
                let rt = if toneless {
                    strip_tone(pron.as_str())
                } else {
                    pron.as_str()
                };
                out.push_str("<ruby>");
                out.push_str(&esc_ch);
                out.push_str("<rt>");
                out.push_str(&escape_html(rt));
                out.push_str("</rt></ruby>");
            } else {
                out.push_str(&esc_ch);
            }
        }
        out
    }

    /// Convert `text` into per-character `(char, ipa | None)` pairs.
    pub fn get_ipa_list(&self, text: &str, tone_style: ToneStyle) -> Vec<(char, Option<String>)> {
        self.get_hakka_list(text)
            .into_iter()
            .map(|(ch, pron)| {
                let ipa =
                    pron.map(|pron| hpp_to_ipa_narrow(pron.as_str(), tone_style, self.narrow_ipa));
                (ch, ipa)
            })
            .collect()
    }

    /// Annotate `text` inline with IPA readings, for example `今[kim1]`.
    pub fn get_ipa_text(&self, text: &str, tone_style: ToneStyle) -> String {
        let mut out = String::new();
        for (ch, pron) in self.get_ipa_list(text, tone_style) {
            out.push(ch);
            if let Some(pron) = pron {
                out.push('[');
                out.push_str(&pron);
                out.push(']');
            }
        }
        out
    }

    /// Return space-separated IPA syllables for recognized characters.
    pub fn get_ipa(&self, text: &str, tone_style: ToneStyle) -> String {
        let mut parts: Vec<String> = Vec::new();
        for (_, pron) in self.get_ipa_list(text, tone_style) {
            if let Some(pron) = pron {
                parts.push(pron);
            }
        }
        parts.join(" ")
    }
}

impl Default for ToHakka {
    fn default() -> Self {
        Self::new()
    }
}

static DEFAULT_CONVERTER: OnceLock<ToHakka> = OnceLock::new();

fn default_converter() -> &'static ToHakka {
    DEFAULT_CONVERTER.get_or_init(ToHakka::new)
}

/// Segment `text` into tokens with provenance source using the default converter.
pub fn get_hakka_tokens(text: &str) -> Vec<HakkaToken> {
    default_converter().get_hakka_tokens(text)
}

/// Convert `text` into `(char, candidates)` pairs using the default converter.
pub fn get_hakka_candidates(text: &str) -> Vec<(char, Vec<String>)> {
    default_converter().get_hakka_candidates(text)
}

/// Convert `text` into `(char, hpp | None)` pairs using the default converter.
pub fn get_hakka_list(text: &str) -> Vec<(char, Option<String>)> {
    default_converter().get_hakka_list(text)
}

/// Annotate `text` inline with H++ readings using the default converter.
pub fn get_hakka_text(text: &str) -> String {
    default_converter().get_hakka_text(text)
}

/// Return space-separated H++ syllables using the default converter.
pub fn get_hakka(text: &str) -> String {
    default_converter().get_hakka(text)
}

/// Render `text` as HTML `<ruby>` annotations using the default converter.
pub fn get_ruby_html(text: &str) -> String {
    default_converter().get_ruby_html(text)
}

/// Convert `text` into `(char, ipa | None)` pairs using the default converter.
pub fn get_ipa_list(text: &str, tone_style: ToneStyle) -> Vec<(char, Option<String>)> {
    default_converter().get_ipa_list(text, tone_style)
}

/// Annotate `text` inline with IPA readings using the default converter.
pub fn get_ipa_text(text: &str, tone_style: ToneStyle) -> String {
    default_converter().get_ipa_text(text, tone_style)
}

/// Return space-separated IPA syllables using the default converter.
pub fn get_ipa(text: &str, tone_style: ToneStyle) -> String {
    default_converter().get_ipa(text, tone_style)
}

/// Return a customized converter derived from the default converter.
pub fn customize<I, K, V>(entries: I) -> ToHakka
where
    I: IntoIterator<Item = (K, Option<V>)>,
    K: AsRef<str>,
    V: AsRef<str>,
{
    default_converter().customize(entries)
}
