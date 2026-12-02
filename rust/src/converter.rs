//! Core Standard Huiyang Hakka grapheme-to-phoneme engine.
//!
//! The converter uses forward maximum matching over a word lexicon, then
//! falls back to character readings. Simplified Chinese input is bridged to
//! the traditional forms used by the lexicons. All indexing is performed on
//! `Vec<char>`, so astral-plane Han characters such as `𠊎` (U+2028E) are
//! treated as single units.

use std::collections::HashMap;
use std::sync::{Arc, OnceLock};

use crate::ipa::{hps_to_ipa, ToneStyle};

#[derive(Debug)]
struct Tables {
    chars: Arc<HashMap<char, Vec<String>>>,
    words: Arc<HashMap<String, Vec<String>>>,
    simp_trad: Arc<HashMap<char, char>>,
}

static TABLES: OnceLock<Tables> = OnceLock::new();

fn load_char_table(source: &str) -> HashMap<char, Vec<String>> {
    let mut out: HashMap<char, Vec<String>> = HashMap::new();
    for line in source.lines() {
        let (key, values) = match line.split_once('\t') {
            Some(parts) => parts,
            None => continue,
        };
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
    }
    out
}

fn load_word_table(source: &str) -> HashMap<String, Vec<String>> {
    let mut out: HashMap<String, Vec<String>> = HashMap::new();
    for line in source.lines() {
        let (key, values) = match line.split_once('\t') {
            Some(parts) => parts,
            None => continue,
        };
        if key.is_empty() {
            continue;
        }
        let readings: Vec<String> = values
            .split('|')
            .filter(|value| !value.is_empty())
            .map(|value| value.to_string())
            .collect();
        out.insert(key.to_string(), readings);
    }
    out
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
    TABLES.get_or_init(|| Tables {
        chars: Arc::new(load_char_table(include_str!("../data/huiyang_chars.tsv"))),
        words: Arc::new(load_word_table(include_str!("../data/huiyang_words.tsv"))),
        simp_trad: Arc::new(load_simp_trad_table(include_str!(
            "../data/simp_trad.tsv"
        ))),
    })
}

/// Standard Huiyang Hakka text-to-romanization converter.
///
/// A converter owns copy-on-write views of the default character lexicon,
/// word lexicon, and simplified-to-traditional table. Cloning a converter is
/// cheap; [`ToHakka::customize`] only clones a table when it is modified.
#[derive(Clone, Debug)]
pub struct ToHakka {
    chars: Arc<HashMap<char, Vec<String>>>,
    words: Arc<HashMap<String, Vec<String>>>,
    simp_trad: Arc<HashMap<char, char>>,
    max_word_len: usize,
}

impl ToHakka {
    /// Create a converter backed by the embedded default lexicons.
    pub fn new() -> Self {
        let tables = default_tables();
        Self::from_parts(
            Arc::clone(&tables.chars),
            Arc::clone(&tables.words),
            Arc::clone(&tables.simp_trad),
        )
    }

    fn from_parts(
        chars: Arc<HashMap<char, Vec<String>>>,
        words: Arc<HashMap<String, Vec<String>>>,
        simp_trad: Arc<HashMap<char, char>>,
    ) -> Self {
        let max_word_len = words
            .keys()
            .map(|word| word.chars().count())
            .max()
            .unwrap_or(1);
        Self {
            chars,
            words,
            simp_trad,
            max_word_len,
        }
    }

