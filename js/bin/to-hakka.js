#!/usr/bin/env node

/**
 * Command-line interface for `to-hakka`.
 *
 * Usage:
 *   to-hakka "𠊎係客家人" --inline
 *   to-hakka "日頭月光" --format ipa-value
 *   to-hakka "日頭月光" --format ruby
 *   printf "日頭\n食飯\n" | to-hakka --stdin --format toneless
 *   to-hakka "日頭月光" --json --tokens
 */

import { readFileSync } from "node:fs";
import process from "node:process";

import {
  VERSION,
  getHakka,
  getHakkaList,
  getHakkaText,
  getHakkaTokens,
  getIpa,
  getIpaList,
  getIpaText,
  getRubyHtml,
  stripTone,
} from "../src/index.js";

const FORMATS = new Set(["hpp", "toneless", "ruby", "ipa", "ipa-value", "ipa-chao"]);
const IPA_STYLES = {
  ipa: "class",
  "ipa-value": "value",
  "ipa-chao": "chao",
};

const HELP = `usage: to-hakka [-h] [--version] [--stdin] [--inline]
                 [--format {hpp,toneless,ruby,ipa,ipa-value,ipa-chao}]
                 [--nl-fuzzy] [--narrow] [--tokens] [--json]
                 [text]

Convert Chinese text to Standard Huiyang Hakka (H++ / Ruby / IPA).

positional arguments:
  text                  Input Chinese text (Traditional or Simplified)

options:
  -h, --help            show this help message and exit
  --version             show program's version number and exit
  --stdin               read input text from stdin
  --inline              annotate characters inline
  --format {hpp,toneless,ruby,ipa,ipa-value,ipa-chao}
                        output phonetic format (default: hpp)
  --nl-fuzzy            fold leading n- (not ng-) to l-
  --narrow              use narrow IPA transcription
  --tokens              with --json, output segmented tokens with provenance source
  --json                output JSON token list
`;

function fail(message) {
  process.stderr.write(`to-hakka: error: ${message}\n`);
  process.exitCode = 2;
}

function parseArguments(argv) {
  let stdin = false;
  let inline = false;
  let json = false;
  let nlFuzzy = false;
  let narrow = false;
  let tokens = false;
  let format = "hpp";
  let text = null;
  let endOfOptions = false;

  for (let index = 0; index < argv.length; index += 1) {
    const argument = argv[index];

    if (endOfOptions) {
      if (text !== null) {
        return { error: `unrecognized arguments: ${argument}` };
      }
      text = argument;
      continue;
    }

    if (argument === "--") {
      endOfOptions = true;
      continue;
    }

    if (argument === "--version" || argument === "-V") {
      return { version: true };
    }

    if (argument === "--help" || argument === "-h") {
      return { help: true };
    }

    if (argument === "--stdin") {
      stdin = true;
      continue;
    }

    if (argument === "--inline") {
      inline = true;
      continue;
    }

    if (argument === "--nl-fuzzy") {
      nlFuzzy = true;
      continue;
    }

    if (argument === "--narrow") {
      narrow = true;
      continue;
    }

    if (argument === "--tokens") {
      tokens = true;
      continue;
    }

    if (argument === "--json") {
      json = true;
      continue;
    }

    if (argument === "--format") {
      index += 1;
      if (index >= argv.length) {
        return { error: "argument --format: expected one argument" };
      }
      format = argv[index];
      continue;
    }

    if (argument.startsWith("--format=")) {
      format = argument.slice("--format=".length);
      continue;
    }

    if (argument.startsWith("-") && argument !== "-") {
      return { error: `unrecognized arguments: ${argument}` };
    }

    if (text !== null) {
      return { error: `unrecognized arguments: ${argument}` };
    }
    text = argument;
  }

  if (!FORMATS.has(format)) {
    return {
      error: `argument --format: invalid choice: '${format}' (choose from 'hpp', 'toneless', 'ruby', 'ipa', 'ipa-value', 'ipa-chao')`,
    };
  }

  if (text === null && !stdin) {
    return { error: "the following arguments are required: text" };
  }

  return { stdin, inline, json, nlFuzzy, narrow, tokens, format, text };
}

function renderText(text, { format, inline, nlFuzzy, narrow }) {
  if (format === "hpp") {
    return inline
      ? getHakkaText(text, { nlFuzzy })
      : getHakka(text, { nlFuzzy });
  }
  if (format === "toneless") {
    if (inline) {
      let out = "";
      for (const [ch, pron] of getHakkaList(text, { nlFuzzy })) {
        out += pron === null ? ch : `${ch}(${stripTone(pron)})`;
      }
      return out;
    }
    return getHakka(text, { nlFuzzy, toneless: true });
  }
  if (format === "ruby") {
    return getRubyHtml(text, { nlFuzzy });
  }
  const ipaStyle = IPA_STYLES[format];
  return inline
    ? getIpaText(text, ipaStyle, { narrow, nlFuzzy })
    : getIpa(text, ipaStyle, { narrow, nlFuzzy });
}

function renderJson(text, { format, nlFuzzy, narrow, tokens }) {
  if (tokens) {
    return JSON.stringify(getHakkaTokens(text, { nlFuzzy }), null, 2);
  }
  let pairs;
  if (format === "hpp" || format === "ruby") {
    pairs = getHakkaList(text, { nlFuzzy });
  } else if (format === "toneless") {
    pairs = getHakkaList(text, { nlFuzzy }).map(([ch, pron]) => [
      ch,
      pron === null ? null : stripTone(pron),
    ]);
  } else {
    pairs = getIpaList(text, IPA_STYLES[format], { narrow, nlFuzzy });
  }
  const items = pairs.map(([char, pron]) => ({ char, pron }));
  return JSON.stringify(items, null, 2);
}

function main(argv) {
  const parsed = parseArguments(argv);

  if (parsed.help) {
    process.stdout.write(HELP);
    return 0;
  }

  if (parsed.version) {
    process.stdout.write(`to-hakka ${VERSION}\n`);
    return 0;
  }

  if (parsed.error) {
    fail(parsed.error);
    return 2;
  }

  if (parsed.stdin) {
    const raw = readFileSync(0, "utf8");
    if (parsed.json) {
      const text = raw.replace(/\r?\n$/, "");
      process.stdout.write(`${renderJson(text, parsed)}\n`);
      return 0;
    }
    if (raw !== "") {
      const stripped = raw.replace(/\r?\n$/, "");
      const lines = stripped.split(/\r?\n/);
      for (const line of lines) {
        process.stdout.write(`${renderText(line, parsed)}\n`);
      }
    }
    return 0;
  }

  if (parsed.json) {
    process.stdout.write(`${renderJson(parsed.text, parsed)}\n`);
    return 0;
  }

  process.stdout.write(`${renderText(parsed.text, parsed)}\n`);
  return 0;
}

process.exitCode = main(process.argv.slice(2));
