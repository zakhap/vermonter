#!/usr/bin/env python3
"""Backfill NYP track observations across the API's rolling ~7-day history window."""
import json, sys, datetime, pathlib, urllib.request, time
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from collect import observations, HDRS

URL = "https://rider.amtrak.com/mobile/travel-service/statuses/stops/NYP?departure-date={date}"
ROOT = pathlib.Path(__file__).parent

def fetch(date):
    h = {k: v for k, v in HDRS.items() if k not in ("Host", "Accept-Encoding")}
    req = urllib.request.Request(URL.format(date=date), headers=h)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())["data"]

today = datetime.date.today()
total = 0
for delta in range(-10, 1):
    date = (today + datetime.timedelta(days=delta)).isoformat()
    try:
        records = fetch(date)
    except Exception as e:
        print(f"{date}: unavailable ({e})")
        continue
    obs = list(observations(records, date))
    out = ROOT / "data" / f"nyp-{date}.jsonl"
    existing = set()
    if out.exists():
        for line in out.open():
            r = json.loads(line)
            existing.add((r["train"], r["leg"], r["field"], r["value"], r["posted_at"]))
    new = 0
    with out.open("a") as f:
        for o in obs:
            key = (o["train"], o["leg"], o["field"], o["value"], o["posted_at"])
            if key in existing:
                continue
            existing.add(key)
            o["observed_at"] = datetime.datetime.now().isoformat(timespec="seconds")
            f.write(json.dumps(o) + "\n")
            new += 1
    total += new
    print(f"{date}: {len(records):3} trains, {len(obs):3} observations, {new:3} new")
    time.sleep(1)
print(f"\nbackfilled {total} new observations")
