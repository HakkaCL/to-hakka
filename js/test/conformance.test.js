/**
 * Cross-language conformance tests for `to-hakka`.
 *
 * The fixture is the shared Python/JS/Rust specification file:
 * `spec/g2p_vectors.json` in the repository root. Every case is checked
 * against every exported conversion surface, including candidate lists,
 * custom entries, null deletion, Unicode code-point handling, and the CLI.
 */

import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import ToHakkaAPI, {
  HUIYANG_TONE_VALUES,
  ToHakka,
  VERSION,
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
} from "../src/index.js";

const TEST_DIR = dirname(fileURLToPath(import.meta.url));
const PACKAGE_DIR = resolve(TEST_DIR, "..");
const SPEC_PATH = resolve(PACKAGE_DIR, "../spec/g2p_vectors.json");
const CLI_PATH = resolve(PACKAGE_DIR, "bin/to-hakka.js");

const spec = JSON.parse(readFileSync(SPEC_PATH, "utf8"));

/**
 * Expected `getHakkaCandidates` output for every specification input. These
 * values come from the shared Python reference; they also exercise word
 * variants (e.g. 食, 好, 聽, 話) and word-level readings (分數, 發夢).
 */
const CANDIDATE_EXPECTATIONS = {
  "𠊎係客家人": [
    ["𠊎", ["ngai2"]],
    ["係", ["he5"]],
    ["客", ["hag7"]],
    ["家", ["ga1"]],
    ["人", ["ngin2"]],
  ],
  日頭月光: [
    ["日", ["ngid7"]],
    ["頭", ["teu2"]],
    ["月", ["ngied8"]],
    ["光", ["gong1"]],
  ],
  日头月光: [
    ["日", ["ngid7"]],
    ["头", ["teu2"]],
    ["月", ["ngied8"]],
    ["光", ["gong1"]],
  ],
  "日頭，食飯！": [
    ["日", ["ngid7"]],
    ["頭", ["teu2"]],
    ["，", []],
    ["食", ["sid8", "ci5"]],
    ["飯", ["fan5"]],
    ["！", []],
  ],
  發夢: [
    ["發", ["bod7", "fad7"]],
    ["夢", ["mung5"]],
  ],
  發燒: [
    ["發", ["fad7", "bod7"]],
    ["燒", ["sau1"]],
  ],
  發: [["發", ["fad7", "bod7"]]],
  分數: [
    ["分", ["fun5", "fun1", "bin1", "bun1"]],
    ["數", ["su5"]],
  ],
  分辨: [
    ["分", ["fun1", "fun5", "bin1", "bun1"]],
    ["辨", ["pien5"]],
  ],
  分: [["分", ["fun1", "fun5", "bin1", "bun1"]]],
  歐洲: [
    ["歐", ["eu1"]],
    ["洲", ["ziu1"]],
  ],
  欧洲: [
    ["欧", ["eu1"]],
    ["洲", ["ziu1"]],
  ],
  唔好食: [
    ["唔", ["m1"]],
    ["好", ["hau3", "hau5"]],
    ["食", ["sid8", "ci5"]],
  ],
  你聽我講: [
    ["你", ["ni3"]],
    ["聽", ["tang5", "tin5", "in3"]],
    ["我", ["ngo1"]],
    ["講", ["gong3"]],
  ],
  腦袋老人藍天南面: [
    ["腦", ["nau3"]],
    ["袋", ["toi5"]],
    ["老", ["lau3", "lau5"]],
    ["人", ["ngin2"]],
    ["藍", ["lam2"]],
    ["天", ["tien1"]],
    ["南", ["nam2"]],
    ["面", ["mien5"]],
  ],
  豬書頭狗病: [
    ["豬", ["zu1"]],
    ["書", ["su1"]],
    ["頭", ["teu2"]],
    ["狗", ["geu3"]],
    ["病", ["piang5"]],
  ],
  "Hello 客家話 123！": [
    ["H", []],
    ["e", []],
    ["l", []],
    ["l", []],
    ["o", []],
    [" ", []],
    ["客", ["hag7"]],
    ["家", ["ga1"]],
    ["話", ["va5", "fa5"]],
    [" ", []],
    ["1", []],
    ["2", []],
    ["3", []],
    ["！", []],
  ],
};

