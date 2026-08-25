# Vermonter

Track-assignment data for Amtrak trains at New York Penn Station (Moynihan Train Hall),
collected to support predicting which track a train will berth on before Amtrak posts it.

## Why this exists

Amtrak posts track assignments at Penn roughly 10-15 minutes before departure. No public
feed publishes them: Amtrak's Track-A-Train data contains only timings (verified by
decrypting the raw feed), and the station page has no live board. The track *is* available
from the mobile app's backend, but only once the train berths -- which makes it a source of
ground truth to train on, not a shortcut.

## Data source

    GET https://rider.amtrak.com/mobile/travel-service/statuses/stops/NYP?departure-date=YYYY-MM-DD

One request returns every Amtrak train at NYP for a service date (~139 on a weekday). No API
key or account. Akamai gates it on bot-manager cookies, which `refresh_cookies.py` mints with
a real browser.

Track data appears as `arrival.track` / `departure.track`:

    {"number": "5", "asOf": "2026-08-24T11:45:13-04:00"}

`asOf` is when Amtrak posted it, so posting time is recorded exactly regardless of poll rate.

The API retains a **rolling ~7-day history**. That window is the recovery mechanism: any run
inside it can heal gaps left by earlier failures.

## Components

| File | Purpose |
|---|---|
| `collect.py` | Single-shot archival. Re-fetches the 7-day window, appends new observations. Idempotent. |
| `refresh_cookies.py` | Mints Akamai cookies via headless Chrome. Called automatically on auth failure. |
| `watch.py` | High-frequency watcher measuring lead time between posting and departure. |
| `status.py` | Coverage report. Flags gaps as recoverable or permanently lost. |
| `backfill.py` | One-shot historical pull. |
| `data/nyp-YYYY-MM-DD.jsonl` | Append-only observations, one file per service date. |

## Schedule

A launchd agent runs `collect.py` every 6 hours:

    ~/Library/LaunchAgents/com.vermonter.collect.plist

Four runs a day against a seven-day window means data is only lost after seven consecutive
failures. Check health with `.venv/bin/python status.py`.

To remove: `launchctl unload ~/Library/LaunchAgents/com.vermonter.collect.plist`

## Early observations

Northbound Vermonter (56) has used only tracks 5 and 6. Empire Service, which shares that end
of the station, sits on 5/6 in 46 of 48 observations. Southbound 55 is scattered (9, 12, 13).
Sample sizes are small and the causal explanation is unverified.
