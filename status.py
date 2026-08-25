#!/usr/bin/env python3
"""Coverage report for the NYP track archive.

Answers one question: is anything missing that we can still recover? Dates
inside the API's 7-day window are recoverable; anything older is final.
"""
import datetime, glob, json, pathlib, collections

ROOT = pathlib.Path(__file__).parent
WINDOW = 7

def load():
    rows = []
    for f in sorted(glob.glob(str(ROOT / "data" / "nyp-*.jsonl"))):
        rows += [json.loads(l) for l in open(f)]
    return rows

def main():
    rows = load()
    today = datetime.date.today()
    by_date = collections.defaultdict(list)
    for r in rows:
        by_date[r["service_date"]].append(r)

    print(f"ARCHIVE: {len(rows)} observations across {len(by_date)} service dates")
    if by_date:
        print(f"         {min(by_date)} to {max(by_date)}\n")

    print(f"{'date':<12} {'dow':<4} {'tracks':>7} {'trains':>7}  {'status'}")
    print("-" * 58)
    first = datetime.date.fromisoformat(min(by_date)) if by_date else today
    d = first
    gaps_recoverable, gaps_lost = [], []
    while d <= today:
        key = d.isoformat()
        rs = by_date.get(key, [])
        ntrk = sum(1 for r in rs if r["field"] == "track")
        ntrain = len({r["train"] for r in rs})
        age = (today - d).days
        if ntrk == 0:
            if age <= WINDOW:
                note, bucket = "MISSING - still recoverable", gaps_recoverable
            else:
                note, bucket = "MISSING - past window, lost", gaps_lost
            bucket.append(key)
        elif ntrk < 20:
            note = "sparse"
        else:
            note = "ok"
        print(f"{key:<12} {d.strftime('%a'):<4} {ntrk:>7} {ntrain:>7}  {note}")
        d += datetime.timedelta(days=1)

    print()
    if gaps_recoverable:
        print(f"ACTION: {len(gaps_recoverable)} recoverable gap(s) - run collect.py now")
    if gaps_lost:
        print(f"LOST: {len(gaps_lost)} date(s) aged out of the window")
    if not gaps_recoverable and not gaps_lost:
        print("No gaps. Archive is complete.")

    verm = [r for r in rows if r["train"] in ("55", "56") and r["field"] == "track"]
    if verm:
        print(f"\nVERMONTER: {len(verm)} track observations")
        for num in ("56", "55"):
            c = collections.Counter(r["value"] for r in verm if r["train"] == num)
            if c:
                dirn = "northbound to VT" if num == "56" else "southbound to DC"
                dist = ", ".join(f"trk{t}x{n}" for t, n in c.most_common())
                print(f"  {num} ({dirn}): {dist}")

if __name__ == "__main__":
    main()
