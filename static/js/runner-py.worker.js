/* Runs candidate Python in the browser with Pyodide (CPython compiled to WebAssembly). */
importScripts("https://cdn.jsdelivr.net/pyodide/v0.26.4/full/pyodide.js");

const ready = loadPyodide();

const HARNESS = `
import json, sys, io, time, traceback

_out = io.StringIO()
sys.stdout = _out
sys.stderr = _out
_payload = {"results": [], "logs": []}
try:
    _ns = {"__name__": "__main__"}
    exec(compile(CODE, "solution.py", "exec"), _ns)
    if FN:
        _f = _ns.get(FN)
        if not callable(_f):
            _payload["error"] = f"Could not find a function named {FN}. Keep the starter signature."
        else:
            for _t in json.loads(TESTS):
                _start = time.perf_counter()
                try:
                    _got = _f(*_t["args"])
                    _payload["results"].append({"got": json.loads(json.dumps(_got, default=list)), "ms": (time.perf_counter() - _start) * 1000})
                except Exception as _e:
                    _payload["results"].append({"error": f"{type(_e).__name__}: {_e}", "ms": (time.perf_counter() - _start) * 1000})
except Exception:
    _tb = traceback.format_exc().splitlines()
    _payload["error"] = "\\n".join(l for l in _tb if "<exec>" not in l and "File \\"<" not in l)[-1500:]
finally:
    sys.stdout = sys.__stdout__
    sys.stderr = sys.__stderr__
_payload["logs"] = _out.getvalue().splitlines()[-200:]
json.dumps(_payload)
`;

ready.then(() => self.postMessage({ ready: true })).catch((e) => self.postMessage({ error: "Could not load Python: " + e }));

self.onmessage = async (e) => {
  const { code, fn, tests } = e.data;
  try {
    const py = await ready;
    py.globals.set("CODE", code);
    py.globals.set("FN", fn || "");
    py.globals.set("TESTS", JSON.stringify(tests || []));
    const out = py.runPython(HARNESS);
    self.postMessage(JSON.parse(out));
  } catch (err) {
    self.postMessage({ error: String(err), logs: [] });
  }
};
