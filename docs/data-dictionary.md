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

**Possible retention decay.** Observation counts vary more than traffic explains — Aug 18 has
77 tracks, Aug 20 only 35, both weekdays. Whether the API thins older dates inside its window,
or those days genuinely differ, is unresolved. Resolving it needs the same date counted twice
on different days. If retention does decay, dates collected late are permanently partial and
should carry lower weight in any model.

**Coverage is not uniform.** ~139 trains appear per weekday but only ~47 carry tracks at any
moment, because a track only exists once the train has berthed. A run at 06:00 sees almost
none of that day; the value comes from re-sweeping.

**Not every train stops.** Some rows are trains passing through without boarding. Check
`boarding` / `deboarding` upstream if that distinction matters.