function runCli(...args) {
  return spawnSync(process.execPath, [CLI_PATH, ...args], {
    encoding: "utf8",
  });
}

test("fixture contains all 81 G2P vectors and the custom vector", () => {
  assert.equal(spec.cases.length, 81);
  assert.equal(spec.custom_cases.length, 1);
});

test("all G2P vectors match every conformance field", async (t) => {
  for (const [index, vector] of spec.cases.entries()) {
    await t.test(`case ${index + 1}: ${vector.input}`, () => {
      assert.equal(getHakka(vector.input), vector.hakka, "hakka");
      assert.equal(getHakkaText(vector.input), vector.hakka_text, "hakka_text");
      assert.deepEqual(getHakkaList(vector.input), vector.hakka_list, "hakka_list");

      assert.equal(getIpa(vector.input, "class"), vector.ipa_class, "ipa_class");
      assert.equal(getIpa(vector.input, "value"), vector.ipa_value, "ipa_value");
      assert.equal(getIpa(vector.input, "chao"), vector.ipa_chao, "ipa_chao");

      // `toneStyle` must also work through the instance and list APIs.
      const converter = new ToHakka();
      assert.deepEqual(converter.getHakkaList(vector.input), vector.hakka_list);
      assert.equal(converter.getIpa(vector.input, "value"), vector.ipa_value);
      for (const [pairIndex, [ch, pron]] of getIpaList(
        vector.input,
        "chao",
      ).entries()) {
        assert.equal(ch, vector.hakka_list[pairIndex][0]);
        const hpp = vector.hakka_list[pairIndex][1];
        assert.equal(pron, hpp === null ? null : hppToIpa(hpp, "chao"));
      }
    });
  }
});

test("all G2P vectors match getHakkaCandidates", async (t) => {
  for (const [index, vector] of spec.cases.entries()) {
    await t.test(`candidates ${index + 1}: ${vector.input}`, () => {
      const candidates = getHakkaCandidates(vector.input);
      if (Object.hasOwn(CANDIDATE_EXPECTATIONS, vector.input)) {
        assert.deepEqual(candidates, CANDIDATE_EXPECTATIONS[vector.input]);
      }

      // Candidate structure must always agree with the primary list.
      assert.equal(candidates.length, vector.hakka_list.length);
      for (const [pairIndex, [ch, pron]] of vector.hakka_list.entries()) {
        const [candidateChar, candidateProns] = candidates[pairIndex];
        assert.equal(candidateChar, ch);
        assert.ok(Array.isArray(candidateProns));
        assert.equal(new Set(candidateProns).size, candidateProns.length);
        if (pron === null) {
          assert.deepEqual(candidateProns, []);
        } else {
          assert.equal(candidateProns[0], pron);
        }
      }
    });
  }
});

test("custom_cases: customize applies overrides without mutating defaults", () => {
  for (const customCase of spec.custom_cases) {
    const converter = customize(customCase.overrides);
    assert.ok(converter instanceof ToHakka);
    assert.equal(converter.getHakka(customCase.input), customCase.hakka);
    assert.equal(
      customize(customCase.overrides).getHakka(customCase.input),
      customCase.hakka,
    );
  }

  // The default converter still uses the built-in readings.
  assert.equal(getHakka("唔係客家話"), "m1 he5 hag7 ga1 va5");
});

test("customize supports null deletion for words and characters", () => {
  const withoutWord = customize({ 發夢: null });
  assert.equal(withoutWord.getHakka("發夢"), "fad7 mung5");
  assert.deepEqual(withoutWord.getHakkaCandidates("發夢"), [
    ["發", ["fad7", "bod7"]],
    ["夢", ["mung5"]],
  ]);

  const withoutChar = customize({ 發: null });
  assert.equal(withoutChar.getHakka("發"), "");
  assert.equal(withoutChar.getHakkaText("發"), "發");
  assert.deepEqual(withoutChar.getHakkaCandidates("發"), [["發", []]]);

  // Null deletion is chainable and does not affect the parent converter.
  // As in the reference implementation, deleting an overridden character
  // removes the entry entirely rather than restoring the original reading.
  const custom = customize({ 唔: "m2" });
  const removed = custom.customize({ 唔: null });
  assert.equal(custom.getHakka("唔"), "m2");
  assert.equal(removed.getHakka("唔"), "");
  assert.equal(getHakka("唔"), "m1");
});

