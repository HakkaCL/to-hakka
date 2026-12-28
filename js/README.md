# to-hakka

Chinese text to **Standard Huiyang Hakka** romanization in
Hakka Pinyin Plus (H++), with IPA output. Pure ESM, zero runtime dependencies, Unicode
code-point safe.

## Installation

```shell
npm install to-hakka
```

Requires Node.js 18 or newer. The package also runs in modern browsers and
bundlers that support ESM and JSON module imports.

## Quick start

```js
import {
  getHakka,
  getHakkaText,
  getHakkaList,
  getHakkaCandidates,
  getIpa,
  getIpaText,
  customize,
} from "to-hakka";

getHakka("日頭月光");
// "ngid7 teu2 ngied8 gong1"

getHakkaText("日頭，食飯！");
// "日(ngid7)頭(teu2)，食(sid8)飯(fan5)！"

getHakkaList("Hello 客");
// [["H", null], ["e", null], ["l", null], ["l", null], ["o", null],
//  [" ", null], ["客", "hag7"]]

getHakkaCandidates("分數");
// [["分", ["fun5", "fun1", "bin1", "bun1"]], ["數", ["su5"]]]

getIpa("日頭月光");
// "ŋit7 tʰeu2 ŋiet8 koŋ1"

getIpa("日頭月光", "value");
// "ŋit¹ tʰeu¹¹ ŋiet⁵ koŋ⁴⁴"

getIpaText("唔好食", "chao");
// "唔[m̩˦˦]好[hau˧˩]食[sit˥]"
```

The default export contains the same functions:

```js
import ToHakkaAPI from "to-hakka";

ToHakkaAPI.getHakka("𠊎係客家人");
// "ngai2 he5 hag7 ga1 ngin2"
```

## API

| Function | Returns | Description |
| --- | --- | --- |
| `getHakka(text)` | `string` | Space-separated H++ syllables for recognized characters. |
| `getHakkaText(text)` | `string` | Input text annotated inline as `字(hpp)`; unrecognized characters are kept as-is. |
| `getHakkaList(text)` | `[string, string \| null][]` | Per-character `[char, primary pronunciation]` pairs. |
| `getHakkaCandidates(text)` | `[string, string[]][]` | Per-character `[char, candidate pronunciations]`; the first candidate is the primary reading. |
| `getHakkaTokens(text, options?)` | `HakkaToken[]` | Segmented word/char tokens with provenance source (`word`, `char`, `variant`, `predicted`, `custom`, `oov`). |
| `getRubyHtml(text, options?)` | `string` | HTML `<ruby>` annotations with escaping (`nlFuzzy`, `toneless`). |
| `stripTone(syllable)` | `string` | Remove trailing H++ tone/sandhi digits. |
| `applyNlFuzzy(syllable)` | `string` | Fold leading `n-` (excluding `ng-` and syllabic `n`) to `l-`. |
| `getIpa(text, toneStyle?)` | `string` | Space-separated IPA syllables (`{ narrow, nlFuzzy }` supported). |
| `getIpaText(text, toneStyle?)` | `string` | Input text annotated inline as `字[ipa]`. |
| `getIpaList(text, toneStyle?)` | `[string, string \| null][]` | Per-character `[char, ipa]` pairs. |
| `customize(entries)` | `ToHakka` | New converter with custom word/character entries. |
| `hppToIpa(syllable, toneStyle?)` | `string` | Convert one H++ syllable to IPA. |
| `HUIYANG_TONE_VALUES` | `Readonly<Record<string, string>>` | Tone class to tone value mapping (`1 -> "44"`, etc.). |
| `VERSION` | `string` | Package version (`0.2.0`). |
| `ToHakka` | `class` | Converter class for custom tables and reusable instances. |

All result pairs and candidate arrays follow input code points, so astral
characters such as `𠊎` (U+2028E) count as one character.

### Tone styles

`toneStyle` accepts:

