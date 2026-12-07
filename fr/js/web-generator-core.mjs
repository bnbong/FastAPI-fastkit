// Runs the fastkit generator in Pyodide. Environment-neutral on purpose: no
// DOM access, so the docs page's worker and the Node CI runner
// (scripts/web_generator/generate.mjs) execute exactly this code. The page
// also takes its pure form helpers (splitExtraPackages) from here.

export const MANIFEST_SCHEMA = 1;

const GENERATION_ERRORS = new Set(["GenerationError", "SpecError", "ChoiceError"]);

export class GeneratorError extends Error {
  constructor(kind, message, options = {}) {
    super(message);
    this.name = "GeneratorError";
    this.kind = kind;
    if (options.problems) this.problems = options.problems;
    if (options.cause) this.cause = options.cause;
  }
}

function base64url(bytes) {
  let binary = "";
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

// Same shape as Python's secrets.token_urlsafe(32): 43 characters.
export function makeSecret() {
  return base64url(globalThis.crypto.getRandomValues(new Uint8Array(32)));
}

export async function sha256Hex(bytes) {
  const digest = await globalThis.crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
}

// A comma followed by one of these continues the version specifier
// ("httpx>=0.27,<1") instead of starting a new package.
const VERSION_OPERATOR = /^[<>=!~]/;
const SPACE = /\s/;

// The extra packages field: entries separated by commas, spaces or newlines.
// A comma inside [extras] or before a version operator stays in its entry,
// and spaces there are dropped, because the Python check rejects an entry
// with inner spaces: "pydantic[email, timezone]>=2, <3" is one entry,
// "pydantic[email,timezone]>=2,<3".
export function splitExtraPackages(text) {
  const source = String(text);
  const entries = [];
  let current = "";
  let depth = 0;
  const next = (from) => {
    let index = from;
    while (index < source.length && SPACE.test(source[index])) index += 1;
    return index;
  };
  const flush = () => {
    if (current) entries.push(current);
    current = "";
  };
  for (let index = 0; index < source.length; index += 1) {
    const char = source[index];
    if (SPACE.test(char)) {
      if (depth > 0) continue;
      const after = next(index);
      // Spaces before a comma: the comma decides.
      if (source[after] !== ",") flush();
      index = after - 1;
    } else if (char === "," && depth === 0) {
      const after = next(index + 1);
      if (current && VERSION_OPERATOR.test(source.slice(after))) {
        current += ",";
        index = after - 1;
      } else {
        flush();
      }
    } else {
      if (char === "[") depth += 1;
      else if (char === "]" && depth > 0) depth -= 1;
      current += char;
    }
  }
  flush();
  return entries;
}

function isMissing(error) {
  return Boolean(error) && (error.status === 404 || error.code === "ENOENT");
}

// The last line of a Python traceback ("ValueError: ...") without the type.
function pythonMessage(error) {
  const lines = String(error && error.message ? error.message : error).trim().split("\n");
  const last = lines[lines.length - 1] || "";
  const type = error && error.type;
  return type && last.startsWith(type + ": ") ? last.slice(type.length + 2) : last;
}

function translateError(error) {
  if (error instanceof GeneratorError) return error;
  const type = error && error.type;
  if (type === "FormError") {
    return new GeneratorError("form", pythonMessage(error), { cause: error });
  }
  if (GENERATION_ERRORS.has(type)) {
    return new GeneratorError("generation", pythonMessage(error), { cause: error });
  }
  return new GeneratorError("internal", pythonMessage(error), { cause: error });
}

async function readManifest(assetsURL, readBytes) {
  let bytes;
  try {
    bytes = await readBytes(assetsURL + "manifest.json");
  } catch (error) {
    if (isMissing(error)) {
      throw new GeneratorError("missing", "manifest.json was not found", { cause: error });
    }
    throw new GeneratorError("load", "manifest.json could not be read: " + error, { cause: error });
  }
  let manifest;
  try {
    manifest = JSON.parse(new TextDecoder().decode(bytes));
  } catch (error) {
    throw new GeneratorError("load", "manifest.json is not valid JSON", { cause: error });
  }
  if (!manifest || manifest.schema !== MANIFEST_SCHEMA) {
    throw new GeneratorError("load", "unsupported manifest schema: " + (manifest && manifest.schema));
  }
  if (typeof manifest.wheel !== "string" || typeof manifest.wheel_sha256 !== "string") {
    throw new GeneratorError("load", "manifest.json names no wheel");
  }
  return manifest;
}

export async function startGenerator({ assetsURL, readBytes, onStage = () => {} }) {
  if (typeof assetsURL !== "string" || !assetsURL.endsWith("/")) {
    throw new GeneratorError("load", "assetsURL must be a string ending in '/'");
  }
  const manifest = await readManifest(assetsURL, readBytes);

  let py;
  let browser;
  try {
    onStage("runtime");
    const { loadPyodide } = await import(assetsURL + "pyodide/pyodide.mjs");
    let indexURL = assetsURL + "pyodide/";
    if (indexURL.startsWith("file:")) {
      // Pyodide under Node wants a file system path, not a file: URL.
      const { fileURLToPath } = await import("node:url");
      indexURL = fileURLToPath(indexURL);
      if (!/[\\/]$/.test(indexURL)) indexURL += "/";
    }
    py = await loadPyodide({
      indexURL,
      stdout() {},
      stderr() {},
    });

    onStage("packages");
    // Pyodide reports a failed package through errorCallback; keep the first
    // message so the error the page shows says what went wrong.
    let packageError = null;
    try {
      await py.loadPackage(manifest.packages || [], {
        messageCallback() {},
        errorCallback(message) {
          if (packageError === null) packageError = String(message);
        },
      });
    } catch (error) {
      const detail = packageError ? packageError + "; " : "";
      throw new GeneratorError("load", "loading packages failed: " + detail + pythonMessage(error), { cause: error });
    }
    if (packageError !== null) {
      throw new GeneratorError("load", "loading packages failed: " + packageError);
    }

    onStage("fastkit");
    const wheel = await readBytes(assetsURL + manifest.wheel);
    const digest = await sha256Hex(wheel);
    if (digest !== manifest.wheel_sha256.toLowerCase()) {
      throw new GeneratorError("load", "the fastkit wheel does not match manifest.json");
    }
    const purelib = py.runPython("import sysconfig\nsysconfig.get_paths()['purelib']");
    py.unpackArchive(wheel, "zip", { extractDir: purelib });
    browser = py.pyimport("fastapi_fastkit.generation.browser");
  } catch (error) {
    if (error instanceof GeneratorError) throw error;
    throw new GeneratorError("load", pythonMessage(error), { cause: error });
  }

  let closed = false;
  function ensureOpen() {
    if (closed) throw new GeneratorError("internal", "the generator was closed");
  }

  return {
    manifest,

    async check(form, lang = "en") {
      ensureOpen();
      try {
        return JSON.parse(browser.check_json(JSON.stringify(form), lang));
      } catch (error) {
        throw translateError(error);
      }
    },

    async build(form, lang = "en") {
      ensureOpen();
      let result;
      let zipProxy;
      try {
        result = browser.build_for_js(JSON.stringify(form), lang, makeSecret);
        const meta = JSON.parse(result.get(1));
        if (!meta.ok) {
          // Form and generation problems come back as data, not exceptions.
          const failure = meta.error || {};
          throw new GeneratorError(failure.kind === "form" ? "form" : "generation", failure.message || "", {
            problems: failure.problems && failure.problems.length ? failure.problems : undefined,
          });
        }
        delete meta.ok;
        zipProxy = result.get(0);
        const zip = zipProxy.toJs();
        return { zip, meta };
      } catch (error) {
        throw translateError(error);
      } finally {
        if (zipProxy && typeof zipProxy.destroy === "function") zipProxy.destroy();
        if (result && typeof result.destroy === "function") result.destroy();
      }
    },

    close() {
      if (closed) return;
      closed = true;
      if (browser && typeof browser.destroy === "function") browser.destroy();
    },
  };
}
