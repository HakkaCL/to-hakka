/**
 * Core Standard Huiyang Hakka G2P engine.
 *
 * The segmentation algorithm is a deterministic weighted Viterbi dynamic
 * program over the word lexicon, with per-character fallbacks, provenance
 * tracking, and a simplified -> traditional bridge. It mirrors
 * `python/src/to_hakka/converter.py` identically.
 */

import huiyangData from "../data/huiyang.json" with { type: "json" };
import { applyNlFuzzy, hppToIpa, stripTone } from "./ipa.js";

const LEN_UNIT = 1000;
const DEFAULT_WORD_WEIGHT = 10;
const CUSTOM_WORD_WEIGHT = 1_000_000;

function codePointLength(text) {
  let length = 0;
  for (const _ of text) {
    length += 1;
  }
  return length;
}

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

function escapeHtml(text) {
  return String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#x27;");
}

function dedupNlFuzzy(prons) {
  const out = [];
  for (const pron of prons) {
    const mapped = splitSyllables(pron).map((syl) => applyNlFuzzy(syl)).join(" ");
    if (!out.includes(mapped)) {
      out.push(mapped);
    }
  }
  return out;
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

function expandDefaultPron(word, chars, simpTrad) {
  const syllables = [];
  for (const ch of word) {
    let charProns = chars.get(ch);
    if (charProns === undefined) {
      const trad = simpTrad.get(ch);
      if (trad !== undefined) {
        charProns = chars.get(trad);
      }
    }
    if (charProns === undefined || charProns.length === 0) {
      return null;
    }
    syllables.push(charProns[0]);
  }
  return syllables.join(" ");
}

function loadDefaultTables(data) {
  const chars = new Map();
  for (const [key, value] of Object.entries(data.chars)) {
    if (Array.isArray(value)) {
      chars.set(key, value.map((item) => String(item)));
    } else {
      chars.set(key, String(value).split("|").filter(Boolean));
    }
  }

  const simpTrad = new Map(Object.entries(data.simpTrad));
  const variantChars = new Set(Array.from(data.variantChars ?? ""));
  const predictedChars = new Set(Array.from(data.predictedChars ?? ""));
  const words = new Map();
  const variants = new Map();
  const wordWeights = new Map();

  if (data.version === 2) {
    for (const [word, value] of Object.entries(data.words)) {
      if (typeof value === "number") {
        const expanded = expandDefaultPron(word, chars, simpTrad);
        if (expanded === null) {
          continue;
        }
        words.set(word, expanded);
        wordWeights.set(word, value);
      } else {
        const raw = String(value);
        const sep = raw.indexOf("|");
        if (sep === -1) {
          const wt = Number(raw);
          const expanded = expandDefaultPron(word, chars, simpTrad);
          if (expanded === null) {
            continue;
          }
          words.set(word, expanded);
          wordWeights.set(word, Number.isFinite(wt) ? wt : DEFAULT_WORD_WEIGHT);
        } else {
          const wt = Number(raw.slice(0, sep));
          const prons = raw.slice(sep + 1).split("|").filter(Boolean);
          if (prons.length === 0) {
            continue;
          }
          words.set(word, prons[0]);
          if (prons.length > 1) {
            variants.set(word, prons);
          }
          wordWeights.set(word, Number.isFinite(wt) ? wt : DEFAULT_WORD_WEIGHT);
        }
      }
    }
  } else {
    for (const [word, value] of Object.entries(data.words)) {
      words.set(word, String(value));
      wordWeights.set(word, DEFAULT_WORD_WEIGHT);
    }
    for (const [word, values] of Object.entries(data.wordVariants ?? {})) {
      variants.set(word, values.slice());
    }
  }

  return { chars, words, variants, wordWeights, simpTrad, variantChars, predictedChars };
}

function buildWordTables(wordsSource, variantsSource, weightsSource) {
  const words = new Map();
  const variants = new Map();
  const wordWeights = new Map();

  for (const [key, value] of entriesOf(wordsSource)) {
    const word = String(key);
    const pronunciations = normaliseWordList(value);
    words.set(word, pronunciations.length > 0 ? pronunciations[0] : "");
    if (pronunciations.length > 1) {
      variants.set(word, pronunciations);
    }
    wordWeights.set(word, DEFAULT_WORD_WEIGHT);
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
        wordWeights.set(word, DEFAULT_WORD_WEIGHT);
      }
    }
  }

  if (weightsSource !== undefined) {
    for (const [key, value] of entriesOf(weightsSource)) {
      wordWeights.set(String(key), Number(value));
    }
  }

  return { words, variants, wordWeights };
}

