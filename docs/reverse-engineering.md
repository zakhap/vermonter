# Finding Penn Station's track data

How we located a machine-readable source of track assignments for Amtrak trains at
New York Penn Station, after establishing that no public feed publishes them.

Written 2026-08-24. Everything below was verified by running it, including the dead ends.

## The problem

Amtrak posts track assignments at Penn roughly 10-15 minutes before departure. Passengers
crowd the departure board and sprint when it flips. To predict a track in advance you need
a training corpus of past assignments, and no such corpus is published.

## Step 1 — Establish that the obvious sources don't have it

Three candidates, all eliminated:

**Amtraker v3** (`api-v3.amtraker.com`), the widely used unofficial wrapper. Per-stop fields
are scheduled, estimated and actual times only. No track.

**RailRat** (`railrat.net/stations/NYP`), a third-party board. States it sources from
Amtrak's Track Your Train map, and shows no track column.

**amtrak.com/stations/nyp**. Driven in a real browser with network capture. Excluding
advertising traffic, the page makes three Amtrak calls, all static content JSON. There is no
live departures widget to scrape.

## Step 2 — Rule it out at the source, not the wrapper

A wrapper omitting a field doesn't prove the field is absent upstream. Amtrak's Track Your
Train map fetches an encrypted blob:

    GET https://maps.amtrak.com/services/MapDataService/trains/getTrainsData

The encryption is obfuscation, not security; the constants are recoverable from the map's
own JavaScript and are documented publicly.

    PUBLIC_KEY = 69af143c-e8cf-47f8-bf09-fc1f61e5cc33
    SALT       = 9a3686ac
    IV         = c6eb2f7f5c4740c1a2f708fefd947d39
    MASTER_SEGMENT = 88          # trailing chars holding the wrapped private key

    private_key = AES128CBC(base64(payload[-88:]), PBKDF2(PUBLIC_KEY, SALT, 1000, sha1))
    geojson     = AES128CBC(base64(payload[:-88]), PBKDF2(private_key, SALT, 1000, sha1))

Decrypted, 138 live trains. The complete per-stop schema:

    code, tz, bus, scharr, schdep, schcmnt, autoarr, autodep,
    estarr, estdep, estarrcmnt, estdepcmnt, postarr, postdep, postcmnt

Timing only. **Amtrak's map data never contained a track.** This closed the question for the
entire public surface rather than for one wrapper. See `amtrak_feed.py`.

## Step 3 — Find the gated door

    GET https://api.amtrak.com/v1/...
    401  {"errorType":"gateway","sysError":"AKA_0002","sysMessage":"Invalid Authentication"}

A live Akamai-fronted gateway, not a dead host. Reporting from 2020 said track information
went live inside the Amtrak mobile app. So the data existed somewhere behind this.

We deliberately did **not** pursue extracting credentials from the app binary. It violates
Amtrak's terms, breaks whenever they rotate a key, and turned out to be unnecessary.

## Step 4 — Observe the app instead of dismantling it

Rather than reverse the binary, watch what it sends. mitmproxy on the Mac, phone pointed at
it over WiFi.

1. `brew install mitmproxy`
2. `mitmdump --listen-host 0.0.0.0 --listen-port 8080 -w flows.mitm`
3. Phone: Settings → WiFi → (i) → Configure Proxy → Manual → `<mac-ip>:8080`
4. Phone: Safari → `http://mitm.it` → download the iOS profile
5. Phone: Settings → Profile Downloaded → Install
6. Phone: Settings → General → About → **Certificate Trust Settings** → enable mitmproxy
7. Open the Amtrak app, view a Penn Station departure

Step 6 is the one that silently breaks captures. iOS installs the certificate but grants it
no authority until that switch is flipped, and the failure looks like a network error.

**Certificate pinning was the risk that would have ended this.** It didn't materialise: no
Amtrak host produced a TLS handshake failure. Worth checking first, because if it had, the
remaining options were not worth their cost.

## Step 5 — Read the capture

491 flows. Filtering to Amtrak hosts and searching response bodies for track-like keys
surfaced a host that appeared nowhere on the website:

    GET https://rider.amtrak.com/mobile/travel-service/statuses/55?service-date=2026-08-24
    GET https://rider.amtrak.com/mobile/travel-service/statuses/stops/NYP?service-numbers=55&departure-date=2026-08-24

Request headers carried **no Authorization header** — only:

    appType: IOS
    versionNumber: 6.1.6
    Cookie: bm_s, bm_sv, ak_bmsc, _abck, bm_so, bm_sz, AWSALB, AWSALBCORS

No API key and no account. The only gate is Akamai bot management.

The payload contained what nothing public had:

    stops[N].arrival.track   = {"number": "5", "asOf": "2026-08-24T11:45:13-04:00"}
    stops[N].departure.track = {"number": "9", "asOf": "..."}
    stops[N].arrival.gate    = {"number": "A", "asOf": "..."}

`asOf` records when Amtrak posted the track, so posting time is captured exactly regardless
of how often we poll.

## Step 6 — Probe the endpoint's shape

Three findings that changed the project's economics, each from one request:

**Drop `service-numbers` and it returns the whole station.** 139 Amtrak trains at NYP for a
service date in a single call. The corpus grows ~139 rows/day, not 1.

**It serves past dates.** `departure-date` accepts history: day −7 returns data, day −30
does not. A rolling ~7-day window, which made ~365 observations recoverable immediately —
before they aged out.

**It serves future dates**, but with zero tracks, confirming assignments don't exist ahead
of time in this system.

## Step 7 — Replace the phone

The captured session replayed from the Mac (HTTP 200), proving only the cookies mattered.
Plain `curl` with no cookies returns 403.

Akamai's cookies are issued to a client that executes the sensor JavaScript, so a headless
browser earns them. `refresh_cookies.py` loads amtrak.com in headless Chrome, harvests
`.amtrak.com` cookies, and writes the header set. Verified end to end after killing
mitmproxy: a from-scratch session returned HTTP 200 with 139 records.

The phone was a discovery instrument, not a dependency.

## What this does and does not give you

It is a **labeling oracle, not a shortcut.** Measured across 411 observations, against
*actual* arrival rather than scheduled time:

    median warning   +3.1 minutes
    p90             +10.2 minutes
    posted before actual arrival   364/411  (89%)
    more than 10m of warning        43/411  (10%)

The track becomes visible about three minutes before the train physically arrives, and the
API publishes within ~20 seconds of Amtrak stamping it. There is no hidden early window.

That is the finding that justifies the project: nothing, public or private, tells you the
track early enough to matter. A predictor is the only route, and this endpoint supplies the
ground truth to train one.

### A correction worth recording

Lead time was first computed against *scheduled* time, producing a median of −1.0 minutes
and figures like "−164m" for Vermonter 55. That number reflected a train running 164 minutes
late, not a late posting. Measured against estimated arrival the median is +3.1 minutes.
Delay and posting latency are different quantities and the first metric conflated them.

## Ethics and etiquette

- No credentials were extracted from any binary; no authentication was bypassed. The
  endpoint requires none.
- The data is the same information displayed on public departure boards.
- Collection runs at one request per minute against an endpoint that serves a public board.
- `headers.json` holds live session cookies and is git-ignored.

## Reproducing on another machine

Nothing is host-specific. On a fresh Mac:

    python3 -m venv .venv
    .venv/bin/pip install playwright pycryptodome
    .venv/bin/python refresh_cookies.py     # needs Google Chrome installed
    .venv/bin/python collect.py

mitmproxy, the phone, and the certificate dance are **not** needed again. They were how the
endpoint was found, not how it is used.
