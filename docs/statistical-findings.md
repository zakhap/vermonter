# Statistical findings, first pass

Fitted 2026-08-24 on 427 observations across 8 days. Everything here is provisional;
the sample is small enough that several numbers will move materially with more data.

## The physical constraint holds perfectly

All **427 of 427** observations fall within tracks 5-16, the Moynihan-accessible range.
Zero exceptions. This is encoded as a hard restriction on the outcome space rather than
learned, which removes roughly half the nominal board for free.

Observed range is 5-15; track 16 has not appeared in eight days.

## Station-wide accuracy is modest

Leave-one-day-out throughout. Same-day rows share dispatcher state, so a random split
would leak.

| approach | top-1 | top-2 |
|---|---|---|
| chance (11 tracks) | 9.1% | 18.2% |
| always predict the most common track | 12.6% | — |
| most common track for that route | 20.8% | 38.6% |
| most common track for that train number | 23.4% | 38.9% |
| multinomial logit (route, direction, hour, dow, delay) | 23.2% | 42.9% |

About 2.4x chance at top-2. Real, but not yet enough to plant yourself on a platform.

## A trap worth recording

Per-train-number concentration measured **in-sample** looked spectacular: mean top-2 of
71.2%, with many trains at 100%. That is an artifact. With roughly five observations per
train, "the two most common tracks cover every sighting" is nearly guaranteed when the top
two are chosen from the same five rows.

Scored honestly, train number gives **38.9%** top-2 — statistically indistinguishable from
using the route. The apparent advantage was entirely overfitting.

## The real finding: predictability is bimodal

Station-wide averages are misleading because they average over trains that behave
completely differently. Per-train, out-of-sample top-2:

    240  Empire Service       n=7   100%
    244  Empire Service       n=6   100%
     56  Vermonter            n=5   100%
    280  Empire Service       n=5   100%
    232  Empire Service       n=5   100%
    230  Empire Service       n=5   100%
    134  Northeast Regional   n=5   100%
     48  Lake Shore Limited   n=6    83%
    ...
    172  Northeast Regional   n=4     0%
    170  Northeast Regional   n=4     0%
    141  Northeast Regional   n=4     0%
    112  Northeast Regional   n=4     0%

Some trains appear nearly deterministic; others are indistinguishable from noise. Asking
"can we predict tracks at Penn?" is the wrong question. The answer is per-train.

## Predictability appears to track physical constraint

The concentrated end of that list is dominated by **Empire Service**, which the geometry
independently pins to tracks 5-8: those are the only tracks reaching both the Empire
Connection and Sunnyside Yard. The scattered end is **Northeast Regional**, which is free
to use any of 5-16.

That is the link between the two models: **a train is predictable to the extent that
physics has already decided for it.** Statistical predictability is measuring how tightly
constrained the move is, not how habitual the dispatcher is.

This bears on the open question in `physical-model.md`. Vermonter 56 behaves like the
Empire Service trains rather than like the Northeast Regionals it shares track geometry
with nominally. That is weak evidence for a real routing constraint on 56 -- a yard move or
west-end requirement we have not yet identified -- and against the "dispatcher habit"
explanation. Habit would not produce Empire-like concentration.

## Vermonter 56, out-of-sample

Predicting each day from the other days only:

    2026-08-18  predicted [5,6] from 4 prior  ->  6   HIT
    2026-08-19  predicted [5,6] from 4 prior  ->  6   HIT
    2026-08-20  predicted [5,6] from 4 prior  ->  6   HIT
    2026-08-21  predicted [6,5] from 4 prior  ->  5   HIT
    2026-08-24  predicted [6,5] from 4 prior  ->  5   HIT

Five for five. **This is suggestive, not established.** Five successes at a coin-flip rate
would occur by chance about 3% of the time, which is encouraging but rests on five trials
across eight days, all of which are Mondays through Fridays in a single week. A holiday,
a service change or track work could break it entirely.

Southbound 55 is a different animal: n=4, tracks 9, 9, 12, 13.

## What would improve this

- **More days.** Every per-train estimate currently rests on 4-7 observations.
- **Neighbouring occupancy.** NJ Transit holds claims on tracks 5-12 and posts earlier than
  Amtrak. Knowing which tracks are already spoken for should sharply narrow the field, and
  is the single most promising feature not yet collected.
- **Equipment cycles.** If a track follows the consist rather than the schedule, the prior
  train on that equipment matters more than route or hour.
- **Encoding tunnel requirements directly** instead of using route as a proxy for them.

## Reproducing

    .venv/bin/python model.py
