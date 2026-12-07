// Module worker for the web generator page: loads Pyodide and fastkit off the
// main thread and answers {id, type: "check" | "build", form, lang} messages.

import { startGenerator } from "./web-generator-core.mjs";

let generator = null;
let startup = null;

async function readBytes(url) {
  // Revalidate: manifest.json and the wheel keep their names across docs
  // deploys, and a stale copy of one would fail the sha256 check.
  const response = await fetch(url, { credentials: "same-origin", cache: "no-cache" });
  if (!response.ok) {
    const error = new Error(response.status + " " + response.statusText + ": " + url);
    error.status = response.status;
    throw error;
  }
  return new Uint8Array(await response.arrayBuffer());
}

function describe(error) {
  const kind = error && error.kind ? error.kind : "internal";
  const message = error && error.message ? error.message : String(error);
  const out = { kind, message };
  if (error && error.problems) out.problems = error.problems;
  return out;
}

function start(assetsURL) {
  if (startup) return startup;
  startup = startGenerator({
    assetsURL,
    readBytes,
    onStage(stage) {
      self.postMessage({ type: "stage", stage });
    },
  }).then(
    (started) => {
      generator = started;
      const { manifest } = started;
      self.postMessage({
        type: "ready",
        manifest: {
          fastkit_version: manifest.fastkit_version || "",
          commit: manifest.commit || "",
          pyodide_version: manifest.pyodide_version || "",
        },
      });
    },
    (error) => {
      // Allow a later "start" (the page's retry) to try again.
      startup = null;
      self.postMessage({ type: "failed", error: describe(error) });
    },
  );
  return startup;
}

async function answer(message) {
  const { id, type, form, lang } = message;
  if (!generator) {
    self.postMessage({ id, ok: false, error: { kind: "load", message: "the generator is not ready" } });
    return;
  }
  try {
    if (type === "check") {
      const result = await generator.check(form, lang);
      self.postMessage({ id, ok: true, result });
    } else if (type === "build") {
      const { zip, meta } = await generator.build(form, lang);
      const buffer = zip.buffer.slice(zip.byteOffset, zip.byteOffset + zip.byteLength);
      self.postMessage({ id, ok: true, result: { zip: buffer, meta } }, [buffer]);
    } else {
      self.postMessage({ id, ok: false, error: { kind: "internal", message: "unknown message " + type } });
    }
  } catch (error) {
    self.postMessage({ id, ok: false, error: describe(error) });
  }
}

self.addEventListener("message", (event) => {
  const message = event.data || {};
  if (message.type === "start") {
    start(message.assetsURL);
  } else if (message.type === "ping") {
    self.postMessage({ type: "pong" });
  } else {
    answer(message);
  }
});
