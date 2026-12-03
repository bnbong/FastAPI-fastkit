#!/usr/bin/env node
// Runs the web generator page's own core (docs/js/web-generator-core.mjs)
// under Node with the built assets, for each case of a cases file:
//
//   node scripts/web_generator/generate.mjs --assets docs/en/assets/fastkit-generator \
//        --cases tests/fixtures/web_generator/cases.json --out <dir> [--only id,id]
//
// For every case it writes <out>/<id>.zip and <out>/<id>.json
// ({id, lang, argv, command_text, files, root, filename}). The check must
// report `ok`; any failing case makes the exit status 1. compare_with_cli.py
// runs this and compares the zips with the real `fastkit` CLI.

import { mkdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { parseArgs } from "node:util";

import { startGenerator } from "../../docs/js/web-generator-core.mjs";

// Node 18 has WebCrypto only under node:crypto; Node 20+ also has the global.
globalThis.crypto ??= (await import("node:crypto")).webcrypto;

function usage(message) {
  if (message) console.error(`generate.mjs: ${message}`);
  console.error("usage: generate.mjs --assets <dir> --cases <json> --out <dir> [--only id,id]");
  process.exit(2);
}

let options;
try {
  ({ values: options } = parseArgs({
    options: {
      assets: { type: "string" },
      cases: { type: "string" },
      out: { type: "string" },
      only: { type: "string" },
    },
  }));
} catch (error) {
  usage(error.message);
}
if (!options.assets || !options.cases || !options.out) usage("--assets, --cases and --out are required");

const ID_PATTERN = /^[A-Za-z0-9_.-]+$/;

function loadCases(text) {
  const data = JSON.parse(text);
  const cases = Array.isArray(data) ? data : data.cases;
  if (!Array.isArray(cases) || cases.length === 0) throw new Error("the cases file has no cases");
  const seen = new Set();
  for (const item of cases) {
    if (!item || typeof item.id !== "string" || !ID_PATTERN.test(item.id)) {
      throw new Error(`case id must match ${ID_PATTERN}: ${JSON.stringify(item && item.id)}`);
    }
    if (seen.has(item.id)) throw new Error(`duplicate case id: ${item.id}`);
    seen.add(item.id);
    if (!item.form || typeof item.form !== "object") throw new Error(`case ${item.id} has no form`);
  }
  return cases;
}

async function readBytes(url) {
  // Errors keep their `code` ("ENOENT" for a missing file), as the core expects.
  return new Uint8Array(await readFile(fileURLToPath(url)));
}

const assetsURL = pathToFileURL(path.resolve(options.assets) + path.sep).href;
let cases;
try {
  cases = loadCases(await readFile(options.cases, "utf-8"));
} catch (error) {
  console.error(`generate.mjs: ${options.cases}: ${error.message}`);
  process.exit(1);
}
if (options.only !== undefined) {
  const wanted = new Set(options.only.split(",").map((id) => id.trim()).filter(Boolean));
  if (wanted.size === 0) usage("--only names no case id");
  const unknown = [...wanted].filter((id) => !cases.some((c) => c.id === id));
  if (unknown.length) usage(`unknown case id: ${unknown.join(", ")}`);
  cases = cases.filter((c) => wanted.has(c.id));
}
await mkdir(options.out, { recursive: true });

const started = performance.now();
let generator;
try {
  generator = await startGenerator({
    assetsURL,
    readBytes,
    onStage: (stage) => console.error(`[web] loading ${stage}`),
  });
} catch (error) {
  console.error(`generate.mjs: the generator did not start (${error.kind || "error"}): ${error.message}`);
  process.exit(1);
}
console.error(
  `[web] ready in ${Math.round(performance.now() - started)} ms ` +
    `(fastkit ${generator.manifest.fastkit_version}, Pyodide ${generator.manifest.pyodide_version})`,
);

let failures = 0;
for (const item of cases) {
  const lang = item.lang || "en";
  const t0 = performance.now();
  try {
    const checked = await generator.check(item.form, lang);
    if (!checked.ok) {
      throw new Error(
        "check is not ok: " +
          JSON.stringify({ problems: checked.problems, rule_errors: checked.rule_errors }),
      );
    }
    const { zip, meta } = await generator.build(item.form, lang);
    await writeFile(path.join(options.out, `${item.id}.zip`), zip);
    const record = {
      id: item.id,
      lang,
      argv: checked.command,
      command_text: checked.command_text,
      files: checked.files,
      root: meta.root,
      filename: meta.filename,
    };
    await writeFile(path.join(options.out, `${item.id}.json`), JSON.stringify(record, null, 2) + "\n");
    console.error(`[web] ${item.id}: ${meta.files.length} files in ${Math.round(performance.now() - t0)} ms`);
  } catch (error) {
    failures += 1;
    const kind = error && error.kind ? ` (${error.kind})` : "";
    console.error(`[web] ${item.id}: FAILED${kind}: ${error && error.message ? error.message : error}`);
  }
}

generator.close();
process.exit(failures ? 1 : 0);
