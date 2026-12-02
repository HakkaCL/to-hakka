/**
 * Core Standard Huiyang Hakka G2P engine.
 *
 * The segmentation algorithm is a forward maximum match (FMM) over the word
 * lexicon, with per-character fallbacks and a simplified -> traditional bridge.
 * It is a direct port of `python/src/to_hakka/converter.py`, except that all
 * string traversal is done by Unicode code point so astral-plane characters
 * such as `𠊎` (U+2028E) behave exactly like they do in Python.
 */

import huiyangData from "../data/huiyang.json" with { type: "json" };
import { hpsToIpa } from "./ipa.js";

function codePointLength(text) {
  let length = 0;
  for (const _ of text) {
    length += 1;
  }
  return length;
}

/**
 * Mirror Python's `str.split()`: split on runs of whitespace and ignore
 * leading/trailing whitespace.
 */
function splitSyllables(value) {
  const text = String(value).trim();
  return text === "" ? [] : text.split(/\s+/u);
}

function entriesOf(source) {
  if (source instanceof Map) {
    return source.entries();
  }
  return Object.entries(source);
}

function normaliseChars(source) {
  const chars = new Map();
  for (const [key, value] of entriesOf(source)) {
    chars.set(
      String(key),
      Array.isArray(value) ? value.map((item) => String(item)) : [String(value)],
    );
  }
  return chars;
}

function normaliseWordList(value) {
  return Array.isArray(value)
    ? value.map((item) => String(item))
    : [String(value)];
}

function buildWordTables(wordsSource, variantsSource) {
  const words = new Map();
  const variants = new Map();

  for (const [key, value] of entriesOf(wordsSource)) {
    const word = String(key);
    const pronunciations = normaliseWordList(value);
    words.set(word, pronunciations.length > 0 ? pronunciations[0] : "");
    if (pronunciations.length > 1) {
      variants.set(word, pronunciations);
    }
  }

  if (variantsSource !== undefined) {
    for (const [key, value] of entriesOf(variantsSource)) {
      const word = String(key);
      const pronunciations = normaliseWordList(value);
      if (pronunciations.length === 0) {
        variants.delete(word);
        continue;
      }
      variants.set(word, pronunciations);
      if (!words.has(word)) {
        words.set(word, pronunciations[0]);
      }
    }
  }

  return { words, variants };
}

const DEFAULT_CHARS = new Map(Object.entries(huiyangData.chars));
const DEFAULT_WORDS = new Map(Object.entries(huiyangData.words));
const DEFAULT_WORD_VARIANTS = new Map(
  Object.entries(huiyangData.wordVariants ?? {}).map(([word, values]) => [
    word,
    values.slice(),
  ]),
);
const DEFAULT_SIMP_TRAD = new Map(Object.entries(huiyangData.simpTrad));

const OPTION_KEYS = new Set(["chars", "words", "wordVariants", "simpTrad"]);

function isCharacterTable(value) {
  if (value instanceof Map) {
    return true;
  }
  if (
    value === null ||
    typeof value !== "object" ||
    Array.isArray(value)
  ) {
    return false;
  }
  const keys = Object.keys(value);
  return keys.length > 0 && !keys.some((key) => OPTION_KEYS.has(key));
}

function maxWordLength(words, variants) {
  let maximum = 1;
  for (const word of words.keys()) {
    const length = codePointLength(word);
    if (length > maximum) {
      maximum = length;
    }
  }
  for (const word of variants.keys()) {
    const length = codePointLength(word);
    if (length > maximum) {
      maximum = length;
    }
  }
  return maximum;
}

/**
 * A Standard Huiyang Hakka text-to-Hakka romanization converter.
 *
 * Instances are immutable: {@link ToHakka#customize} returns a new converter
 * and never changes the receiver or the shared default converter.
 */
