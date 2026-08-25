# Running collection on a dedicated machine

Collection is worth moving to an always-on machine because **uptime dominates data yield**.
A day watched live produces roughly three times what the same day produces if backfilled
afterwards, and the difference cannot be recovered after about six days. A laptop that
sleeps overnight loses most of the evening board permanently.

## Install

    git clone <repo> vermonter && cd vermonter
    ./setup.sh

`setup.sh` is idempotent. It creates the venv, installs dependencies, finds a browser for
cookie minting, mints a session, generates both launchd agents **with paths derived from the
checkout location**, loads them, and runs the health check.

Nothing is hardcoded to a particular home directory, so the same checkout works anywhere.

## Two things setup will warn about

**Sleep.** The watcher cannot poll while the machine is asleep.

    sudo pmset -a sleep 0 disksleep 0

On a Mac mini also confirm it powers back on after an outage:
System Settings → Energy → *Start up automatically after a power failure*.

**Timezone.** Hour-of-day features assume Penn Station local time.

    sudo systemsetup -settimezone America/New_York

## What runs

| agent | cadence | role |
|---|---|---|
| `com.vermonter.watch` | resident, 60s poll | **primary source.** Records each track as it posts |
| `com.vermonter.collect` | every 6h | safety net. Re-sweeps the 6-day window, heals gaps |

`watch.py` is the one that matters. `collect.py` recovers only ~30% of a day, so it protects
against outages rather than replacing live observation.

## Checking on it

    .venv/bin/python health.py

Verifies timezone, both agents, archive freshness, that no day is missing from the 6-day
window, and that the cookies still work. Exits non-zero on failure, so it can be cronned or
wired to an alert.

Expected healthy output has `com.vermonter.collect` idle — it is interval-based, and idling
between sweeps is normal, not a fault.

## Running on two machines

Two machines watching the same station is useful rather than wasteful: each catches postings
the other missed during downtime. To combine:

    .venv/bin/python merge.py /path/to/other/data

Rows are deduplicated on `(service_date, train, leg, field, value, posted_at)`, and where
both machines saw the same posting the **earliest** `observed_at` wins, so detection-lag
statistics survive the merge. Archive and leadtime files have different schemas and are
merged separately.

The merge is idempotent — re-running finds nothing new.

## Cookies

Akamai sessions expire. Both collectors catch the failure, re-mint via headless browser, and
retry, so expiry costs one retry rather than a gap. To force it:

    .venv/bin/python refresh_cookies.py

`headers.json` holds a live session and is git-ignored. It should not be copied between
machines; each mints its own.

## Migrating from an existing machine

1. `./setup.sh` on the new machine
2. Copy the old `data/` directory across (not `headers.json`)
3. `.venv/bin/python merge.py /path/to/old/data`
4. `.venv/bin/python health.py`
5. Unload the agents on the old machine:
   `launchctl unload ~/Library/LaunchAgents/com.vermonter.*.plist`

Leaving both running is also fine, and slightly more robust, provided you merge periodically.
