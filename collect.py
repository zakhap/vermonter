#!/usr/bin/env python3
"""Collect NYP track postings from Amtrak's rider API.

Single-shot by design: each run re-fetches the API's rolling ~7-day history and
appends anything not already on disk. Gaps heal themselves, so a missed run (or
a week of downtime) costs nothing as long as the next run lands inside the
window. Observations are append-only JSONL, one file per service date.
"""
import datetime, json, pathlib, subprocess, sys, time, urllib.error, urllib.request

ROOT     = pathlib.Path(__file__).parent
DATA     = ROOT / "data"
HEADERS  = ROOT / "headers.json"
REFRESH  = ROOT / "refresh_cookies.py"
URL      = "https://rider.amtrak.com/mobile/travel-service/statuses/stops/NYP?departure-date={date}"
WINDOW   = 7          # days of history the API retains
KEY      = ("train", "leg", "field", "value", "posted_at")


def load_headers():
    h = json.loads(HEADERS.read_text())
    return {k: v for k, v in h.items() if k not in ("Host", "Accept-Encoding")}


def refresh_cookies():
    """Mint a new Akamai session via a real browser."""
    subprocess.run([sys.executable, str(REFRESH)], check=True, capture_output=True, timeout=180)


def fetch(date, headers):
    req = urllib.request.Request(URL.format(date=date), headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())["data"]


def fetch_with_retry(date):
    """Fetch, minting fresh cookies once if Akamai rejects us."""
    try:
        return fetch(date, load_headers())
    except Exception as first:
        print(f"  {date}: {type(first).__name__}, refreshing cookies", flush=True)
        refresh_cookies()
        return fetch(date, load_headers())


def observations(records, date):
    for rec in records:
        svc = rec["travelService"]
        for leg in ("arrival", "departure"):
            node = rec.get(leg) or {}
            for field in ("track", "gate"):
                val = node.get(field)
                if not val:
                    continue
                yield {
                    "service_date": date,
                    "train": svc["number"],
                    "route": svc["name"]["description"],
                    "direction": svc.get("directionCode"),
                    "origin": svc["origin"]["code"],
                    "destination": svc["destination"]["code"],
                    "leg": leg,
                    "field": field,
                    "value": val["number"],
                    "posted_at": val.get("asOf"),
                    "scheduled": (node.get("schedule") or {}).get("dateTime"),
                    "status": (node.get("statusInfo") or {}).get("status"),
                    "estimated": (node.get("statusInfo") or {}).get("dateTime"),
                }


def existing_keys(path):
    if not path.exists():
        return set()
    return {tuple(json.loads(l)[k] for k in KEY) for l in path.open()}


def main():
    DATA.mkdir(exist_ok=True)
    today = datetime.date.today()
    stamp = datetime.datetime.now().isoformat(timespec="seconds")
    total = 0

    for delta in range(-WINDOW, 1):
        date = (today + datetime.timedelta(days=delta)).isoformat()
        try:
            records = fetch_with_retry(date)
        except (urllib.error.HTTPError, urllib.error.URLError, KeyError, TimeoutError) as e:
            print(f"  {date}: unavailable ({type(e).__name__})", flush=True)
            continue

        path = DATA / f"nyp-{date}.jsonl"
        seen = existing_keys(path)
        new = 0
        with path.open("a") as f:
            for obs in observations(records, date):
                key = tuple(obs[k] for k in KEY)
                if key in seen:
                    continue
                seen.add(key)
                obs["observed_at"] = stamp
                f.write(json.dumps(obs) + "\n")
                new += 1
        if new:
            print(f"  {date}: +{new} observations ({len(records)} trains)", flush=True)
        total += new
        time.sleep(1)

    print(f"[{stamp}] {total} new observations", flush=True)


if __name__ == "__main__":
    main()
