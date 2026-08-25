#!/usr/bin/env python3
"""How much warning does a track posting actually give?

Lead is measured against ESTIMATED (actual) arrival, not scheduled time. For a
train running 90 minutes late, "posted 90 minutes after scheduled" says nothing
about warning -- what matters is how long before the train really shows up.
"""
import datetime, glob, json, statistics, collections

def mins(a, b):
    return (datetime.datetime.fromisoformat(a) - datetime.datetime.fromisoformat(b)).total_seconds() / 60

def lead(r):
    ref = r.get("estimated") or r.get("scheduled")
    if not ref or not r.get("posted_at"):
        return None
    return mins(ref, r["posted_at"])

rows = [json.loads(l) for f in glob.glob("data/nyp-*.jsonl") for l in open(f)
        if json.loads(l)["field"] == "track"]
live = [json.loads(l) for f in glob.glob("data/leadtime-*.jsonl") for l in open(f)]
vals = [v for v in (lead(r) for r in rows) if v is not None]

print(f"WARNING BEFORE ACTUAL ARRIVAL   n={len(vals)}")
print(f"  median {statistics.median(vals):+.1f}m   mean {statistics.mean(vals):+.1f}m")
for pct in (10, 25, 50, 75, 90):
    print(f"  p{pct:<3} {statistics.quantiles(vals, n=100)[pct-1]:+7.1f}m")
print()
for thr in (0, 2, 5, 10):
    n = sum(1 for v in vals if v > thr)
    print(f"  posted >{thr:>2}m ahead: {n:>4}/{len(vals)}  ({100*n/len(vals):.0f}%)")

print("\nBY ROUTE")
byroute = collections.defaultdict(list)
for r in rows:
    v = lead(r)
    if v is not None:
        byroute[r["route"]].append(v)
for route, vs in sorted(byroute.items(), key=lambda kv: -len(kv[1]))[:8]:
    print(f"  {route[:22]:<22} n={len(vs):<4} median {statistics.median(vs):+6.1f}m")

lags = [r["api_lag_minutes"] for r in live
        if r.get("api_lag_minutes") is not None and 0 <= r["api_lag_minutes"] < 30]
if lags:
    print(f"\nOUR DETECTION LAG   n={len(lags)}  median {statistics.median(lags):.2f}m"
          f"  max {max(lags):.2f}m")

verm = [r for r in rows if r["train"] in ("55", "56")]
if verm:
    vl = [lead(r) for r in verm if lead(r) is not None]
    print(f"\nVERMONTER   n={len(verm)}  median warning {statistics.median(vl):+.1f}m")
    for r in sorted(verm, key=lambda r: (r["service_date"], r["train"])):
        d = datetime.date.fromisoformat(r["service_date"]).strftime("%a")
        print(f"  {r['service_date']} {d}  {r['train']}  track {r['value']:<3} "
              f"warning {lead(r):+5.1f}m")
