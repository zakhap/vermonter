#!/usr/bin/env python3
"""Predict which track an Amtrak train takes at Penn, evaluated honestly.

Track is categorical -- track 12 is not "twice" track 6 -- so this is multinomial
classification, not regression. The outcome space is restricted to the Moynihan-
accessible range (5-16), which is a building constraint rather than something the
model should spend evidence learning.

Evaluation is leave-one-day-out. Same-day rows share dispatcher state and weather,
so a random split would leak and flatter the model.
"""
import datetime, glob, json, collections
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.model_selection import LeaveOneGroupOut

MOYNIHAN = set(range(5, 17))


def load():
    rows = [json.loads(l) for f in glob.glob("data/nyp-*.jsonl") for l in open(f)]
    rows = [r for r in rows if r["field"] == "track"]
    dedup = {(r["service_date"], r["train"], r["leg"]): r for r in rows}
    recs = []
    for r in dedup.values():
        if int(r["value"]) not in MOYNIHAN:
            continue
        ref = r.get("scheduled")
        if not ref:
            continue
        sched = datetime.datetime.fromisoformat(ref)
        delay = None
        if r.get("estimated"):
            delay = (datetime.datetime.fromisoformat(r["estimated"]) - sched).total_seconds() / 60
        recs.append({
            "track": int(r["value"]),
            "route": r["route"],
            "direction": r.get("direction") or "?",
            "destination": r["destination"],
            "hour": sched.hour,
            "dow": sched.weekday(),
            "weekend": int(sched.weekday() >= 5),
            "status": r.get("status") or "?",
            "delay_min": delay if delay is not None else 0.0,
            "day": r["service_date"],
            "train": r["train"],
        })
    df = pd.DataFrame(recs)
    rare = df["route"].value_counts()
    df["route_grp"] = df["route"].where(df["route"].map(rare) >= 8, "Other")
    return df


def topk(proba, classes, y, k):
    idx = np.argsort(-proba, axis=1)[:, :k]
    hits = [y[i] in classes[idx[i]] for i in range(len(y))]
    return float(np.mean(hits))


def main():
    df = load()
    print(f"n={len(df)}  days={df['day'].nunique()}  tracks={sorted(df['track'].unique())}")
    print(f"routes kept: {sorted(df['route_grp'].unique())}\n")

    y = df["track"].values
    groups = df["day"].values
    logo = LeaveOneGroupOut()

    # ---- baselines -------------------------------------------------------
    global_mode = collections.Counter(y).most_common(1)[0]
    print(f"BASELINE 1  always predict track {global_mode[0]}: "
          f"{global_mode[1]/len(y):.1%}")

    b2_top1 = b2_top2 = 0
    for tr, te in logo.split(df, y, groups):
        modes = df.iloc[tr].groupby("route_grp")["track"].agg(
            lambda s: list(s.value_counts().index[:2]))
        fallback = list(pd.Series(y[tr]).value_counts().index[:2])
        for i in te:
            pref = modes.get(df.iloc[i]["route_grp"], fallback)
            pref = list(pref) + fallback
            b2_top1 += (y[i] == pref[0])
            b2_top2 += (y[i] in pref[:2])
    print(f"BASELINE 2  most common track for that route: "
          f"top-1 {b2_top1/len(y):.1%}   top-2 {b2_top2/len(y):.1%}")

    # ---- multinomial logit ----------------------------------------------
    cat = ["route_grp", "direction", "destination", "status"]
    num = ["hour", "dow", "weekend", "delay_min"]
    pipe = Pipeline([
        ("prep", ColumnTransformer([
            ("c", OneHotEncoder(handle_unknown="ignore"), cat),
            ("n", StandardScaler(), num)])),
        ("clf", LogisticRegression(max_iter=3000, C=0.5)),
    ])

    t1 = t2 = t3 = 0
    for tr, te in logo.split(df, y, groups):
        pipe.fit(df.iloc[tr], y[tr])
        p = pipe.predict_proba(df.iloc[te])
        cls = pipe.named_steps["clf"].classes_
        n = len(te)
        t1 += topk(p, cls, y[te], 1) * n
        t2 += topk(p, cls, y[te], 2) * n
        t3 += topk(p, cls, y[te], 3) * n
    print(f"MODEL       multinomial logit: "
          f"top-1 {t1/len(y):.1%}   top-2 {t2/len(y):.1%}   top-3 {t3/len(y):.1%}")
    print(f"\n(chance with 11 tracks: top-1 9.1%, top-2 18.2%, top-3 27.3%)")

    # ---- per-route detail ------------------------------------------------
    print("\nPER-ROUTE concentration (how predictable is each route?)")
    print(f"  {'route':<22} {'n':>4}  {'top track':>10} {'top-1':>7} {'top-2':>7}")
    for route, g in df.groupby("route"):
        if len(g) < 5:
            continue
        vc = g["track"].value_counts()
        print(f"  {route[:22]:<22} {len(g):>4}  {vc.index[0]:>10} "
              f"{vc.iloc[0]/len(g):>6.0%} {vc.iloc[:2].sum()/len(g):>7.0%}")


if __name__ == "__main__":
    main()


def honest_baselines():
    """Leave-one-day-out lookup baselines, and per-train predictability.

    In-sample concentration is badly misleading here: with ~5 observations per
    train, "the top two tracks cover 100% of sightings" is nearly guaranteed and
    means nothing. Everything below is scored on a day the table never saw.
    """
    import pandas as pd
    df = load()
    days = sorted(df["day"].unique())

    def evaluate(keycol, label):
        t1 = t2 = n = 0
        for day in days:
            tr, te = df[df.day != day], df[df.day == day]
            table = {k: list(g.track.value_counts().index[:2])
                     for k, g in tr.groupby(keycol)}
            fallback = list(tr.track.value_counts().index[:2])
            for _, row in te.iterrows():
                pref = list(table.get(row[keycol], fallback)) + fallback
                t1 += row.track == pref[0]
                t2 += row.track in pref[:2]
                n += 1
        print(f"  {label:<36} top-1 {t1/n:>6.1%}   top-2 {t2/n:>6.1%}")

    print("\nLEAVE-ONE-DAY-OUT LOOKUP BASELINES")
    evaluate("route", "most common track for ROUTE")
    evaluate("train", "most common track for TRAIN NUMBER")

    print("\nPREDICTABILITY IS NOT UNIFORM")
    print("  Station-wide averages hide that some trains are near-deterministic")
    print("  and others are close to random. Per-train, out-of-sample top-2:")
    scores = []
    for train, g in df.groupby("train"):
        if len(g) < 4:
            continue
        hits = tot = 0
        for day in g["day"].unique():
            tr, te = g[g.day != day], g[g.day == day]
            if not len(tr):
                continue
            pref = list(tr.track.value_counts().index[:2])
            for _, row in te.iterrows():
                hits += row.track in pref
                tot += 1
        if tot:
            scores.append((hits / tot, tot, train, g["route"].iloc[0]))
    scores.sort(reverse=True)
    print(f"    {'train':>5} {'route':<20} {'n':>3} {'top-2':>7}")
    for s, tot, train, route in scores[:8]:
        print(f"    {train:>5} {route[:20]:<20} {tot:>3} {s:>6.0%}")
    print("    ...")
    for s, tot, train, route in scores[-4:]:
        print(f"    {train:>5} {route[:20]:<20} {tot:>3} {s:>6.0%}")


if __name__ == "__main__":
    honest_baselines()
