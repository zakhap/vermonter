#!/usr/bin/env python3
"""Merge a data/ directory from another machine into this one.

Two machines watching the same station see overlapping but non-identical sets:
each catches postings the other missed during downtime. Rows are deduplicated on
the same key collect.py uses, and the earliest observed_at wins so detection-lag
statistics stay honest after a merge.

    ./merge.py /path/to/other/data
"""
import json, pathlib, sys, collections

KEY = ("service_date", "train", "leg", "field", "value", "posted_at")


def load(path, pattern):
    rows = {}
    for f in sorted(path.glob(pattern)):
        for line in f.open():
            r = json.loads(line)
            k = tuple(r.get(c) for c in KEY)
            prev = rows.get(k)
            # keep the earliest sighting: it reflects the true detection moment
            if prev is None or (r.get("observed_at") or "") < (prev.get("observed_at") or ""):
                rows[k] = r
    return rows


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    other = pathlib.Path(sys.argv[1])
    if not other.is_dir():
        print(f"not a directory: {other}")
        return 1
    mine = pathlib.Path(__file__).parent / "data"

    # nyp-* and leadtime-* have different schemas and must not be mixed.
    a, b = load(mine, "nyp-*.jsonl"), load(other, "nyp-*.jsonl")
    added = {k: v for k, v in b.items() if k not in a}
    earlier = {k: v for k, v in b.items()
               if k in a and (v.get("observed_at") or "") < (a[k].get("observed_at") or "")}

    print(f"local {len(a)} rows | incoming {len(b)} rows")
    print(f"new here: {len(added)}   |   earlier sighting for existing row: {len(earlier)}")
    if not added and not earlier:
        print("nothing to merge")
        return 0

    merged = dict(a)
    merged.update(added)
    merged.update(earlier)

    bydate = collections.defaultdict(list)
    for r in merged.values():
        bydate[r["service_date"]].append(r)
    for date, rows in sorted(bydate.items()):
        rows.sort(key=lambda r: (r.get("scheduled") or "", r["train"]))
        with (mine / f"nyp-{date}.jsonl").open("w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
    print(f"wrote {len(merged)} archive rows across {len(bydate)} dates")

    # leadtime files carry detection timings; merge them separately, same rules
    la, lb = load(mine, "leadtime-*.jsonl"), load(other, "leadtime-*.jsonl")
    lnew = {k: v for k, v in lb.items() if k not in la}
    if lnew:
        la.update(lnew)
        bydate = collections.defaultdict(list)
        for r in la.values():
            bydate[r["service_date"]].append(r)
        for date, rows in sorted(bydate.items()):
            rows.sort(key=lambda r: r.get("observed_at") or "")
            with (mine / f"leadtime-{date}.jsonl").open("w") as f:
                for r in rows:
                    f.write(json.dumps(r) + "\n")
        print(f"wrote {len(la)} leadtime rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
