//! Standardized Chinese-to-Hakka romanization for Standard Huiyang Hakka.
//!
//! `to-hakka` converts Han text to H++ romanization or IPA. It accepts
//! both traditional and simplified Chinese, applies forward maximum matching
//! over an embedded word lexicon to disambiguate polyphonic characters, and
//! exposes per-character candidates for downstream processing.
//!
//! The crate is written for Rust 2021 with no third-party runtime
//! dependencies. The three lexicons are compiled into the binary and parsed
//! lazily on first use.
//!
//! # Example
//!
//! ```
//! use to_hakka::{get_hakka, get_ipa, ToneStyle};
//!
//! assert_eq!(get_hakka("𠊎係客家人"), "ngai2 he5 hag7 ga1 ngin2");
//! assert_eq!(get_ipa("天人", ToneStyle::Class), "tʰien1 ŋin2");
//! assert_eq!(get_ipa("天人", ToneStyle::Value), "tʰien⁴⁴ ŋin¹¹");
//! assert_eq!(get_ipa("天人", ToneStyle::Chao), "tʰien˦˦ ŋin˩˩");
//! ```

#![forbid(unsafe_code)]

pub mod converter;
pub mod ipa;

pub use converter::{
    customize, get_hakka, get_hakka_candidates, get_hakka_list, get_hakka_text, get_ipa,
    get_ipa_list, get_ipa_text, ToHakka,
};
pub use ipa::{hpp_to_ipa, hps_to_ipa, huiyang_tone_value, ToneStyle};

/// The version of this crate, taken from `Cargo.toml`.
pub const VERSION: &str = env!("CARGO_PKG_VERSION");