const DEFAULT_TABLES = loadDefaultTables(huiyangData);
const DEFAULT_CHARS = DEFAULT_TABLES.chars;
const DEFAULT_WORDS = DEFAULT_TABLES.words;
const DEFAULT_WORD_VARIANTS = DEFAULT_TABLES.variants;
const DEFAULT_WORD_WEIGHTS = DEFAULT_TABLES.wordWeights;
const DEFAULT_SIMP_TRAD = DEFAULT_TABLES.simpTrad;
const DEFAULT_VARIANT_CHARS = DEFAULT_TABLES.variantChars;
const DEFAULT_PREDICTED_CHARS = DEFAULT_TABLES.predictedChars;
const EMPTY_SET = new Set();

const OPTION_KEYS = new Set([
  "chars",
  "words",
  "wordVariants",
  "wordWeights",
  "simpTrad",
  "variantChars",
  "predictedChars",
  "nlFuzzy",
  "narrow",
  "_customChars",
  "_customWords",
]);

function isCharacterTable(value) {
  if (value instanceof Map) {
    return true;
  }
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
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

function parseIpaArgs(toneStyleOrOptions, options, defaultNarrow) {
  if (toneStyleOrOptions !== null && typeof toneStyleOrOptions === "object") {
    return {
      toneStyle: toneStyleOrOptions.toneStyle ?? "class",
      narrow:
        toneStyleOrOptions.narrow === undefined
          ? defaultNarrow
          : Boolean(toneStyleOrOptions.narrow),
      nlFuzzy:
        toneStyleOrOptions.nlFuzzy === undefined
          ? undefined
          : Boolean(toneStyleOrOptions.nlFuzzy),
    };
  }
  return {
    toneStyle: toneStyleOrOptions ?? "class",
    narrow:
      options?.narrow === undefined ? defaultNarrow : Boolean(options.narrow),
    nlFuzzy:
      options?.nlFuzzy === undefined ? undefined : Boolean(options.nlFuzzy),
  };
}

/**
 * A Standard Huiyang Hakka text-to-Hakka romanization converter.
 *
 * Instances are immutable: {@link ToHakka#customize} returns a new converter
 * and never changes the receiver or the shared default converter.
 */
export class ToHakka {
  constructor(options = {}, words, simpTrad) {
    let opts;
    if (words !== undefined || simpTrad !== undefined) {
      opts = { chars: options, words, simpTrad };
    } else if (isCharacterTable(options)) {
      opts = { chars: options };
    } else {
      opts = options ?? {};
    }

    this._chars = opts.chars == null ? DEFAULT_CHARS : normaliseChars(opts.chars);
    this._simpTrad =
      opts.simpTrad == null
        ? DEFAULT_SIMP_TRAD
        : new Map(
            Array.from(entriesOf(opts.simpTrad), ([key, value]) => [
              String(key),
              String(value),
            ]),
          );
    this._variantChars =
      opts.variantChars == null
        ? opts.chars == null
          ? DEFAULT_VARIANT_CHARS
          : EMPTY_SET
        : new Set(Array.from(opts.variantChars, (item) => String(item)));
    this._predictedChars =
      opts.predictedChars == null
        ? opts.chars == null
          ? DEFAULT_PREDICTED_CHARS
          : EMPTY_SET
        : new Set(Array.from(opts.predictedChars, (item) => String(item)));

    if (
      opts.words == null &&
      opts.wordVariants == null &&
      opts.wordWeights == null
    ) {
      this._words = DEFAULT_WORDS;
      this._wordVariants = DEFAULT_WORD_VARIANTS;
      this._wordWeights = DEFAULT_WORD_WEIGHTS;
    } else {
      const wordsSource = opts.words == null ? DEFAULT_WORDS : opts.words;
      const variantsSource =
        opts.wordVariants == null
          ? opts.words == null
            ? DEFAULT_WORD_VARIANTS
            : undefined
          : opts.wordVariants;
      const weightsSource =
        opts.wordWeights == null
          ? opts.words == null
            ? DEFAULT_WORD_WEIGHTS
            : undefined
          : opts.wordWeights;
      const tables = buildWordTables(wordsSource, variantsSource, weightsSource);
      this._words = tables.words;
      this._wordVariants = tables.variants;
      this._wordWeights = tables.wordWeights;
    }

    this._nlFuzzy = Boolean(opts.nlFuzzy);
    this._narrow = Boolean(opts.narrow);
    this._customChars =
      opts._customChars instanceof Set ? opts._customChars : EMPTY_SET;
    this._customWords =
      opts._customWords instanceof Set ? opts._customWords : EMPTY_SET;
    this._maxWordLength = maxWordLength(this._words, this._wordVariants);
  }

  customize(entries) {
    const chars = new Map(this._chars);
    const words = new Map(this._words);
    const variants = new Map(this._wordVariants);
    const wordWeights = new Map(this._wordWeights);
    const customChars = new Set(this._customChars);
    const customWords = new Set(this._customWords);

    for (const [rawKey, rawValue] of entriesOf(entries ?? {})) {
      const key = String(rawKey);
      if (key === "") {
        continue;
      }

      if (codePointLength(key) === 1) {
        if (rawValue === null || rawValue === undefined) {
          chars.delete(key);
          customChars.delete(key);
        } else if (Array.isArray(rawValue)) {
          chars.set(
            key,
            rawValue.map((item) => String(item).trim()),
          );
          customChars.add(key);
        } else {
          chars.set(key, [String(rawValue).trim()]);
          customChars.add(key);
        }
        continue;
      }

      if (rawValue === null || rawValue === undefined) {
        words.delete(key);
        variants.delete(key);
        wordWeights.delete(key);
        customWords.delete(key);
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
      wordWeights.set(key, CUSTOM_WORD_WEIGHT);
      customWords.add(key);
    }

    return new ToHakka({
      chars,
      words,
      wordVariants: variants,
      wordWeights,
      simpTrad: this._simpTrad,
      variantChars: this._variantChars,
      predictedChars: this._predictedChars,
      nlFuzzy: this._nlFuzzy,
      narrow: this._narrow,
      _customChars: customChars,
      _customWords: customWords,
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

  _lookupExactWordEntry(word) {
    const direct = this._words.get(word);
    if (direct === undefined) {
      return null;
    }
    const variants = this._wordVariants.get(word);
    const prons = variants === undefined ? [direct] : variants;
    const weight = this._wordWeights.get(word) ?? DEFAULT_WORD_WEIGHT;
    const source = this._customWords.has(word) ? "custom" : "word";
    return { prons, weight, source };
  }

  _lookupWordEntry(word) {
    const direct = this._lookupExactWordEntry(word);
    if (direct !== null) {
      return direct;
    }
    const traditional = this._toTradStr(word);
    if (traditional !== word) {
      return this._lookupExactWordEntry(traditional);
    }
    return null;
  }

  _charSource(resolvedChar) {
    if (this._customChars.has(resolvedChar)) {
      return "custom";
    }
    if (this._variantChars.has(resolvedChar)) {
      return "variant";
    }
    if (this._predictedChars.has(resolvedChar)) {
      return "predicted";
    }
    return "char";
  }

  _lookupCharWithSource(ch) {
    const direct = this._chars.get(ch);
    if (direct !== undefined) {
      return { prons: direct, source: this._charSource(ch) };
    }
    const traditional = this._simpTrad.get(ch);
    if (traditional !== undefined) {
      const tradProns = this._chars.get(traditional);
      if (tradProns !== undefined) {
        return { prons: tradProns, source: this._charSource(traditional) };
      }
    }
    return { prons: [], source: "oov" };
  }

  _lookupCharProns(ch) {
    const { prons, source } = this._lookupCharWithSource(ch);
    return source === "oov" ? null : prons;
  }

  _segmentViterbi(characters) {
    const count = characters.length;
    const dp = new Array(count + 1).fill(0);
    const nextEnd = new Array(count + 1).fill(count);
    const matched = new Array(count).fill(null);

    for (let index = count - 1; index >= 0; index -= 1) {
      let bestScore = -1;
      let bestEnd = index + 1;
      let bestMatch = null;
      const upper = Math.min(this._maxWordLength, count - index);

      for (let length = upper; length > 1; length -= 1) {
        const chunk = characters.slice(index, index + length).join("");
        const entry = this._lookupWordEntry(chunk);
        if (entry === null) {
          continue;
        }
        const { prons, weight, source } = entry;
        if (prons.length === 0 || splitSyllables(prons[0]).length !== length) {
          continue;
        }
        const candidateScore = (length - 1) * LEN_UNIT + weight + dp[index + length];
        if (candidateScore > bestScore) {
          bestScore = candidateScore;
          bestEnd = index + length;
          bestMatch = { prons, source };
        }
      }

      if (dp[index + 1] > bestScore) {
        bestScore = dp[index + 1];
        bestEnd = index + 1;
        bestMatch = null;
      }

      dp[index] = bestScore;
      nextEnd[index] = bestEnd;
      matched[index] = bestMatch;
    }

    return { nextEnd, matched };
  }

  /**
   * Segment `text` into word/char tokens with provenance source.
   *
   * @param {string} text
   * @param {{ nlFuzzy?: boolean }} [options={}]
   * @returns {Array<{ text: string, prons: string[], source: "word" | "char" | "variant" | "predicted" | "custom" | "oov" }>}
   */
  getHakkaTokens(text, options = {}) {
    const characters = Array.from(text);
    const count = characters.length;
    if (count === 0) {
      return [];
    }
    const useFuzzy =
      options?.nlFuzzy === undefined ? this._nlFuzzy : Boolean(options.nlFuzzy);
    const { nextEnd, matched } = this._segmentViterbi(characters);
    const result = [];
    let index = 0;

    while (index < count) {
      const end = nextEnd[index];
      const match = matched[index];
      if (match !== null) {
        const prons = useFuzzy ? dedupNlFuzzy(match.prons) : match.prons.slice();
        result.push({
          text: characters.slice(index, end).join(""),
          prons,
          source: match.source,
        });
      } else {
        const ch = characters[index];
        const { prons, source } = this._lookupCharWithSource(ch);
        const outProns =
          useFuzzy && prons.length > 0 ? dedupNlFuzzy(prons) : prons.slice();
        result.push({ text: ch, prons: outProns, source });
      }
      index = end;
    }

    return result;
  }

  /**
   * Convert `text` into per-character `(char, candidates)` pairs in H++.
   *
   * @param {string} text
   * @param {{ nlFuzzy?: boolean }} [options={}]
   * @returns {Array<[string, string[]]>}
   */
  getHakkaCandidates(text, options = {}) {
    const characters = Array.from(text);
    const count = characters.length;
    if (count === 0) {
      return [];
    }
    const useFuzzy =
      options?.nlFuzzy === undefined ? this._nlFuzzy : Boolean(options.nlFuzzy);
    const { nextEnd, matched } = this._segmentViterbi(characters);
    const result = [];
    let index = 0;

    while (index < count) {
      const match = matched[index];
      const end = nextEnd[index];
      if (match !== null) {
        const wordProns = match.prons;
        const length = end - index;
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

          result.push([ch, useFuzzy ? dedupNlFuzzy(candidates) : candidates]);
        }
      } else {
        const ch = characters[index];
        const charProns = this._lookupCharProns(ch);
        const candidates =
          charProns === null || charProns.length === 0 ? [] : charProns.slice();
        result.push([
          ch,
          useFuzzy && candidates.length > 0
            ? dedupNlFuzzy(candidates)
            : candidates,
        ]);
      }
      index = end;
    }

    return result;
  }

  getHakkaList(text, options = {}) {
    const result = [];
    for (const [ch, candidates] of this.getHakkaCandidates(text, options)) {
      result.push([ch, candidates.length > 0 ? candidates[0] : null]);
    }
    return result;
  }

  getHakkaText(text, options = {}) {
    let out = "";
    for (const [ch, pron] of this.getHakkaList(text, options)) {
      out += pron === null ? ch : `${ch}(${pron})`;
    }
    return out;
  }

  getHakka(text, options = {}) {
    const toneless = Boolean(options?.toneless);
    const syllables = [];
    for (const [, pron] of this.getHakkaList(text, options)) {
      if (pron !== null) {
        syllables.push(toneless ? stripTone(pron) : pron);
      }
    }
    return syllables.join(" ");
  }

  getRubyHtml(text, options = {}) {
    const toneless = Boolean(options?.toneless);
    let out = "";
    for (const [ch, pron] of this.getHakkaList(text, options)) {
      const escCh = escapeHtml(ch);
      if (pron === null) {
        out += escCh;
      } else {
        const rt = toneless ? stripTone(pron) : pron;
        out += `<ruby>${escCh}<rt>${escapeHtml(rt)}</rt></ruby>`;
      }
    }
    return out;
  }

  getIpaList(text, toneStyle = "class", options = {}) {
    const parsed = parseIpaArgs(toneStyle, options, this._narrow);
    const result = [];
    for (const [ch, pron] of this.getHakkaList(
      text,
      parsed.nlFuzzy === undefined ? undefined : { nlFuzzy: parsed.nlFuzzy },
    )) {
      result.push([
        ch,
        pron === null ? null : hppToIpa(pron, parsed.toneStyle, { narrow: parsed.narrow }),
      ]);
    }
    return result;
  }

  getIpaText(text, toneStyle = "class", options = {}) {
    let out = "";
    for (const [ch, pron] of this.getIpaList(text, toneStyle, options)) {
      out += pron === null ? ch : `${ch}[${pron}]`;
    }
    return out;
  }

  getIpa(text, toneStyle = "class", options = {}) {
    const syllables = [];
    for (const [, pron] of this.getIpaList(text, toneStyle, options)) {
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

export function getHakkaTokens(text, options = {}) {
  return getDefaultConverter().getHakkaTokens(text, options);
}

export function getHakkaList(text, options = {}) {
  return getDefaultConverter().getHakkaList(text, options);
}

export function getHakkaText(text, options = {}) {
  return getDefaultConverter().getHakkaText(text, options);
}

export function getHakka(text, options = {}) {
  return getDefaultConverter().getHakka(text, options);
}

export function getRubyHtml(text, options = {}) {
  return getDefaultConverter().getRubyHtml(text, options);
}

export function getHakkaCandidates(text, options = {}) {
  return getDefaultConverter().getHakkaCandidates(text, options);
}

export function getIpaList(text, toneStyle = "class", options = {}) {
  return getDefaultConverter().getIpaList(text, toneStyle, options);
}

export function getIpaText(text, toneStyle = "class", options = {}) {
  return getDefaultConverter().getIpaText(text, toneStyle, options);
}

export function getIpa(text, toneStyle = "class", options = {}) {
  return getDefaultConverter().getIpa(text, toneStyle, options);
}

export function customize(entries) {
  return getDefaultConverter().customize(entries);
}
