/**
 * Self-contained H++ -> IPA formatter and syllable helpers for Standard Huiyang Hakka.
 *
 * Mirrors `python/src/to_hakka/ipa.py` identically.
 */

/** Huiyang tone-class to tone-value mapping. */
export const HUIYANG_TONE_VALUES = Object.freeze({
  1: "44",
  2: "11",
  3: "31",
  5: "53",
  7: "1",
  8: "5",
});

const SUPERSCRIPT = Object.freeze({
  0: "⁰",
  1: "¹",
  2: "²",
  3: "³",
  4: "⁴",
  5: "⁵",
  6: "⁶",
  7: "⁷",
  8: "⁸",
  9: "⁹",
});

const CHAO = Object.freeze({
  1: "˩",
  2: "˨",
  3: "˧",
  4: "˦",
  5: "˥",
});

const ONSETS = Object.freeze([
  ["'", "ʔ"],
  ["ng", "ŋ"],
  ["b", "p"],
  ["p", "pʰ"],
  ["m", "m"],
  ["f", "f"],
  ["v", "v"],
  ["d", "t"],
  ["t", "tʰ"],
  ["n", "n"],
  ["l", "l"],
  ["g", "k"],
  ["k", "kʰ"],
  ["h", "h"],
  ["z", "ts"],
  ["c", "tsʰ"],
  ["s", "s"],
]);

const CODAS = Object.freeze([
  ["ng", "ŋ"],
  ["m", "m"],
  ["n", "n"],
  ["b", "p"],
  ["d", "t"],
  ["g", "k"],
]);

const PALATALIZED_ONSETS = Object.freeze({
  g: "c",
  k: "cʰ",
  h: "ç",
  ng: "ɲ",
});

const SYLLABIC_MAP = Object.freeze({
  m: "m̩",
  n: "n̩",
  ng: "ŋ̍",
});

const TONE_STYLES = new Set(["class", "value", "chao"]);
const TONE_SUFFIX_RE = /([0-9]+(?:\*[0-9]*)?)$/;
const DIRECT_CHAO_VALUE_RE = /^[1-5]{2,}$/;

function translate(text, table) {
  let out = "";
  for (const ch of text) {
    out += Object.hasOwn(table, ch) ? table[ch] : ch;
  }
  return out;
}

function splitHppTone(syllable) {
  const match = TONE_SUFFIX_RE.exec(syllable);
  if (match === null) {
    return [syllable, ""];
  }
  return [syllable.slice(0, match.index), match[1]];
}

function resolveToneValue(tone) {
  const star = tone.indexOf("*");
  if (star !== -1) {
    const baseTone = tone.slice(0, star);
    const targetTone = tone.slice(star + 1);
    return resolveToneValue(targetTone || baseTone);
  }
  if (Object.hasOwn(HUIYANG_TONE_VALUES, tone)) {
    return HUIYANG_TONE_VALUES[tone];
  }
  if (DIRECT_CHAO_VALUE_RE.test(tone)) {
    return tone;
  }
  return null;
}

/**
 * Remove trailing H++ tone/sandhi digits from a syllable.
 *
 * @param {string} syllable
 * @returns {string}
 */
export function stripTone(syllable) {
  const text = String(syllable).trim();
  if (text === "") {
    return "";
  }
  const [base] = splitHppTone(text);
  return base === "" ? text : base;
}

/**
 * Fold leading `n-` (excluding `ng-` and syllabic `n`) to `l-`.
 *
 * @param {string} syllable
 * @returns {string}
 */
export function applyNlFuzzy(syllable) {
  const text = String(syllable).trim();
  if (text === "") {
    return "";
  }
  const [base, tone] = splitHppTone(text);
  if (base.startsWith("n") && !base.startsWith("ng") && base !== "n") {
    return `l${base.slice(1)}${tone}`;
  }
  return text;
}

/**
 * Convert a single Standard Huiyang H++ syllable to IPA.
 *
 * @param {string} syllable A syllable such as `"tien1"`, `"ngid7"`, or `"tien1*2"`.
 * @param {"class" | "value" | "chao" | { toneStyle?: "class" | "value" | "chao", narrow?: boolean }} [toneStyle="class"]
 *   Tone rendering style (or an options object).
 * @param {{ narrow?: boolean }} [options={}] Optional formatting flags.
 * @returns {string} The IPA representation, or `""` for blank input.
 * @throws {RangeError} If `toneStyle` is not one of the three supported styles.
 */
export function hppToIpa(syllable, toneStyle = "class", options = {}) {
  let style = toneStyle;
  let narrow = Boolean(options?.narrow);
  if (toneStyle !== null && typeof toneStyle === "object") {
    style = toneStyle.toneStyle ?? "class";
    narrow = Boolean(toneStyle.narrow);
  }
  if (!TONE_STYLES.has(style)) {
    throw new RangeError(
      `Unsupported toneStyle ${JSON.stringify(style)}; expected 'class', 'value', or 'chao'`,
    );
  }

  const text = String(syllable).trim();
  if (text === "") {
    return "";
  }

  const [base, tone] = splitHppTone(text);
  if (base === "") {
    return text;
  }

  let segment;
  if (Object.hasOwn(SYLLABIC_MAP, base)) {
    segment = SYLLABIC_MAP[base];
  } else if (base.endsWith("h") && Object.hasOwn(SYLLABIC_MAP, base.slice(0, -1))) {
    segment = `${SYLLABIC_MAP[base.slice(0, -1)]}ʔ`;
  } else {
    let hppOnset = "";
    let ipaOnset = "";
    let rest = base;
    for (const [candOnset, candIpa] of ONSETS) {
      if (
        rest.startsWith(candOnset) &&
        rest.length > candOnset.length &&
        rest.slice(candOnset.length) !== "h"
      ) {
        hppOnset = candOnset;
        ipaOnset = candIpa;
        rest = rest.slice(candOnset.length);
        break;
      }
    }

    let hppCoda = "";
    let ipaCoda = "";
    if (rest.length > 1 && rest.endsWith("h")) {
      hppCoda = "h";
      ipaCoda = "ʔ";
      rest = rest.slice(0, -1);
    }

    let nasalized = false;
    if (rest.length > 2 && rest.endsWith("nn")) {
      nasalized = true;
      rest = rest.slice(0, -2);
    }

    if (hppCoda === "") {
      for (const [candCoda, candIpa] of CODAS) {
        if (rest.endsWith(candCoda) && rest.length > candCoda.length) {
          hppCoda = candCoda;
          ipaCoda = candIpa;
          rest = rest.slice(0, -candCoda.length);
          break;
        }
      }
    }

    if (narrow) {
      if (
        Object.hasOwn(PALATALIZED_ONSETS, hppOnset) &&
        rest.startsWith("i") &&
        !rest.startsWith("ii")
      ) {
        ipaOnset = PALATALIZED_ONSETS[hppOnset];
      }
      if (hppCoda === "b" || hppCoda === "d" || hppCoda === "g") {
        ipaCoda += "\u031a";
      }
    }

    let nucleus = rest.replaceAll("ii", "ɿ");
    if (nasalized) {
      nucleus += "\u0303";
    }
    segment = ipaOnset + nucleus + ipaCoda;
  }

  if (tone === "") {
    return segment;
  }
  if (style === "class") {
    return segment + tone;
  }

  const toneValue = resolveToneValue(tone);
  if (toneValue === null) {
    return segment + tone;
  }
  if (style === "value") {
    return segment + translate(toneValue, SUPERSCRIPT);
  }
  return segment + translate(toneValue, CHAO);
}