export class ToHakka {
  /**
   * @param {object} [options] Either an options object, a character table, or
   *   (with `words`/`simpTrad`) the Python-style positional character table.
   * @param {Record<string, string | string[]> | Map<string, string | string[]>} [words]
   *   Word table for the positional constructor form.
   * @param {Record<string, string> | Map<string, string>} [simpTrad]
   *   Simplified-to-traditional map for the positional constructor form.
   *
   * Options-object form:
   * @param {Record<string, string | string[]> | Map<string, string | string[]>} [options.chars]
   *   Character -> HPS-Ext reading(s). `options.chars` replaces the built-in
   *   character table; it is not merged with it.
   * @param {Record<string, string | string[]> | Map<string, string | string[]>} [options.words]
   *   Word -> primary HPS-Ext reading, or an array of readings (the first is
   *   primary). `options.words` replaces the built-in word table.
   * @param {Record<string, string[]> | Map<string, string[]>} [options.wordVariants]
   *   Extra word readings. The built-in word table already stores its variants
   *   here; custom tables may use it as well.
   * @param {Record<string, string> | Map<string, string>} [options.simpTrad]
   *   Simplified -> traditional character map. Replaces the built-in map.
   */
  constructor(options = {}, words, simpTrad) {
    let opts;
    if (words !== undefined || simpTrad !== undefined) {
      opts = { chars: options, words, simpTrad };
    } else if (isCharacterTable(options)) {
      opts = { chars: options };
    } else {
      opts = options ?? {};
    }

    this._chars =
      opts.chars == null ? DEFAULT_CHARS : normaliseChars(opts.chars);
    this._simpTrad =
      opts.simpTrad == null
        ? DEFAULT_SIMP_TRAD
        : new Map(
            Array.from(entriesOf(opts.simpTrad), ([key, value]) => [
              String(key),
              String(value),
            ]),
          );

    if (opts.words == null && opts.wordVariants == null) {
      this._words = DEFAULT_WORDS;
      this._wordVariants = DEFAULT_WORD_VARIANTS;
    } else {
      const wordsSource = opts.words == null ? DEFAULT_WORDS : opts.words;
      const variantsSource =
        opts.wordVariants == null
          ? opts.words == null
            ? DEFAULT_WORD_VARIANTS
            : undefined
          : opts.wordVariants;
      const tables = buildWordTables(wordsSource, variantsSource);
      this._words = tables.words;
      this._wordVariants = tables.variants;
    }

    this._maxWordLength = maxWordLength(this._words, this._wordVariants);
  }

  /**
   * Return a new converter with word/character overrides applied.
   *
   * A value of `null` or `undefined` removes an existing entry, allowing the
   * forward maximum matcher to fall back to shorter words or characters.
   *
   * @param {Record<string, string | string[] | null | undefined> | Map<string, string | string[] | null | undefined>} entries
   * @returns {ToHakka}
   */
  customize(entries) {
    const chars = new Map(this._chars);
    const words = new Map(this._words);
    const variants = new Map(this._wordVariants);

    for (const [rawKey, rawValue] of entriesOf(entries ?? {})) {
      const key = String(rawKey);
      if (key === "") {
        continue;
      }

      if (codePointLength(key) === 1) {
        if (rawValue === null || rawValue === undefined) {
          chars.delete(key);
        } else if (Array.isArray(rawValue)) {
          chars.set(
            key,
            rawValue.map((item) => String(item).trim()),
          );
        } else {
          chars.set(key, [String(rawValue).trim()]);
        }
        continue;
      }

      if (rawValue === null || rawValue === undefined) {
        words.delete(key);
        variants.delete(key);
        continue;
      }

      const pronunciations = normaliseWordList(rawValue).map((item) =>
        item.trim(),
      );
      words.set(key, pronunciations.length > 0 ? pronunciations[0] : "");
      if (pronunciations.length > 1) {
        variants.set(key, pronunciations);
      } else {
        variants.delete(key);
      }
    }

    return new ToHakka({
      chars,
      words,
      wordVariants: variants,
      simpTrad: this._simpTrad,
    });
  }

  _toTradStr(text) {
    let out = "";
    for (const ch of text) {
      const traditional = this._simpTrad.get(ch);
      out += traditional === undefined ? ch : traditional;
    }
    return out;
  }

  _lookupExactWordProns(word) {
    const direct = this._words.get(word);
    if (direct === undefined) {
      return null;
    }
    const variants = this._wordVariants.get(word);
    return variants === undefined ? [direct] : variants;
  }

  _lookupWordProns(word) {
    const direct = this._lookupExactWordProns(word);
    if (direct !== null) {
      return direct;
    }
    const traditional = this._toTradStr(word);
    if (traditional !== word) {
      return this._lookupExactWordProns(traditional);
    }
    return null;
  }

  _lookupCharProns(ch) {
    const direct = this._chars.get(ch);
    if (direct !== undefined) {
      return direct;
    }
    const traditional = this._simpTrad.get(ch);
    if (traditional !== undefined) {
      return this._chars.get(traditional) ?? null;
    }
    return null;
  }

  /**
   * Convert `text` into per-character `(char, candidates)` pairs in HPS-Ext.
   *
   * @param {string} text
   * @returns {Array<[string, string[]]>}
   */
  getHakkaCandidates(text) {
    const characters = Array.from(text);
    const count = characters.length;
    const result = [];
    let index = 0;

    while (index < count) {
      let matchedWord = false;
      const upper = Math.min(this._maxWordLength, count - index);

      for (let length = upper; length > 1; length -= 1) {
        const chunk = characters.slice(index, index + length).join("");
        const wordProns = this._lookupWordProns(chunk);
        if (wordProns === null) {
          continue;
        }

        const primarySyllables = splitSyllables(wordProns[0]);
        if (primarySyllables.length !== length) {
          continue;
        }

        for (let position = 0; position < length; position += 1) {
          const ch = characters[index + position];
          const candidates = [];

          for (const pron of wordProns) {
            const syllables = splitSyllables(pron);
            if (syllables.length !== length) {
              continue;
            }
            const syllable = syllables[position];
            if (!candidates.includes(syllable)) {
              candidates.push(syllable);
            }
          }

          const charProns = this._lookupCharProns(ch);
          if (charProns !== null && charProns.length > 0) {
            for (const pron of charProns) {
              if (!candidates.includes(pron)) {
                candidates.push(pron);
              }
            }
          }

          result.push([ch, candidates]);
        }

        index += length;
        matchedWord = true;
        break;
      }

      if (!matchedWord) {
        const ch = characters[index];
        const charProns = this._lookupCharProns(ch);
        result.push([
          ch,
          charProns === null || charProns.length === 0
            ? []
            : charProns.slice(),
        ]);
        index += 1;
      }
    }

    return result;
  }

