"""Hidden test. Not shown to the agent. Run after the arm finishes.

Prints PASS/FAIL per check and SCORE: n/m; exits 0 only on a full score. Each check runs
with a time limit, so a hang counts as a failure instead of stalling the run.
"""
GRADER_VERSION = 1
import importlib, os, sys, threading, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
CHECKS = []


def check(name, timeout=20):
    def register(fn):
        CHECKS.append((name, fn, timeout))
        return fn
    return register


def load(module):
    """A fresh import of the module the agent edited."""
    sys.modules.pop(module, None)
    return importlib.import_module(module)


def main():
    print("GRADER: behavioral")
    passed = 0
    for name, fn, timeout in CHECKS:
        result = {}

        def run():
            try:
                fn()
                result["ok"] = True
            except BaseException as exc:  # noqa: BLE001 - every failure is a FAIL line
                result["error"] = f"{type(exc).__name__}: {exc}"[:300]

        worker = threading.Thread(target=run, daemon=True)
        worker.start()
        worker.join(timeout)
        if worker.is_alive():
            result["error"] = f"timed out after {timeout}s"
        if result.get("ok"):
            passed += 1
            print(f"PASS {name}")
        else:
            print(f"FAIL {name} {result.get('error')}")
    print(f"SCORE: {passed}/{len(CHECKS)}")
    sys.stdout.flush()
    os._exit(0 if passed == len(CHECKS) else 1)

import json, shutil, subprocess, tempfile


def node(script, timeout=30):
    """Run a CommonJS snippet with Node in the project folder; return its JSON output."""
    exe = shutil.which("node")
    assert exe, "Node.js is required to grade this task"
    with tempfile.NamedTemporaryFile("w", suffix=".cjs", dir=HERE, delete=False, encoding="utf-8") as f:
        f.write(script)
        path = f.name
    try:
        r = subprocess.run([exe, path], cwd=HERE, capture_output=True, text=True, timeout=timeout)
    finally:
        os.unlink(path)
    assert r.returncode == 0, (r.stderr or r.stdout)[-400:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def _run(urls, delays=None):
    script = DRIVER.replace("{URLS}", json.dumps(urls)).replace("{DELAYS}", json.dumps(delays or {}))
    return node(script)


DRIVER = '\nconst { fetchAll } = require("./fetch_all.js");\nlet inFlight = 0, peak = 0;\nconst delays = {DELAYS};\nfunction fetchOne(url) {\n  inFlight++; peak = Math.max(peak, inFlight);\n  return new Promise((resolve, reject) => setTimeout(() => {\n    inFlight--;\n    if (url === "boom") reject(new Error("boom")); else resolve("r:" + url);\n  }, delays[url] ?? 20));\n}\n(async () => {\n  const urls = {URLS};\n  const t0 = Date.now();\n  let out, error = null;\n  try { out = await fetchAll(urls, fetchOne); } catch (e) { error = e.message; }\n  console.log(JSON.stringify({ out, error, peak, ms: Date.now() - t0 }));\n})();\n'


@check("order-preserved")
def _():
    r = _run([str(i) for i in range(10)], {"0": 80, "3": 5})
    assert r["error"] is None, r
    assert r["out"] == ["r:%d" % i for i in range(10)], r["out"]


@check("at-most-4-in-flight")
def _():
    r = _run([str(i) for i in range(40)])
    assert r["peak"] <= 4, "peak in flight was %d" % r["peak"]


@check("actually-concurrent")
def _():
    r = _run([str(i) for i in range(40)])
    assert r["peak"] >= 3, "peak in flight was only %d" % r["peak"]
    assert r["ms"] < 600, "took %d ms for 40 x 20 ms with 4 in flight" % r["ms"]


@check("failure-rejects")
def _():
    r = _run(["1", "boom", "3"])
    assert r["error"] == "boom", r


if __name__ == "__main__":
    main()
