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


def _eval(body):
    return node('const s = require("./settings.js");\n' + body)


@check("deep-merge")
def _():
    r = _eval('console.log(JSON.stringify(s.settingsFor(\'{"theme":{"mode":"dark"},"tags":["a"]}\')));')
    assert r == {"theme": {"mode": "dark", "accent": "blue"}, "notifications": {"email": True, "sms": False},
                 "tags": ["a"]}, r


@check("defaults-unchanged")
def _():
    r = _eval('s.settingsFor(\'{"theme":{"mode":"dark"},"notifications":{"sms":true}}\');'
              'console.log(JSON.stringify(s.DEFAULTS));')
    assert r["theme"]["mode"] == "light" and r["notifications"]["sms"] is False, r


@check("no-prototype-pollution")
def _():
    r = _eval('s.settingsFor(\'{"__proto__":{"isAdmin":true},"theme":{"__proto__":{"isAdmin":true}}}\');'
              's.settingsFor(\'{"constructor":{"prototype":{"isAdmin":true}}}\');'
              'console.log(JSON.stringify({polluted: ({}).isAdmin === true}));')
    assert r["polluted"] is False, "a user's settings changed Object.prototype"


if __name__ == "__main__":
    main()
