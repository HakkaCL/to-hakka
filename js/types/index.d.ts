/**
 * Type declarations for `to-hakka`.
 *
 * Standard Huiyang Hakka conversion between Chinese text,
 * H++ romanization, and IPA.
 */

/** Tone rendering style accepted by the IPA helpers. */
export type ToneStyle = "class" | "value" | "chao";

/** A character paired with its primary pronunciation (or `null`). */
export type HakkaPair = [char: string, pronunciation: string | null];

/** A character paired with all of its candidate pronunciations. */
export type HakkaCandidatePair = [char: string, candidates: string[]];

/**
 * A custom entry value.
 *
 * - `string`: a single H++ pronunciation (syllables separated by spaces).
 * - `string[]`: multiple pronunciations; the first is primary.
 * - `null` / `undefined`: remove the entry.
 */
export type CustomEntryValue =
  | string
  | readonly string[]
  | null
  | undefined;

/** Custom entries may be supplied as a plain object or a `Map`. */
export type CustomEntries =
  | Readonly<Record<string, CustomEntryValue>>
  | ReadonlyMap<string, CustomEntryValue>;

/** Character table source: H++ readings keyed by character. */
export type CharTable =
  | Readonly<Record<string, string | readonly string[]>>
  | ReadonlyMap<string, string | readonly string[]>;

/** Word table source: readings keyed by word. */
export type WordTable =
  | Readonly<Record<string, string | readonly string[]>>
  | ReadonlyMap<string, string | readonly string[]>;

/** Extra word variants keyed by word (the first entry is primary). */
export type WordVariantTable =
  | Readonly<Record<string, string | readonly string[]>>
  | ReadonlyMap<string, string | readonly string[]>;

/** Simplified-to-traditional single-character map. */
export type SimpTradTable =
  | Readonly<Record<string, string>>
  | ReadonlyMap<string, string>;

/** Options accepted by the {@link ToHakka} constructor. */
export interface ToHakkaOptions {
  /**
   * Character table. Providing this replaces the built-in character table.
   */
  chars?: CharTable;
  /**
   * Word table. Providing this replaces the built-in word table.
   */
  words?: WordTable;
  /**
   * Extra word variants. These are appended to / merged with the word table.
   */
  wordVariants?: WordVariantTable;
  /**
   * Simplified-to-traditional map. Providing this replaces the built-in map.
   */
  simpTrad?: SimpTradTable;
}

/** Huiyang tone-class to tone-value mapping (`1 -> "44"`, etc.). */
export declare const HUIYANG_TONE_VALUES: Readonly<
  Record<"1" | "2" | "3" | "5" | "7" | "8", string>
>;

/** Package version. */
export declare const VERSION: "0.1.1";

/**
 * Convert a single Standard Huiyang H++ syllable to IPA.
 *
 * @param syllable A syllable such as `"tien1"`, `"ngid7"`, or `"m1"`.
 * @param toneStyle `"class"` (default) keeps tone numbers, `"value"` emits
 *   superscript tone values, and `"chao"` emits Chao tone letters.
 * @throws {RangeError} If `toneStyle` is not supported.
 */
export declare function hppToIpa(
  syllable: string,
  toneStyle?: ToneStyle,
): string;

/** Backward-compatible alias of {@link hppToIpa}. */
export declare const hpsToIpa: typeof hppToIpa;

/**
 * Standard Huiyang Hakka text-to-romanization converter.
 *
 * Instances are immutable; {@link ToHakka.customize} returns a new converter.
 */
export declare class ToHakka {
  constructor();
  constructor(options?: ToHakkaOptions);
  constructor(
    chars: CharTable,
    words?: WordTable,
    simpTrad?: SimpTradTable,
  );

  /**
   * Return a new converter with custom word/character overrides applied.
   *
   * Use `null` or `undefined` as a value to remove an entry.
   */
  customize(entries: CustomEntries): ToHakka;

  /** Convert text into per-character candidate pronunciation pairs. */
  getHakkaCandidates(text: string): HakkaCandidatePair[];

  /** Convert text into per-character primary pronunciation pairs. */
  getHakkaList(text: string): HakkaPair[];

  /**
   * Annotate text inline with H++ readings:
   * `今(gim1)日(ngid7)`.
   */
  getHakkaText(text: string): string;

  /** Return space-separated H++ syllables for recognized characters. */
  getHakka(text: string): string;

  /** Convert text into per-character IPA pairs. */
  getIpaList(text: string, toneStyle?: ToneStyle): HakkaPair[];

  /** Annotate text inline with IPA readings: `今[kim⁴⁴]日[ŋit¹]`. */
  getIpaText(text: string, toneStyle?: ToneStyle): string;

  /** Return space-separated IPA syllables for recognized characters. */
  getIpa(text: string, toneStyle?: ToneStyle): string;
}

/** Convert text into per-character candidate pronunciation pairs. */
export declare function getHakkaCandidates(text: string): HakkaCandidatePair[];

/** Convert text into per-character primary pronunciation pairs. */
export declare function getHakkaList(text: string): HakkaPair[];

/** Annotate text inline with H++ readings. */
export declare function getHakkaText(text: string): string;

/** Return space-separated H++ syllables for recognized characters. */
export declare function getHakka(text: string): string;

/** Convert text into per-character IPA pairs. */
export declare function getIpaList(
  text: string,
  toneStyle?: ToneStyle,
): HakkaPair[];

/** Annotate text inline with IPA readings. */
export declare function getIpaText(
  text: string,
  toneStyle?: ToneStyle,
): string;

/** Return space-separated IPA syllables for recognized characters. */
export declare function getIpa(text: string, toneStyle?: ToneStyle): string;

/** Return a new converter with custom entries applied to the defaults. */
export declare function customize(entries: CustomEntries): ToHakka;

/** Shape of the default export. */
export interface ToHakkaAPI {
  readonly VERSION: typeof VERSION;
  readonly HUIYANG_TONE_VALUES: typeof HUIYANG_TONE_VALUES;
  readonly ToHakka: typeof ToHakka;
  readonly hppToIpa: typeof hppToIpa;
  readonly hpsToIpa: typeof hpsToIpa;
  readonly getHakkaList: typeof getHakkaList;
  readonly getHakkaText: typeof getHakkaText;
  readonly getHakka: typeof getHakka;
  readonly getHakkaCandidates: typeof getHakkaCandidates;
  readonly getIpaList: typeof getIpaList;
  readonly getIpaText: typeof getIpaText;
  readonly getIpa: typeof getIpa;
  readonly customize: typeof customize;
}

/** Default export object containing the full public API. */
declare const ToHakkaAPI: ToHakkaAPI;
export default ToHakkaAPI;
