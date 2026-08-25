# Data dictionary

Two append-only JSONL stores under `data/`. Both are keyed to a *service date* — the day a
train is scheduled to run, which is not always the calendar day it appears at Penn.

## `nyp-YYYY-MM-DD.jsonl` — the archive

Written by `collect.py`. One row per (train, leg, field) observation. Idempotent: rows are
deduplicated on `(train, leg, field, value, posted_at)`, so re-running never duplicates.

| field | example | notes |
|---|---|---|
| `service_date` | `2026-08-24` | day the train runs |
| `train` | `56` | Amtrak train number; even = northbound/eastbound |
| `route` | `Vermonter` | |
| `direction` | `N` | `N` or `S` as Amtrak reports it |
| `origin` / `destination` | `WAS` / `SAB` | station codes for the whole run, not this leg |
| `leg` | `arrival` | `arrival` or `departure` at NYP |
| `field` | `track` | `track` or `gate` |
| `value` | `5` | track number as a string; Penn has 1-21 |
| `posted_at` | `2026-08-24T11:45:13-04:00` | **Amtrak's own stamp.** Authoritative posting time |
| `scheduled` | `2026-08-24T11:21:00-04:00` | timetable time |
| `estimated` | `2026-08-24T11:45:00-04:00` | live estimate; equals actual once arrived |
| `status` | `ON TIME` | `ON TIME`, `DELAYED`, ... |
| `observed_at` | `2026-08-24T16:34:25` | when *we* wrote the row; local, no timezone |

## `leadtime-YYYY-MM-DD.jsonl` — live sightings

Written by `watch.py`, which polls every 60s and records each track the first time it sees
it. Same fields, plus:

| field | notes |
|---|---|
| `lead_minutes` | `scheduled - posted_at`. **Conflates delay with posting latency — prefer computing against `estimated`.** Retained as recorded |
| `api_lag_minutes` | `observed_at - posted_at`. Our detection delay. Median 0.54m |

The two stores overlap by design. `watch.py` catches postings live at 60s resolution;
`collect.py` sweeps the 7-day window so gaps heal. A posting can appear in the watcher log
minutes before the archive picks it up.

## Measuring lead time correctly

Always measure against `estimated`, not `scheduled`:

    lead = estimated - posted_at

Against `scheduled`, a train running 90 minutes late shows a 90-minute "negative lead" that
says nothing about how much warning passengers got. See the correction note in
`reverse-engineering.md`.

## Known caveats

**Retention decays at the edge — the usable window is ~6 days, not 7.** Measured directly
on 2026-08-24 by re-fetching each stored date and comparing counts:

    date         stored   refetch   verdict
    2026-08-17       34        12   DECAYED     (day -7)
    2026-08-18       77        77   stable      (day -6)
    2026-08-19       69        69   stable
    2026-08-20       35        35   stable
    2026-08-21       55        55   stable
    2026-08-22       48        48   stable
    2026-08-23       46        46   stable

Days -6 through 0 return exactly what we stored. Day -7 had already lost roughly two thirds
of its rows. **Collect within 6 days, not 7.** The launchd agent runs every 6 hours, which
leaves ample margin, but a machine offline for a week loses the tail permanently.

Consequence for modelling: `2026-08-17` was backfilled on day -7 and is therefore already
partial. It holds 34 rows where neighbouring weekdays hold 55-77. Down-weight or exclude it.

**Day-to-day counts vary for real reasons too.** Aug 20 holds 35 tracks against Aug 18's 77,
both weekdays, and Aug 20 is stable on refetch — so that gap is not decay. Cause unknown;
possibly a service disruption.

**Coverage is not uniform.** ~139 trains appear per weekday but only ~47 carry tracks at any
moment, because a track only exists once the train has berthed. A run at 06:00 sees almost
none of that day; the value comes from re-sweeping.

**Not every train stops.** Some rows are trains passing through without boarding. Check
`boarding` / `deboarding` upstream if that distinction matters.

## Backfill recovers only ~30% of a day

Measured 2026-08-24 against 2026-08-23, a complete past day: the API listed ~154 scheduled
stops at NYP but retained a track for only 46 of them, spread thinly across every hour
(1-5 per hour against 6-11 scheduled). It is not a time-of-day bias; historical retention
is simply partial.

**Consequence: `watch.py` is the primary source, not `collect.py`.** A day observed live
yields roughly three times what the same day yields if backfilled afterwards, because the
watcher records each posting at the moment it appears rather than relying on what Amtrak
still holds days later.

This makes continuous uptime worth far more than it first appeared. A machine running the
watcher 24/7 collects ~3x the data of one that sweeps periodically, and the difference is
unrecoverable after ~6 days.

Practical reading of the archive: days collected live are dense and days backfilled are
sparse. Do not treat row counts across dates as comparable evidence of station activity.