| Value | Example | Output |
| --- | --- | --- |
| `"class"` (default) | `hppToIpa("tien1")` | `tʰien1` |
| `"value"` | `hppToIpa("tien1", "value")` | `tʰien⁴⁴` |
| `"chao"` | `hppToIpa("tien1", "chao")` | `tʰien˦˦` |

An unsupported tone style throws a `RangeError`.

## Customization

`customize` returns a new immutable converter and leaves the default converter
untouched. Set a value to `null` (or `undefined`) to remove an entry. Removing
a word falls back to shorter words and individual characters; removing a
character entry simply leaves that character unannotated.

```js
import { customize } from "to-hakka";

const custom = customize({
  唔係: "m2 he5",
  客家話: "hag7 ga1 fa5",
});

custom.getHakka("唔係客家話");
// "m2 he5 hag7 ga1 fa5"

customize({ 發夢: null }).getHakka("發夢");
// "fad7 mung5"
```

Entries are plain objects or `Map` instances. Word values may be a single
pronunciation string or an array of pronunciations; the first is primary and
the rest are reported by `getHakkaCandidates`.

```js
const variants = customize({
  一刻: ["id7 kad7", "id7 ked7"],
});

variants.getHakkaCandidates("一刻");
// [["一", ["id7"]], ["刻", ["kad7", "ked7"]]]
```

Converters can be chained without mutating their parents:

```js
const base = customize({ 唔: "m2" });
const removed = base.customize({ 唔: null });

base.getHakka("唔");    // "m2"
removed.getHakka("唔"); // "" — the overridden character entry is removed
```

Deleting an overridden entry removes it from that converter chain; it does not
restore the original built-in reading. Word deletions do fall back to shorter
words and individual characters, because those entries are still present.

For a fully custom lexicon, construct a converter directly:

```js
import { ToHakka } from "to-hakka";

const converter = new ToHakka({
  chars: { 客: ["kag7"], 人: ["ngin2"] },
  words: { 客人: "kag7 ngin2" },
});

converter.getHakka("客人");
// "kag7 ngin2"
```

## CLI

The package installs a `to-hakka` executable:

```shell
to-hakka "𠊎係客家人，今日食飯！" --inline
# 𠊎(ngai2)係(he5)客(hag7)家(ga1)人(ngin2)，今(gim1)日(ngid7)食(sid8)飯(fan5)！

to-hakka "日頭月光" --format ipa-value
# ŋit¹ tʰeu¹¹ ŋiet⁵ koŋ⁴⁴

to-hakka "日頭月光" --json
```

`--json` emits an array of `{ "char": ..., "pron": ... }` objects with
2-space indentation.

| Option | Description |
| --- | --- |
| `--inline` | Annotate characters inline instead of printing a syllable list. |
| `--format hpp` | H++ output (default). |
| `--format ipa` | IPA with tone classes. |
| `--format ipa-value` | IPA with superscript tone values. |
| `--format ipa-chao` | IPA with Chao tone letters. |
| `--json` | Emit the per-character token list as JSON. |
| `--version` | Print `to-hakka 0.2.0`. |
| `--help` | Print usage information. |

## TypeScript

Type declarations are bundled and include `ToneStyle`, `HakkaPair`,
`HakkaCandidatePair`, `ToHakkaOptions`, and all function signatures.

```ts
import type { HakkaPair, ToneStyle } from "to-hakka";

const style: ToneStyle = "value";
const pairs: HakkaPair[] = [];
```

## License

MIT

## Data attribution

Bundled character and word tables derive from
[HakkaCL/Hakka-Char-Tables](https://github.com/HakkaCL/Hakka-Char-Tables) and
[HakkaCL/Hakka-Word-Tables](https://github.com/HakkaCL/Hakka-Word-Tables)
(CC BY 4.0), and from
[hkilang/TTS](https://github.com/hkilang/TTS) (MIT).
