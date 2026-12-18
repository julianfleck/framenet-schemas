"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const { execFileSync } = require("node:child_process");
const { schemas, manifest } = require("framenet-schemas");
const examples = require("./examples.json");

assert.deepStrictEqual(Object.keys(examples), Object.keys(schemas));
for (const [file, digest] of Object.entries(manifest.checksums)) {
  if (file.endsWith(".py")) continue;
  const source = file.endsWith(".json") ? "src/framenet_schemas/" + file : file;
  assert.equal(crypto.createHash("sha256").update(fs.readFileSync(source)).digest("hex"), digest);
}

// Compile literal records, without type assertions or an untyped JSON.parse.
// @ts-expect-error fails the build if a forbidden example ever becomes legal.
const work = fs.mkdtempSync(path.join(process.cwd(), ".check-"));
try {
  const input = path.join(work, "examples.ts");
  fs.writeFileSync(input, [
    'import type { FrameTypes, Commerce_buy, Adducing, Amalgamation, Hunting } from "framenet-schemas";',
    "const examples: FrameTypes = " + JSON.stringify(examples) + ";",
    'const alias: Hunting = {"Co-participant":["Lee", "Lee"]};',
    '// @ts-expect-error unlisted role',
    'const invented: Commerce_buy = {Unknown: ["x"]};',
    '// @ts-expect-error empty list',
    'const missing: Commerce_buy = {Buyer: []};',
    '// @ts-expect-error CoreSet',
    'const empty: Adducing = {};',
    '// @ts-expect-error requires Part_2',
    'const requires: Amalgamation = {Part_1: ["x"]};',
    '// @ts-expect-error excludes Parts',
    'const excludes: Amalgamation = {Part_1: ["x"], Part_2: ["y"], Parts: ["both"]};',
    "export = examples;"
  ].join("\n"));
  execFileSync(process.execPath, [
    require.resolve("typescript/bin/tsc"), "--strict", "--target", "es2022",
    "--module", "node16", "--exactOptionalPropertyTypes", input
  ], {stdio: "inherit"});
  const values = require(path.join(work, "examples.js"));
  assert.deepStrictEqual(JSON.parse(JSON.stringify(values)), examples);
  console.log(Object.keys(values).length, "typed frame objects round-tripped");
} finally {
  fs.rmSync(work, {recursive: true, force: true});
}