test("customize replaces existing word variants and accepts arrays/Map", () => {
  const replaced = customize({ 一刻: "id7 ked7" });
  assert.deepEqual(replaced.getHakkaCandidates("一刻"), [
    ["一", ["id7"]],
    ["刻", ["ked7", "kad7"]],
  ]);

  const fromArray = customize({ 唔: ["m2", "m1"] });
  assert.deepEqual(fromArray.getHakkaCandidates("唔"), [["唔", ["m2", "m1"]]]);

  const fromMap = customize(new Map([["客家話", "hag7 ga1 fa5"]]));
  assert.equal(fromMap.getHakka("客家話"), "hag7 ga1 fa5");

  // A single-character custom word is treated as a character entry.
  assert.equal(customize({ 客: "kag7" }).getHakka("客"), "kag7");
});

test("Unicode astral characters are handled as single code points", () => {
  assert.deepEqual(getHakkaList("𠊎"), [["𠊎", "ngai2"]]);
  assert.equal(getHakkaText("𠊎"), "𠊎(ngai2)");
  assert.deepEqual(getHakkaCandidates("𠊎"), [["𠊎", ["ngai2"]]]);

  // A custom astral word must be segmented by code points, not UTF-16 units.
  const converter = new ToHakka({
    chars: { "𠊎": ["a1"], 係: ["b1"] },
    words: { "𠊎係": "ngai2 he5" },
  });
  assert.equal(converter.getHakka("𠊎係"), "ngai2 he5");
  assert.deepEqual(converter.getHakkaCandidates("𠊎係"), [
    ["𠊎", ["ngai2", "a1"]],
    ["係", ["he5", "b1"]],
  ]);

  // The Python-style positional constructor and single character tables work.
  const positional = new ToHakka(
    { "𠊎": ["a1"], 係: ["b1"] },
    { "𠊎係": "ngai2 he5" },
    {},
  );
  assert.equal(positional.getHakka("𠊎係"), "ngai2 he5");

  const tableOnly = new ToHakka({ 客: ["kag7"] });
  assert.equal(tableOnly.getHakka("客"), "kag7");

  const mapOnly = new ToHakka(new Map([["客", ["kag7"]]]));
  assert.equal(mapOnly.getHakka("客"), "kag7");
});

test("H++ to IPA formatting covers tones and syllabic nasals", () => {
  assert.deepEqual(HUIYANG_TONE_VALUES, {
    1: "44",
    2: "11",
    3: "31",
    5: "53",
    7: "1",
    8: "5",
  });

  assert.equal(hppToIpa("tien1"), "tʰien1");
  assert.equal(hppToIpa("ngid7"), "ŋit7");
  assert.equal(hppToIpa("tien1", "value"), "tʰien⁴⁴");
  assert.equal(hppToIpa("tien1", "chao"), "tʰien˦˦");
  assert.equal(hppToIpa("m1"), "m̩1");
  assert.equal(hppToIpa("n3", "value"), "n̩³¹");
  assert.equal(hppToIpa("ng2", "chao"), "ŋ̍˩˩");
  assert.equal(hppToIpa("  "), "");
  assert.equal(hppToIpa("a9"), "a9");
  assert.throws(() => hppToIpa("a1", "bogus"), RangeError);
});