  /**
   * Convert `text` into per-character `(char, hpsExt | null)` pairs.
   *
   * @param {string} text
   * @returns {Array<[string, string | null]>}
   */
  getHakkaList(text) {
    const result = [];
    for (const [ch, candidates] of this.getHakkaCandidates(text)) {
      result.push([ch, candidates.length > 0 ? candidates[0] : null]);
    }
    return result;
  }

  /**
   * Annotate `text` inline with HPS-Ext readings: `今(gim1)日(ngid7)`.
   *
   * @param {string} text
   * @returns {string}
   */
  getHakkaText(text) {
    let out = "";
    for (const [ch, pron] of this.getHakkaList(text)) {
      out += pron === null ? ch : `${ch}(${pron})`;
    }
    return out;
  }

  /**
   * Return space-separated HPS-Ext syllables for recognized characters.
   *
   * @param {string} text
   * @returns {string}
   */
  getHakka(text) {
    const syllables = [];
    for (const [, pron] of this.getHakkaList(text)) {
      if (pron !== null) {
        syllables.push(pron);
      }
    }
    return syllables.join(" ");
  }

  /**
   * Convert `text` into per-character `(char, ipa | null)` pairs.
   *
   * @param {string} text
   * @param {"class" | "value" | "chao"} [toneStyle="class"]
   * @returns {Array<[string, string | null]>}
   */
  getIpaList(text, toneStyle = "class") {
    const result = [];
    for (const [ch, pron] of this.getHakkaList(text)) {
      result.push([
        ch,
        pron === null ? null : hpsToIpa(pron, toneStyle),
      ]);
    }
    return result;
  }

  /**
   * Annotate `text` inline with IPA readings: `今[kim⁴⁴]日[ŋit¹]`.
   *
   * @param {string} text
   * @param {"class" | "value" | "chao"} [toneStyle="class"]
   * @returns {string}
   */
  getIpaText(text, toneStyle = "class") {
    let out = "";
    for (const [ch, pron] of this.getIpaList(text, toneStyle)) {
      out += pron === null ? ch : `${ch}[${pron}]`;
    }
    return out;
  }

  /**
   * Return space-separated IPA syllables for recognized characters.
   *
   * @param {string} text
   * @param {"class" | "value" | "chao"} [toneStyle="class"]
   * @returns {string}
   */
  getIpa(text, toneStyle = "class") {
    const syllables = [];
    for (const [, pron] of this.getIpaList(text, toneStyle)) {
      if (pron !== null) {
        syllables.push(pron);
      }
    }
    return syllables.join(" ");
  }
}

/** @type {ToHakka | null} */
let defaultConverter = null;

function getDefaultConverter() {
  if (defaultConverter === null) {
    defaultConverter = new ToHakka();
  }
  return defaultConverter;
}

/**
 * @param {string} text
 * @returns {Array<[string, string | null]>}
 */
export function getHakkaList(text) {
  return getDefaultConverter().getHakkaList(text);
}

/**
 * @param {string} text
 * @returns {string}
 */
export function getHakkaText(text) {
  return getDefaultConverter().getHakkaText(text);
}

/**
 * @param {string} text
 * @returns {string}
 */
export function getHakka(text) {
  return getDefaultConverter().getHakka(text);
}

/**
 * @param {string} text
 * @returns {Array<[string, string[]]>}
 */
export function getHakkaCandidates(text) {
  return getDefaultConverter().getHakkaCandidates(text);
}

/**
 * @param {string} text
 * @param {"class" | "value" | "chao"} [toneStyle="class"]
 * @returns {Array<[string, string | null]>}
 */
export function getIpaList(text, toneStyle = "class") {
  return getDefaultConverter().getIpaList(text, toneStyle);
}

/**
 * @param {string} text
 * @param {"class" | "value" | "chao"} [toneStyle="class"]
 * @returns {string}
 */
export function getIpaText(text, toneStyle = "class") {
  return getDefaultConverter().getIpaText(text, toneStyle);
}

/**
 * @param {string} text
 * @param {"class" | "value" | "chao"} [toneStyle="class"]
 * @returns {string}
 */
export function getIpa(text, toneStyle = "class") {
  return getDefaultConverter().getIpa(text, toneStyle);
}

/**
 * Return a new converter with custom entries applied to the default tables.
 *
 * @param {Record<string, string | string[] | null | undefined> | Map<string, string | string[] | null | undefined>} entries
 * @returns {ToHakka}
 */
export function customize(entries) {
  return getDefaultConverter().customize(entries);
}
