#!/usr/bin/env python3
"""Is collection actually working right now?

Checks the things that fail silently: agents unloaded, cookies expired, watcher
alive but wedged, clock in the wrong timezone, archive gone stale.
"""
import datetime, glob, json, pathlib, subprocess, sys, urllib.request

ROOT = pathlib.Path(__file__).parent
OK, WARN, FAIL = "ok", "WARN", "FAIL"
results = []


def check(name, status, detail):
    results.append((name, status, detail))


# --- timezone -------------------------------------------------------------
tz = datetime.datetime.now().astimezone().strftime("%Z")
check("timezone", OK if tz in ("EDT", "EST") else WARN,
      f"{tz} (Penn Station is America/New_York; other zones skew hour features)")

# --- launchd agents -------------------------------------------------------
try:
    out = subprocess.run(["launchctl", "list"], capture_output=True, text=True, timeout=10).stdout
    # watch.py is resident; collect.py is interval-based, so "not running" is
    # its normal state between sweeps and must not be reported as a problem.
    for label, resident in (("com.vermonter.watch", True), ("com.vermonter.collect", False)):
        line = next((l for l in out.splitlines() if label in l), None)
        if not line:
            check(label, FAIL, "not loaded")
            continue
        pid = line.split()[0]
        if resident:
            check(label, OK if pid != "-" else FAIL,
                  "running" if pid != "-" else "loaded but dead - should be resident")
        else:
            check(label, OK, "loaded, runs every 6h (idle between sweeps is normal)")
except Exception as e:
    check("launchctl", FAIL, str(e))

# --- archive freshness ----------------------------------------------------
files = sorted(glob.glob(str(ROOT / "data" / "nyp-*.jsonl")))
if not files:
    check("archive", FAIL, "no data files")
else:
    rows = [json.loads(l) for l in open(files[-1])]
    latest = max((r.get("observed_at") or "" for r in rows), default="")
    age = None
    if latest:
        age = (datetime.datetime.now() - datetime.datetime.fromisoformat(latest)).total_seconds() / 60
    total = sum(1 for f in files for _ in open(f))
    check("archive", OK if age is not None and age < 120 else WARN,
          f"{total} rows across {len(files)} days; newest write {age:.0f}m ago"
          if age is not None else f"{total} rows")

# --- window integrity -----------------------------------------------------
have = {pathlib.Path(f).stem.replace("nyp-", "") for f in files}
today = datetime.date.today()
missing = [(today - datetime.timedelta(days=d)).isoformat() for d in range(6)
           if (today - datetime.timedelta(days=d)).isoformat() not in have]
check("6-day window", OK if not missing else FAIL,
      "complete" if not missing else f"missing {missing} - collect now, these expire")

# --- live API -------------------------------------------------------------
try:
    h = {k: v for k, v in json.loads((ROOT / "headers.json").read_text()).items()
         if k not in ("Host", "Accept-Encoding")}
    url = ("https://rider.amtrak.com/mobile/travel-service/statuses/stops/NYP"
           f"?departure-date={today.isoformat()}")
    r = urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=25)
    n = len(json.loads(r.read().decode())["data"])
    check("api + cookies", OK, f"HTTP {r.status}, {n} trains")
except FileNotFoundError:
    check("api + cookies", FAIL, "headers.json missing - run refresh_cookies.py")
except Exception as e:
    check("api + cookies", WARN, f"{type(e).__name__} - collectors will self-refresh")

# --- report ---------------------------------------------------------------
width = max(len(n) for n, _, _ in results)
print()
for name, status, detail in results:
    mark = {OK: "  ok  ", WARN: " WARN ", FAIL: " FAIL "}[status]
    print(f"[{mark}] {name:<{width}}  {detail}")
worst = FAIL if any(s == FAIL for _, s, _ in results) else (
    WARN if any(s == WARN for _, s, _ in results) else OK)
print(f"\noverall: {worst}")
sys.exit(0 if worst != FAIL else 1)