test("default export exposes the complete API", () => {
  assert.equal(ToHakkaAPI.VERSION, VERSION);
  assert.equal(ToHakkaAPI.getHakka, getHakka);
  assert.equal(ToHakkaAPI.getHakkaText, getHakkaText);
  assert.equal(ToHakkaAPI.getHakkaList, getHakkaList);
  assert.equal(ToHakkaAPI.getHakkaCandidates, getHakkaCandidates);
  assert.equal(ToHakkaAPI.getIpa, getIpa);
  assert.equal(ToHakkaAPI.hppToIpa, hppToIpa);
  assert.equal(ToHakkaAPI.ToHakka, ToHakka);
  assert.equal(ToHakkaAPI.customize, customize);
  assert.equal(ToHakkaAPI.getHakka("𠊎係客家人"), "ngai2 he5 hag7 ga1 ngin2");
});

test("CLI: --inline H++ output matches the library", () => {
  const text = "𠊎係客家人，今日食飯！";
  const result = runCli(text, "--inline");
  assert.equal(result.status, 0, result.stderr);
  assert.equal(result.stderr, "");
  assert.equal(result.stdout, `${getHakkaText(text)}\n`);
  assert.equal(
    result.stdout,
    "𠊎(ngai2)係(he5)客(hag7)家(ga1)人(ngin2)，今(gim1)日(ngid7)食(sid8)飯(fan5)！\n",
  );
});

test("CLI: --format and --json modes", async (t) => {
  await t.test("ipa-value", () => {
    const result = runCli("日頭月光", "--format", "ipa-value");
    assert.equal(result.status, 0, result.stderr);
    assert.equal(result.stdout, `${getIpa("日頭月光", "value")}\n`);
    assert.equal(result.stdout, "ŋit¹ tʰeu¹¹ ŋiet⁵ koŋ⁴⁴\n");
  });

  await t.test("ipa-chao with --inline", () => {
    const text = "唔好食";
    const result = runCli(text, "--inline", "--format", "ipa-chao");
    assert.equal(result.status, 0, result.stderr);
    assert.equal(result.stdout, `${getIpaText(text, "chao")}\n`);
  });

  await t.test("--json H++", () => {
    const text = "日頭月光";
    const result = runCli(text, "--json");
    assert.equal(result.status, 0, result.stderr);
    const expected = getHakkaList(text).map(([char, pron]) => ({ char, pron }));
    assert.deepEqual(JSON.parse(result.stdout), expected);
    assert.equal(result.stdout, `${JSON.stringify(expected, null, 2)}\n`);
  });

  await t.test("--json IPA", () => {
    const text = "日頭月光";
    const result = runCli(text, "--json", "--format", "ipa-value");
    assert.equal(result.status, 0, result.stderr);
    const expected = getIpaList(text, "value").map(([char, pron]) => ({
      char,
      pron,
    }));
    assert.deepEqual(JSON.parse(result.stdout), expected);
  });

  await t.test("--version and --help", () => {
    const version = runCli("--version");
    assert.equal(version.status, 0);
    assert.equal(version.stdout, `to-hakka ${VERSION}\n`);

    const help = runCli("--help");
    assert.equal(help.status, 0);
    assert.match(help.stdout, /^usage: to-hakka/);
  });

  await t.test("invalid invocations exit with status 2", () => {
    const missing = runCli();
    assert.equal(missing.status, 2);
    assert.match(missing.stderr, /required: text/);

    const badFormat = runCli("客", "--format", "nope");
    assert.equal(badFormat.status, 2);
    assert.match(badFormat.stderr, /invalid choice/);

    const unknown = runCli("客", "--bogus");
    assert.equal(unknown.status, 2);
    assert.match(unknown.stderr, /unrecognized arguments/);
  });
});

