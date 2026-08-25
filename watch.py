#!/usr/bin/env python3
"""Continuously watch the NYP board and record each track the moment it appears.

Amtrak publishes a track to this API within ~20s of stamping it, so poll cadence
is the whole detection budget. Median posting lead is about -1 minute relative to
scheduled time, which means a slow poller learns the track after the crowd does.

Records both `posted_at` (Amtrak's own stamp) and `observed_at` (when we saw it),
so publication lag stays measurable rather than assumed.
"""
import datetime, json, os, pathlib, subprocess, sys, time, urllib.request

ROOT     = pathlib.Path(__file__).parent
DATA     = ROOT / "data"
HEADERS  = ROOT / "headers.json"
REFRESH  = ROOT / "refresh_cookies.py"
URL      = "https://rider.amtrak.com/mobile/travel-service/statuses/stops/NYP?departure-date={date}"
INTERVAL = int(os.environ.get("WATCH_INTERVAL", "60"))


def headers():
    h = json.loads(HEADERS.read_text())
    return {k: v for k, v in h.items() if k not in ("Host", "Accept-Encoding")}


def fetch(date):
    req = urllib.request.Request(URL.format(date=date), headers=headers())
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())["data"]


def fetch_with_retry(date):
    try:
        return fetch(date)
    except Exception:
        subprocess.run([sys.executable, str(REFRESH)], check=True,
                       capture_output=True, timeout=180)
        return fetch(date)


def already_seen(path):
    """Reload prior sightings so a restart doesn't re-log the same postings."""
    if not path.exists():
        return set()
    return {(json.loads(l)["train"], json.loads(l)["leg"]) for l in path.open()}


def main():
    DATA.mkdir(exist_ok=True)
    date = datetime.date.today().isoformat()
    log = DATA / f"leadtime-{date}.jsonl"
    seen = already_seen(log)
    print(f"watching NYP every {INTERVAL}s ({len(seen)} already recorded today)", flush=True)

    while True:
        now = datetime.datetime.now()
        if now.date().isoformat() != date:          # roll over at midnight
            date = now.date().isoformat()
            log = DATA / f"leadtime-{date}.jsonl"
            seen = already_seen(log)

        try:
            records = fetch_with_retry(date)
        except Exception as e:
            print(f"[{now:%H:%M:%S}] poll failed: {type(e).__name__}: {e}", flush=True)
            time.sleep(INTERVAL)
            continue

        for rec in records:
            svc = rec["travelService"]
            num = svc["number"]
            for leg in ("arrival", "departure"):
                node = rec.get(leg) or {}
                trk = node.get("track")
                if not trk or (num, leg) in seen:
                    continue
                seen.add((num, leg))
                sched = (node.get("schedule") or {}).get("dateTime")
                posted = trk.get("asOf")
                lead = api_lag = None
                if sched and posted:
                    lead = (datetime.datetime.fromisoformat(sched) -
                            datetime.datetime.fromisoformat(posted)).total_seconds() / 60
                if posted:
                    api_lag = (now - datetime.datetime.fromisoformat(posted).replace(tzinfo=None)
                               ).total_seconds() / 60
                row = {"observed_at": now.isoformat(timespec="seconds"), "service_date": date,
                       "train": num, "route": svc["name"]["description"],
                       "direction": svc.get("directionCode"),
                       "destination": svc["destination"]["code"], "leg": leg,
                       "track": trk["number"], "posted_at": posted, "scheduled": sched,
                       "lead_minutes": lead, "api_lag_minutes": api_lag,
                       "status": (node.get("statusInfo") or {}).get("status")}
                with log.open("a") as f:
                    f.write(json.dumps(row) + "\n")
                flag = "   <<<<< VERMONTER" if num in ("55", "56") else ""
                print(f"[{now:%H:%M:%S}] {num:>5} {svc['name']['description'][:16]:<16} "
                      f"{leg:<9} track {trk['number']:<3} "
                      f"lead {lead:+6.1f}m  lag {api_lag:+.1f}m{flag}", flush=True)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
