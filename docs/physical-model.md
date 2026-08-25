# Physical constraints at Penn Station

Track assignment is not a free choice among 21 tracks. Geometry, tunnel connections and
concourse access eliminate most of the board before a dispatcher decides anything. This
document records those constraints so the statistical model can be fitted *inside* them
rather than forced to rediscover them from a few hundred rows.

Status: first pass, 2026-08-24. Sourced from published descriptions, not from Amtrak
engineering documents. Claims are marked where they are inference rather than citation.

## The station

21 tracks, 11 island platforms. Three operators share it: NJ Transit, Amtrak and the LIRR.
Tracks run east-west, with tunnels at both ends, so most tracks can host a through move.

## Constraint 1 — Moynihan reaches only tracks 5-16

Platforms serving **tracks 5 through 16** have direct escalator and elevator access to
Moynihan Train Hall. Tracks 1-4 (NJ Transit) cannot be reached from Moynihan at all.
Tracks 17-21 (LIRR) require dropping to the West End Concourse.

This is the single hardest constraint on the problem, and it is a **concourse** constraint
rather than a track one: an Amtrak train boarding from Moynihan must berth on 5-16.

**It matches the data exactly.** Across 427 observations the tracks used are 5,6,7,8,9,10,
11,12,13,14,15 — the full Moynihan range minus 16.

## Constraint 2 — tunnel connections

Two tunnel systems, and they do not reach every track.

**North River Tunnels** (west, to New Jersey) enter via **interlocking A**, which also
serves the Empire Connection.

**East River Tunnels** (east, to Queens, Sunnyside Yard and the New Haven Line) enter via
interlockings **C** and **JO**. The four tubes split:

| tunnel pair | reaches |
|---|---|
| southern pair | tracks 5-16 (and part of 17) |
| northern pair | tracks 15-21 (and part of 14) |
| both | only tracks 15 and 16 |

Tracks 18 and 19 connect to the North River Tunnels; 20 and 21 do not.

## Constraint 3 — the Empire Connection

Empire Service trains must use **tracks 5-8** (9 at a stretch): the only tracks reaching
both the Empire Connection at the west end and Sunnyside Yard at the east end. The Amtrak
segment between 41st Street and the Hudson Line merge is unelectrified, so it is served by
diesel or dual-mode equipment.

Our data agrees: Empire Service sits on tracks 5/6 in 46 of 48 observations.

## What this implies for the Vermonter

Both directions are through moves requiring a berth reachable from Moynihan.

**Train 56** (northbound, Washington → St. Albans): arrives from the west through the North
River Tunnels, departs east toward New Haven through the East River Tunnels. Needs west-end
access *and* the southern East River pair, so **tracks 5-16**.

**Train 55** (southbound, St. Albans → Washington): the mirror image, same constraint.

The intersection of the constraints is the entire Moynihan range, which does **not** by
itself explain the observed clustering:

    56 (northbound):  track 6 x3, track 5 x2       n=5
    55 (southbound):  track 9 x2, track 12, 13     n=4

Five of five northbound berths on 5 or 6 — the same pair Empire Service is pinned to. The
geometry above does not require this. Candidate explanations, none yet tested:

1. **Yard moves.** If the equipment comes from or goes to Sunnyside via a routing that
   favours the low-numbered tracks, the assignment follows the move, not the passenger.
2. **Dwell.** Train 56 holds 12 minutes at Penn and 55 holds 34. Long dwells may be pushed
   to tracks with lower churn, and the low end sees fewer NJ Transit conflicts.
3. **Habit.** Dispatchers reuse a working assignment absent a reason not to.

Explanation 2 has a testable edge: if dwell drives it, southbound 55 with its 34-minute hold
should cluster *harder* than northbound 56, not less. It currently clusters less, which is
weak evidence against dwell being the main driver.

## How this feeds the model

Constraints belong in the model as structure, not as features to be learned:

- Restrict the outcome space to tracks 5-16 for Amtrak trains at Moynihan. This removes
  roughly half the nominal board for free and stops the model spending its evidence
  rediscovering a fact about escalators.
- Treat route as a proxy for tunnel requirement until the requirement can be encoded
  directly. Empire Service is the clean case: its 5-8 restriction is documented, so it
  should be a hard constraint rather than a learned preference.
- Encode direction of the through move (which tunnel in, which out), since that is what
  the geometry actually constrains.

## Open questions

- Which of tracks 5-16 have west-end North River access, individually? The sources describe
  the East River split precisely and the North River side only loosely.
- Which platforms pair with which tracks? Needed for "stand between tracks X and Y" advice,
  since two tracks sharing a platform make a much safer prediction than two that don't.
- Do NJ Transit's shared claims on 5-12 vary by time of day, and does that push Amtrak
  around predictably?
- Is track 16 genuinely unused by these trains, or merely unobserved in eight days?