test("Phase 2: extended H++ IPA, narrow, stripTone, and applyNlFuzzy", () => {
  assert.equal(hppToIpa("tien1*2", "value"), "tʰien¹¹");
  assert.equal(hppToIpa("tien1*", "chao"), "tʰien˦˦");
  assert.equal(hppToIpa("tien01", "value"), "tʰien01");
  assert.equal(hppToIpa("tien53", "chao"), "tʰien˥˧");
  assert.equal(hppToIpa("'iu1", "class"), "ʔiu1");
  assert.equal(hppToIpa("sann1", "class"), "sa\u03031");
  assert.equal(hppToIpa("mh1", "value"), "m̩ʔ⁴⁴");
  assert.equal(hppToIpa("1", "class"), "1");
  assert.equal(hppToIpa("ngid7", "value", { narrow: true }), "ɲit̚¹");
  assert.equal(hppToIpa("hag7", "value", { narrow: true }), "hak̚¹");
  assert.equal(hppToIpa("gi1", "class", { narrow: true }), "ci1");
  assert.equal(hppToIpa("hi5", "class", { narrow: true }), "çi5");
  assert.equal(hppToIpa("ngid7", { toneStyle: "value", narrow: true }), "ɲit̚¹");
  assert.equal(stripTone("tien1*2"), "tien");
  assert.equal(stripTone("1"), "1");
  assert.equal(applyNlFuzzy("nau3"), "lau3");
  assert.equal(applyNlFuzzy("ngin2"), "ngin2");
  assert.equal(applyNlFuzzy("n3"), "n3");
  assert.equal(
    getHakka("腦袋老人藍天南面", { nlFuzzy: true }),
    "lau3 toi5 lau3 ngin2 lam2 tien1 lam2 mien5",
  );
});

test("Phase 2: getHakkaTokens provenance and getRubyHtml escaping", () => {
  const custom = customize({ 測試詞: "ced7 ci5 cu2", "𠊎": "ngai2" });
  const tokens = custom.getHakkaTokens("日頭食邨飆測試詞𠊎！");
  const byText = Object.fromEntries(tokens.map((tok) => [tok.text, tok.source]));
  assert.equal(byText["日頭"], "word");
  assert.equal(byText["食"], "char");
  assert.equal(byText["邨"], "variant");
  assert.equal(byText["飆"], "predicted");
  assert.equal(byText["測試詞"], "custom");
  assert.equal(byText["𠊎"], "custom");
  assert.equal(byText["！"], "oov");

  assert.equal(
    getRubyHtml("日頭<b>&\"'</b>"),
    "<ruby>日<rt>ngid7</rt></ruby><ruby>頭<rt>teu2</rt></ruby>&lt;b&gt;&amp;&quot;&#x27;&lt;/b&gt;",
  );
  assert.equal(
    getRubyHtml("日頭", { toneless: true }),
    "<ruby>日<rt>ngid</rt></ruby><ruby>頭<rt>teu</rt></ruby>",
  );
  assert.equal(ToHakkaAPI.getHakkaTokens, getHakkaTokens);
  assert.equal(ToHakkaAPI.getRubyHtml, getRubyHtml);
});

test("Phase 2: CLI --stdin, --format ruby|toneless, --nl-fuzzy, --narrow, --tokens", () => {
  const ruby = runCli("日頭", "--format", "ruby");
  assert.equal(ruby.status, 0, ruby.stderr);
  assert.equal(ruby.stdout, "<ruby>日<rt>ngid7</rt></ruby><ruby>頭<rt>teu2</rt></ruby>\n");

  const toneless = runCli("日頭月光", "--format", "toneless");
  assert.equal(toneless.status, 0, toneless.stderr);
  assert.equal(toneless.stdout, "ngid teu ngied gong\n");

  const fuzzy = runCli("腦袋人", "--nl-fuzzy");
  assert.equal(fuzzy.status, 0, fuzzy.stderr);
  assert.equal(fuzzy.stdout, "lau3 toi5 ngin2\n");

  const narrow = runCli("日", "--format", "ipa-value", "--narrow");
  assert.equal(narrow.status, 0, narrow.stderr);
  assert.equal(narrow.stdout, "ɲit̚¹\n");

  const toks = runCli("日頭！", "--json", "--tokens");
  assert.equal(toks.status, 0, toks.stderr);
  assert.deepEqual(JSON.parse(toks.stdout).map((item) => item.source), ["word", "oov"]);

  const piped = spawnSync(process.execPath, [CLI_PATH, "--stdin", "--format", "toneless"], {
    input: "日頭\n食飯\n",
    encoding: "utf8",
  });
  assert.equal(piped.status, 0, piped.stderr);
  assert.equal(piped.stdout, "ngid teu\nsid fan\n");
});