    /// Return a new converter with custom word/character entries applied.
    ///
    /// Keys of one Unicode scalar value customize the character lexicon;
    /// longer keys customize the word lexicon. Passing `None` as a value
    /// removes the entry. The receiver and the process-wide default converter
    /// are never modified.
    ///
    /// If every value is `None`, the value type cannot be inferred; annotate
    /// it explicitly, for example `None::<&str>`.
    ///
    /// # Examples
    ///
    /// ```
    /// use to_hakka::ToHakka;
    ///
    /// let custom = ToHakka::new().customize([
    ///     ("唔", Some("m2")),
    ///     ("客家話", Some("hag7 ga1 fa5")),
    /// ]);
    /// assert_eq!(custom.get_hakka("唔"), "m2");
    /// assert_eq!(custom.get_hakka("客家話"), "hag7 ga1 fa5");
    /// ```
    pub fn customize<I, K, V>(&self, entries: I) -> Self
    where
        I: IntoIterator<Item = (K, Option<V>)>,
        K: AsRef<str>,
        V: AsRef<str>,
    {
        let mut chars = Arc::clone(&self.chars);
        let mut words = Arc::clone(&self.words);
        let simp_trad = Arc::clone(&self.simp_trad);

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
                    }
                    None => {
                        Arc::make_mut(&mut chars).remove(&ch);
                    }
                }
            } else {
                match value {
                    Some(value) => {
                        let reading = value.as_ref().trim().to_string();
                        Arc::make_mut(&mut words).insert(key.to_string(), vec![reading]);
                    }
                    None => {
                        Arc::make_mut(&mut words).remove(key);
                    }
                }
            }
        }

        Self::from_parts(chars, words, simp_trad)
    }

    fn to_trad_str(&self, text: &str) -> String {
        text.chars()
            .map(|ch| self.simp_trad.get(&ch).copied().unwrap_or(ch))
            .collect()
    }

    fn lookup_word_prons(&self, chunk: &str) -> Option<&[String]> {
        if let Some(hit) = self.words.get(chunk) {
            return Some(hit.as_slice());
        }
        let traditional = self.to_trad_str(chunk);
        if traditional.as_str() != chunk {
            return self
                .words
                .get(traditional.as_str())
                .map(|hit| hit.as_slice());
        }
        None
    }

    fn lookup_char_prons(&self, ch: char) -> Option<&[String]> {
        if let Some(hit) = self.chars.get(&ch) {
            return Some(hit.as_slice());
        }
        if let Some(traditional) = self.simp_trad.get(&ch).copied() {
            return self.chars.get(&traditional).map(|hit| hit.as_slice());
        }
        None
    }

    /// Convert `text` into per-character `(char, candidates)` pairs in HPS-Ext.
    ///
    /// A word match contributes one candidate per position from each word
    /// reading whose syllable count matches the word length. Character
    /// readings are appended after those word-level candidates. Unrecognized
    /// characters are returned with an empty candidate list.
    pub fn get_hakka_candidates(&self, text: &str) -> Vec<(char, Vec<String>)> {
        let text_chars: Vec<char> = text.chars().collect();
        let n = text_chars.len();
        let mut out: Vec<(char, Vec<String>)> = Vec::new();
        let mut i: usize = 0;

        while i < n {
            let mut matched_word = false;
            let upper = self.max_word_len.min(n - i);

            if upper >= 2 {
                for length in (2..=upper).rev() {
                    let chunk_chars = &text_chars[i..i + length];
                    let chunk: String = chunk_chars.iter().copied().collect();
                    let word_prons = match self.lookup_word_prons(&chunk) {
                        Some(prons) => prons,
                        None => continue,
                    };
                    let primary = match word_prons.first() {
                        Some(primary) => primary,
                        None => continue,
                    };
                    if primary.split_whitespace().count() != length {
                        continue;
                    }

                    for pos in 0..length {
                        let ch = chunk_chars[pos];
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

                        out.push((ch, cands));
                    }

                    i += length;
                    matched_word = true;
                    break;
                }
            }

            if !matched_word {
                let ch = text_chars[i];
                let cands = match self.lookup_char_prons(ch) {
                    Some(prons) => prons.to_vec(),
                    None => Vec::new(),
                };
                out.push((ch, cands));
                i += 1;
            }
        }

        out
    }

    /// Convert `text` into per-character `(char, hps_ext | None)` pairs.
    ///
    /// The first candidate from [`ToHakka::get_hakka_candidates`] is used.
    pub fn get_hakka_list(&self, text: &str) -> Vec<(char, Option<String>)> {
        self.get_hakka_candidates(text)
            .into_iter()
            .map(|(ch, cands)| (ch, cands.into_iter().next()))
            .collect()
    }

    /// Annotate `text` inline with HPS-Ext readings, for example
    /// `今(gim1)日(ngid7)`.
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

    /// Return space-separated HPS-Ext syllables for recognized characters.
    pub fn get_hakka(&self, text: &str) -> String {
        let mut parts: Vec<String> = Vec::new();
        for (_, pron) in self.get_hakka_list(text) {
            if let Some(pron) = pron {
                parts.push(pron);
            }
        }
        parts.join(" ")
    }

    /// Convert `text` into per-character `(char, ipa | None)` pairs.
    pub fn get_ipa_list(&self, text: &str, tone_style: ToneStyle) -> Vec<(char, Option<String>)> {
        self.get_hakka_list(text)
            .into_iter()
            .map(|(ch, pron)| {
                let ipa = pron.map(|pron| hps_to_ipa(pron.as_str(), tone_style));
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

/// Convert `text` into `(char, candidates)` pairs using the default converter.
pub fn get_hakka_candidates(text: &str) -> Vec<(char, Vec<String>)> {
    default_converter().get_hakka_candidates(text)
}

/// Convert `text` into `(char, hps_ext | None)` pairs using the default converter.
pub fn get_hakka_list(text: &str) -> Vec<(char, Option<String>)> {
    default_converter().get_hakka_list(text)
}

/// Annotate `text` inline with HPS-Ext readings using the default converter.
pub fn get_hakka_text(text: &str) -> String {
    default_converter().get_hakka_text(text)
}

/// Return space-separated HPS-Ext syllables using the default converter.
pub fn get_hakka(text: &str) -> String {
    default_converter().get_hakka(text)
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
///
/// This is equivalent to calling [`ToHakka::customize`] on a fresh
/// [`ToHakka::new`] instance; the process-wide default converter is unchanged.
pub fn customize<I, K, V>(entries: I) -> ToHakka
where
    I: IntoIterator<Item = (K, Option<V>)>,
    K: AsRef<str>,
    V: AsRef<str>,
{
    default_converter().customize(entries)
}
