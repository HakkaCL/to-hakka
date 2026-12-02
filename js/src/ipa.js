/**
 * Self-contained H++ -> IPA formatter for Standard Huiyang Hakka.
 *
 * This is a direct port of `python/src/to_hakka/ipa.py`.  It intentionally
 * keeps the same onset/coda ordering and the same tone handling so that every
 * syllable produced by the converter formats identically in both languages.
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
  ["h", "ʔ"],
]);

const TONE_STYLES = new Set(["class", "value", "chao"]);

// Python's str.isdigit() also accepts several non-ASCII digit characters.
// H++ uses ASCII 1-8, but matching the reference here keeps edge cases equal.
const PYTHON_DIGIT = /^[\p{Nd}\u00b2\u00b3\u00b9\u2070-\u2079\u2080-\u2089]$/u;

function translate(text, table) {
  let out = "";
  for (const ch of text) {
    out += Object.hasOwn(table, ch) ? table[ch] : ch;
  }
  return out;
}

/**
 * Convert a single Standard Huiyang H++ syllable to IPA.
 *
 * @param {string} syllable A syllable such as `"tien1"`, `"ngid7"` or `"m1"`.
 * @param {"class" | "value" | "chao"} [toneStyle="class"] Tone rendering style:
 *   `"class"` keeps the tone number (`tʰien1`), `"value"` uses superscript
 *   tone values (`tʰien⁴⁴`), and `"chao"` uses Chao letters (`tʰien˦˦`).
 * @returns {string} The IPA representation, or `""` for blank input.
 * @throws {RangeError} If `toneStyle` is not one of the three supported styles.
 */
export function hppToIpa(syllable, toneStyle = "class") {
  if (!TONE_STYLES.has(toneStyle)) {
    throw new RangeError(
      `Unsupported toneStyle ${JSON.stringify(toneStyle)}; expected 'class', 'value', or 'chao'`,
    );
  }

  const characters = Array.from(String(syllable).trim());
  if (characters.length === 0) {
    return "";
  }

  let tone = "";
  let base;
  const last = characters[characters.length - 1];
  if (PYTHON_DIGIT.test(last)) {
    tone = last;
    base = characters.slice(0, -1).join("");
  } else {
    base = characters.join("");
  }

  let segment;
  if (base === "m") {
    segment = "m̩";
  } else if (base === "n") {
    segment = "n̩";
  } else if (base === "ng") {
    segment = "ŋ̍";
  } else {
    let onset = "";
    let rest = base;
    for (const [hppOnset, ipaOnset] of ONSETS) {
      if (rest.startsWith(hppOnset)) {
        onset = ipaOnset;
        rest = rest.slice(hppOnset.length);
        break;
      }
    }

    let coda = "";
    for (const [hppCoda, ipaCoda] of CODAS) {
      if (rest.endsWith(hppCoda) && Array.from(rest).length > hppCoda.length) {
        coda = ipaCoda;
        rest = rest.slice(0, -hppCoda.length);
        break;
      }
    }

    const nucleus = rest.replaceAll("ii", "ɿ");
    segment = onset + nucleus + coda;
  }

  if (tone === "") {
    return segment;
  }
  if (toneStyle === "class") {
    return segment + tone;
  }

  const toneValue = Object.hasOwn(HUIYANG_TONE_VALUES, tone)
    ? HUIYANG_TONE_VALUES[tone]
    : "";
  if (toneValue === "") {
    return segment + tone;
  }
  if (toneStyle === "value") {
    return segment + translate(toneValue, SUPERSCRIPT);
  }
  return segment + translate(toneValue, CHAO);
}

/** Backward-compatible alias for {@link hppToIpa}. */
export const hpsToIpa = hppToIpa;
