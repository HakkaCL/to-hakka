/**
 * Public entry point for `to-hakka`.
 *
 * Standard Huiyang Hakka conversion between Chinese text,
 * H++ romanization, and IPA.
 */

import {
  HUIYANG_TONE_VALUES,
  applyNlFuzzy,
  hppToIpa,
  stripTone,
} from "./ipa.js";
import {
  ToHakka,
  customize,
  getHakka,
  getHakkaCandidates,
  getHakkaList,
  getHakkaText,
  getHakkaTokens,
  getIpa,
  getIpaList,
  getIpaText,
  getRubyHtml,
} from "./converter.js";

/** Package version, kept in sync with `package.json`. */
export const VERSION = "0.2.1";

const ToHakkaAPI = Object.freeze({
  VERSION,
  HUIYANG_TONE_VALUES,
  ToHakka,
  hppToIpa,
  stripTone,
  applyNlFuzzy,
  getHakkaTokens,
  getHakkaList,
  getHakkaText,
  getHakka,
  getRubyHtml,
  getHakkaCandidates,
  getIpaList,
  getIpaText,
  getIpa,
  customize,
});

export {
  HUIYANG_TONE_VALUES,
  ToHakka,
  applyNlFuzzy,
  customize,
  getHakka,
  getHakkaCandidates,
  getHakkaList,
  getHakkaText,
  getHakkaTokens,
  getIpa,
  getIpaList,
  getIpaText,
  getRubyHtml,
  hppToIpa,
  stripTone,
};

export default ToHakkaAPI;
