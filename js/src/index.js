/**
 * Public entry point for `to-hakka`.
 *
 * Standard Huiyang Hakka conversion between Chinese text,
 * H++ romanization, and IPA.
 */

import {
  HUIYANG_TONE_VALUES,
  hppToIpa,
  hpsToIpa,
} from "./ipa.js";
import {
  ToHakka,
  customize,
  getHakka,
  getHakkaCandidates,
  getHakkaList,
  getHakkaText,
  getIpa,
  getIpaList,
  getIpaText,
} from "./converter.js";

/** Package version, kept in sync with `package.json`. */
export const VERSION = "0.1.1";

/**
 * The default export mirrors the named API so that both of these work:
 *
 * ```js
 * import ToHakkaAPI from "to-hakka";
 * import { getHakka } from "to-hakka";
 * ```
 */
const ToHakkaAPI = Object.freeze({
  VERSION,
  HUIYANG_TONE_VALUES,
  ToHakka,
  hppToIpa,
  hpsToIpa,
  getHakkaList,
  getHakkaText,
  getHakka,
  getHakkaCandidates,
  getIpaList,
  getIpaText,
  getIpa,
  customize,
});

export {
  HUIYANG_TONE_VALUES,
  ToHakka,
  customize,
  getHakka,
  getHakkaCandidates,
  getHakkaList,
  getHakkaText,
  getIpa,
  getIpaList,
  getIpaText,
  hppToIpa,
  hpsToIpa,
};

export default ToHakkaAPI;
