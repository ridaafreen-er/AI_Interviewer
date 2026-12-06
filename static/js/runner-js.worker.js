/* Runs candidate JavaScript in a Web Worker: isolated from the page, and killable on timeout. */
self.onmessage = (e) => {
  const { code, fn, tests } = e.data;
  const logs = [];
  const fmt = (a) => (typeof a === "string" ? a : (() => { try { return JSON.stringify(a); } catch (_) { return String(a); } })());
  const con = { log: (...a) => logs.push(a.map(fmt).join(" ")), error: (...a) => logs.push(a.map(fmt).join(" ")), warn: (...a) => logs.push(a.map(fmt).join(" ")), info: (...a) => logs.push(a.map(fmt).join(" ")) };

  let target;
  try {
    const factory = new Function("console", `"use strict";\n${code}\n;return ${fn ? `(typeof ${fn} !== "undefined" ? ${fn} : undefined)` : "undefined"};`);
    target = factory(con);
  } catch (err) {
    self.postMessage({ error: `${err.name}: ${err.message}`, logs });
    return;
  }
  if (!fn) { self.postMessage({ results: [], logs }); return; }
  if (typeof target !== "function") {
    self.postMessage({ error: `Could not find a function named ${fn}. Keep the starter signature.`, logs });
    return;
  }

  const results = tests.map((t) => {
    const start = performance.now();
    try {
      const got = target(...structuredClone(t.args));
      return { got, ms: performance.now() - start };
    } catch (err) {
      return { error: `${err.name}: ${err.message}`, ms: performance.now() - start };
    }
  });
  self.postMessage({ results, logs });
};
