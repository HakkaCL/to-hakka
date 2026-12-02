#!/usr/bin/env node

/**
 * Command-line interface for `to-hakka`.
 *
 * Usage:
 *   to-hakka "𠊎係客家人" --inline
 *   to-hakka "日頭月光" --format ipa-value
 *   to-hakka "日頭月光" --json
 */

import process from "node:process";

import {
  VERSION,
  getHakka,
  getHakkaList,
  getHakkaText,
  getIpa,
  getIpaList,
  getIpaText,
} from "../src/index.js";

const FORMATS = new Set(["hpp", "hps", "ipa", "ipa-value", "ipa-chao"]);
const IPA_STYLES = {
  ipa: "class",
  "ipa-value": "value",
  "ipa-chao": "chao",
};

const HELP = `usage: to-hakka [-h] [--version] [--inline]
                 [--format {hpp,hps,ipa,ipa-value,ipa-chao}] [--json]
                 text

Convert Chinese text to Standard Huiyang Hakka (H++ / IPA).

positional arguments:
  text                  Input Chinese text (Traditional or Simplified)

options:
  -h, --help            show this help message and exit
  --version             show program's version number and exit
  --inline              annotate characters inline
  --format {hpp,hps,ipa,ipa-value,ipa-chao}
                        output phonetic format (default: hpp)
  --json                output JSON token list
`;

function fail(message) {
  process.stderr.write(`to-hakka: error: ${message}\n`);
  process.exitCode = 2;
}

function parseArguments(argv) {
  let inline = false;
  let json = false;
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

    if (argument === "--inline") {
      inline = true;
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
      error: `argument --format: invalid choice: '${format}' (choose from 'hpp', 'hps', 'ipa', 'ipa-value', 'ipa-chao')`,
    };
  }

  if (text === null) {
    return { error: "the following arguments are required: text" };
  }

  return { inline, json, format, text };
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

  const { inline, json, format, text } = parsed;
  const ipaStyle = Object.hasOwn(IPA_STYLES, format) ? IPA_STYLES[format] : null;

  if (json) {
    const pairs =
      ipaStyle === null
        ? getHakkaList(text)
        : getIpaList(text, ipaStyle);
    const tokens = pairs.map(([char, pron]) => ({ char, pron }));
    process.stdout.write(`${JSON.stringify(tokens, null, 2)}\n`);
    return 0;
  }

  let output;
  if (ipaStyle === null) {
    output = inline ? getHakkaText(text) : getHakka(text);
  } else {
    output = inline
      ? getIpaText(text, ipaStyle)
      : getIpa(text, ipaStyle);
  }
  process.stdout.write(`${output}\n`);
  return 0;
}

process.exitCode = main(process.argv.slice(2));
