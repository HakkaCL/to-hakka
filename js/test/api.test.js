/**
 * Packaging and public-surface checks for the npm package.
 */

import assert from "node:assert/strict";
import { readFileSync, statSync } from "node:fs";
import { dirname, resolve } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const TEST_DIR = dirname(fileURLToPath(import.meta.url));
const PACKAGE_DIR = resolve(TEST_DIR, "..");
const packageJson = JSON.parse(
  readFileSync(resolve(PACKAGE_DIR, "package.json"), "utf8"),
);

test("package.json declares the expected npm metadata", () => {
  assert.equal(packageJson.name, "to-hakka");
  assert.equal(packageJson.version, "0.2.1");
  assert.equal(packageJson.type, "module");
  assert.equal(packageJson.license, "MIT");
  assert.equal(packageJson.main, "./src/index.js");
  assert.equal(packageJson.types, "./types/index.d.ts");
  assert.deepEqual(packageJson.bin, {
    "to-hakka": "./bin/to-hakka.js",
  });
  assert.deepEqual(packageJson.files, [
    "src",
    "types",
    "bin",
    "data/huiyang.json",
    "README.md",
  ]);
  assert.deepEqual(packageJson.scripts, {
    test: "node --test test/*.test.js",
  });
  assert.deepEqual(packageJson.repository, {
    type: "git",
    url: "https://github.com/HakkaCL/to-hakka.git",
    directory: "js",
  });
});

test("package has zero runtime dependencies", () => {
  assert.deepEqual(packageJson.dependencies, {});
});

test("declared entry files exist and the CLI is executable", () => {
  for (const relativePath of [
    packageJson.main,
    packageJson.types,
    packageJson.bin["to-hakka"],
    "./data/huiyang.json",
    "./src/ipa.js",
    "./src/converter.js",
    "./README.md",
  ]) {
    const absolutePath = resolve(PACKAGE_DIR, relativePath);
    assert.ok(statSync(absolutePath).isFile(), `${relativePath} is missing`);
  }

  const cliPath = resolve(PACKAGE_DIR, packageJson.bin["to-hakka"]);
  assert.match(readFileSync(cliPath, "utf8"), /^#!\/usr\/bin\/env node\n/);
  if (process.platform !== "win32") {
    assert.notEqual(statSync(cliPath).mode & 0o111, 0, "CLI is not executable");
  }
});

test("TypeScript declarations cover the public API", () => {
  const declarations = readFileSync(
    resolve(PACKAGE_DIR, packageJson.types),
    "utf8",
  );
  for (const name of [
    "ToneStyle",
    "TokenSource",
    "HakkaToken",
    "HakkaPair",
    "HakkaCandidatePair",
    "HakkaOptions",
    "HppToIpaOptions",
    "IpaOptions",
    "WordWeightTable",
    "ToHakkaOptions",
    "HUIYANG_TONE_VALUES",
    "VERSION",
    "hppToIpa",
    "stripTone",
    "applyNlFuzzy",
    "class ToHakka",
    "getHakkaTokens",
    "getHakkaList",
    "getHakkaText",
    "getHakkaCandidates",
    "getHakka",
    "getRubyHtml",
    "getIpaList",
    "getIpaText",
    "getIpa",
    "customize",
    "ToHakkaAPI",
    "export default",
  ]) {
    assert.match(declarations, new RegExp(name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")));
  }
});

test("package self-reference resolves through the exports map", async () => {
  const module = await import("to-hakka");
  assert.equal(module.VERSION, "0.2.1");
  assert.equal(module.default.VERSION, "0.2.1");
  assert.equal(module.getHakka("𠊎"), "ngai2");
  assert.equal(module.default.getHakka("𠊎"), "ngai2");
  assert.equal(typeof module.hppToIpa, "function");
});
