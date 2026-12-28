# to-hakka

Standardized Chinese-to-Hakka romanization for **Standard Huiyang Hakka**, written in Rust 2021 (MSRV 1.70) with **zero third-party runtime dependencies**.

The crate converts traditional or simplified Han text to:

- **Hakka Pinyin Plus (H++)** — 擴展客拼 (`ngai2 he5 hag7 ga1 ngin2`)
- **IPA** — class digits, five-level tone values, or Chao tone letters

It performs weighted Viterbi dynamic programming over an embedded lexicon to disambiguate polyphonic characters, and supports per-character candidate inspection and custom overrides.

## Installation

```bash
cargo add to-hakka
```

Or add it directly to `Cargo.toml`:

```toml
[dependencies]
to-hakka = "0.2"
```

## Usage

```rust
use to_hakka::{get_hakka, get_hakka_text, get_ipa, get_ipa_list, ToneStyle};

fn main() {
    // Space-separated H++ syllables.
    assert_eq!(get_hakka("𠊎係客家人"), "ngai2 he5 hag7 ga1 ngin2");

    // Inline annotation.
    assert_eq!(get_hakka_text("日頭月光"), "日(ngid7)頭(teu2)月(ngied8)光(gong1)");

    // IPA with the tone style of your choice.
    assert_eq!(get_ipa("天人", ToneStyle::Class), "tʰien1 ŋin2");
    assert_eq!(get_ipa("天人", ToneStyle::Value), "tʰien⁴⁴ ŋin¹¹");
    assert_eq!(get_ipa("天人", ToneStyle::Chao), "tʰien˦˦ ŋin˩˩");

    // Per-character IPA; unrecognized characters map to None.
    let rows = get_ipa_list("日頭，食飯！", ToneStyle::Value);
    assert_eq!(rows[0], ('日', Some("ŋit¹".to_string())));
    assert_eq!(rows[2], ('，', None));
}
```

## Word-level disambiguation

Weighted Viterbi segmentation resolves readings that depend on the surrounding word:

```rust
use to_hakka::get_hakka;

assert_eq!(get_hakka("發"), "fad7");       // standalone
assert_eq!(get_hakka("發燒"), "fad7 sau1"); // word reading
assert_eq!(get_hakka("發夢"), "bod7 mung5"); // colloquial word reading
```

## Custom overrides

`ToHakka::customize` returns a new converter and leaves the default singleton untouched. Single-character keys customize character readings; longer keys customize word readings. A `None` value removes an entry.

```rust
use to_hakka::{get_hakka, ToHakka};

let custom = ToHakka::new().customize([
    ("唔", Some("m2")),
    ("客家話", Some("hag7 ga1 fa5")),
    ("發夢", None),
]);

assert_eq!(custom.get_hakka("唔"), "m2");
assert_eq!(custom.get_hakka("客家話"), "hag7 ga1 fa5");
assert_eq!(custom.get_hakka_list("發夢"), vec![
    ('發', Some("fad7".to_string())),
    ('夢', Some("mung5".to_string())),
]);

// The process-wide default converter is unchanged.
assert_eq!(get_hakka("唔"), "m1");
```

## API overview

| Function | Result |
| --- | --- |
| `get_hakka(text)` | Space-separated H++ syllables |
| `get_hakka_text(text)` | Inline `字(pron)` annotation |
| `get_hakka_list(text)` | `Vec<(char, Option<String>)>` |
| `get_hakka_candidates(text)` | `Vec<(char, Vec<String>)>` of all readings |
| `get_hakka_tokens(text)` | `Vec<HakkaToken>` with `TokenSource` provenance |
| `get_ruby_html(text)` | Escaped HTML `<ruby>` annotations |
| `with_nl_fuzzy(bool)` / `with_narrow_ipa(bool)` | Immutable converter toggles |
| `hpp_to_ipa_narrow(syllable, style, narrow)` | Broad or narrow IPA formatting |
| `strip_tone(syllable)` / `apply_nl_fuzzy(syllable)` | Tone stripping and one-way `n- -> l-` folding |
| `get_ipa(text, style)` | Space-separated IPA syllables |
| `get_ipa_text(text, style)` | Inline `字[ipa]` annotation |
| `get_ipa_list(text, style)` | `Vec<(char, Option<String>)>` |
| `hpp_to_ipa(syllable, style)` | Convert one H++ syllable |
| `customize(entries)` | New converter with overrides |

`ToneStyle::Class` keeps the tone digit, `ToneStyle::Value` uses superscript five-level values, and `ToneStyle::Chao` uses Chao tone letters. `huiyang_tone_value(tone)` exposes the six tone-class values directly.

Every text-conversion function is also available as a `ToHakka` method for isolated custom lexicons; the module-level functions share a lazily initialized default instance.

## License

MIT.
