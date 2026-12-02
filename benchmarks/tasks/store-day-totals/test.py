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

from datetime import datetime, timezone


def _ts(s):
    return int(datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).timestamp())


@check("same-day-sales")
def _():
    r = load("report")
    assert r.daily_totals([(_ts("2026-11-30 06:00"), 100), (_ts("2026-11-30 09:00"), 50)]) == {"2026-11-30": 150}


@check("after-store-midnight")
def _():
    r = load("report")
    # 18:31 UTC is 00:01 the next day in Mumbai
    got = r.daily_totals([(_ts("2026-11-30 18:31"), 700), (_ts("2026-11-30 18:29"), 300)])
    assert got == {"2026-12-01": 700, "2026-11-30": 300}, got


@check("half-hour-offset")
def _():
    r = load("report")
    # 18:00 UTC is 23:30 in Mumbai; a whole-hour offset (UTC+5 or +6) gets one of these wrong
    got = r.daily_totals([(_ts("2026-11-30 18:00"), 1), (_ts("2026-11-30 18:45"), 2)])
    assert got == {"2026-11-30": 1, "2026-12-01": 2}, got


if __name__ == "__main__":
    main()
