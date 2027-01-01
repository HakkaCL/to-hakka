/**
 * Type declarations for `to-hakka`.
 *
 * Standard Huiyang Hakka conversion between Chinese text,
 * H++ romanization, and IPA.
 */

/** Tone rendering style accepted by the IPA helpers. */
export type ToneStyle = "class" | "value" | "chao";

/** Provenance source for a segmented token. */
export type TokenSource =
  | "word"
  | "char"
  | "variant"
  | "predicted"
  | "custom"
  | "oov";

/** A segmented token with readings and provenance source. */
export interface HakkaToken {
  text: string;
  prons: string[];
  source: TokenSource;
}

/** A character paired with its primary pronunciation (or `null`). */
export type HakkaPair = [char: string, pronunciation: string | null];

/** A character paired with all of its candidate pronunciations. */
export type HakkaCandidatePair = [char: string, candidates: string[]];

/** Options for H++ conversion methods. */
export interface HakkaOptions {
  nlFuzzy?: boolean;
  toneless?: boolean;
}

/** Options for `hppToIpa`. */
export interface HppToIpaOptions {
  toneStyle?: ToneStyle;
  narrow?: boolean;
}

/** Options for IPA conversion methods. */
export interface IpaOptions {
  toneStyle?: ToneStyle;
  narrow?: boolean;
  nlFuzzy?: boolean;
}

/** A custom entry value. */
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

/** Optional Viterbi word weights keyed by word. */
export type WordWeightTable =
  | Readonly<Record<string, number>>
  | ReadonlyMap<string, number>;

/** Simplified-to-traditional single-character map. */
export type SimpTradTable =
  | Readonly<Record<string, string>>
  | ReadonlyMap<string, string>;

/** Options accepted by the {@link ToHakka} constructor. */
export interface ToHakkaOptions {
  chars?: CharTable;
  words?: WordTable;
  wordVariants?: WordVariantTable;
  wordWeights?: WordWeightTable;
  simpTrad?: SimpTradTable;
  variantChars?: Iterable<string>;
  predictedChars?: Iterable<string>;
  nlFuzzy?: boolean;
  narrow?: boolean;
}

/** Huiyang tone-class to tone-value mapping (`1 -> "44"`, etc.). */
export declare const HUIYANG_TONE_VALUES: Readonly<
  Record<"1" | "2" | "3" | "5" | "7" | "8", string>
>;

/** Package version. */
export declare const VERSION: "0.2.1";

/** Remove trailing H++ tone/sandhi digits from a syllable. */
export declare function stripTone(syllable: string): string;

/** Fold leading `n-` (excluding `ng-` and syllabic `n`) to `l-`. */
export declare function applyNlFuzzy(syllable: string): string;

/**
 * Convert a single Standard Huiyang H++ syllable to IPA.
 *
 * @throws {RangeError} If `toneStyle` is not supported.
 */
export declare function hppToIpa(
  syllable: string,
  toneStyle?: ToneStyle | HppToIpaOptions,
  options?: { narrow?: boolean },
): string;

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

  customize(entries: CustomEntries): ToHakka;
  getHakkaTokens(text: string, options?: { nlFuzzy?: boolean }): HakkaToken[];
  getHakkaCandidates(
    text: string,
    options?: { nlFuzzy?: boolean },
  ): HakkaCandidatePair[];
  getHakkaList(text: string, options?: { nlFuzzy?: boolean }): HakkaPair[];
  getHakkaText(text: string, options?: { nlFuzzy?: boolean }): string;
  getHakka(text: string, options?: HakkaOptions): string;
  getRubyHtml(text: string, options?: HakkaOptions): string;
  getIpaList(
    text: string,
    toneStyle?: ToneStyle | IpaOptions,
    options?: { narrow?: boolean; nlFuzzy?: boolean },
  ): HakkaPair[];
  getIpaText(
    text: string,
    toneStyle?: ToneStyle | IpaOptions,
    options?: { narrow?: boolean; nlFuzzy?: boolean },
  ): string;
  getIpa(
    text: string,
    toneStyle?: ToneStyle | IpaOptions,
    options?: { narrow?: boolean; nlFuzzy?: boolean },
  ): string;
}

export declare function getHakkaTokens(
  text: string,
  options?: { nlFuzzy?: boolean },
): HakkaToken[];

export declare function getHakkaCandidates(
  text: string,
  options?: { nlFuzzy?: boolean },
): HakkaCandidatePair[];

export declare function getHakkaList(
  text: string,
  options?: { nlFuzzy?: boolean },
): HakkaPair[];

export declare function getHakkaText(
  text: string,
  options?: { nlFuzzy?: boolean },
): string;

export declare function getHakka(text: string, options?: HakkaOptions): string;

export declare function getRubyHtml(
  text: string,
  options?: HakkaOptions,
): string;

export declare function getIpaList(
  text: string,
  toneStyle?: ToneStyle | IpaOptions,
  options?: { narrow?: boolean; nlFuzzy?: boolean },
): HakkaPair[];

export declare function getIpaText(
  text: string,
  toneStyle?: ToneStyle | IpaOptions,
  options?: { narrow?: boolean; nlFuzzy?: boolean },
): string;

export declare function getIpa(
  text: string,
  toneStyle?: ToneStyle | IpaOptions,
  options?: { narrow?: boolean; nlFuzzy?: boolean },
): string;

export declare function customize(entries: CustomEntries): ToHakka;

/** Shape of the default export. */
export interface ToHakkaAPI {
  readonly VERSION: typeof VERSION;
  readonly HUIYANG_TONE_VALUES: typeof HUIYANG_TONE_VALUES;
  readonly ToHakka: typeof ToHakka;
  readonly hppToIpa: typeof hppToIpa;
  readonly stripTone: typeof stripTone;
  readonly applyNlFuzzy: typeof applyNlFuzzy;
  readonly getHakkaTokens: typeof getHakkaTokens;
  readonly getHakkaList: typeof getHakkaList;
  readonly getHakkaText: typeof getHakkaText;
  readonly getHakka: typeof getHakka;
  readonly getRubyHtml: typeof getRubyHtml;
  readonly getHakkaCandidates: typeof getHakkaCandidates;
  readonly getIpaList: typeof getIpaList;
  readonly getIpaText: typeof getIpaText;
  readonly getIpa: typeof getIpa;
  readonly customize: typeof customize;
}

declare const ToHakkaAPI: ToHakkaAPI;
export default ToHakkaAPI;
