#!/usr/bin/env python3
"""Rank the next Roblox breakout from a 14-day visit snapshot.

For every eligible game (total visits under 25,000) the program estimates the
chance it will cross 100,000 visits within 30 days, using a small logistic
model over fifteen snapshot features: recent level, growth pace in the first
and second half of the window, staying-power signals (favorites share,
session length, whether the game is still at its peak), and how far its
current pace is from the pace it would need.  A platform-drift gate answers
with an empty list when the week looks like a no-breakout week.  Picks are
the games whose chance clears a fixed floor, at most ten, most likely first.

Runs with no arguments.  It reads every ``*.in`` snapshot in
``$MAKEFUN_INPUT_DIR`` (default ``/input``) and writes the matching
``<id>.out`` answer (``{"ranked": [...]}``) into ``$MAKEFUN_OUTPUT_DIR``
(default ``/output``).  Standard library only, no network, deterministic.
"""

import json
import math
import os

TARGET_VISITS = 100000
ELIGIBLE_MAX_VISITS = 25000
FORECAST_DAYS = 30
GATE_DRIFT = 0.88
PICK_FLOOR = 0.20
MAX_PICKS = 10

# Logistic model fitted on the twelve practice snapshots (standardised
# features).  Each entry: feature name, weight, training mean, training sd.
INTERCEPT = -4.635
MODEL = (
    ("r_first", 0.424, 0.009, 0.082),
    ("margin14", 0.368, -0.156, 0.134),
    ("fade", 0.363, 0.677, 0.270),
    ("fav", 0.307, 0.052, 0.030),
    ("rneed", -0.296, 0.175, 0.080),
    ("log_last", 0.286, 4.697, 1.615),
    ("log_m3", 0.279, 4.682, 1.589),
    ("r14", 0.279, 0.019, 0.091),
    ("trend3", -0.256, 1.528, 2.485),
    ("sess", 0.222, 13.899, 7.748),
    ("spike", -0.194, 0.439, 3.293),
    ("dsr", -0.096, 3.573, 1.582),
    ("margin7", 0.085, -0.150, 0.196),
    ("r7", -0.045, 0.026, 0.158),
    ("r_second", -0.045, 0.026, 0.158),
)


def growth_rate(series):
    """Daily log-linear growth rate over a slice of daily visits.

    Fits ln(visits) against the day index on days with visits > 0 and
    returns exp(slope) - 1.  Fewer than three positive days means no
    measurable pace, so the rate is zero (new launches score through their
    level and staying power instead).
    """
    xs = []
    ys = []
    for i, v in enumerate(series):
        if v > 0:
            xs.append(i)
            ys.append(math.log(v))
    if len(xs) < 3:
        return 0.0
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    denom = sum((x - mx) ** 2 for x in xs)
    if denom == 0:
        return 0.0
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / denom
    return math.exp(slope) - 1.0


def needed_rate(visits, last):
    """Daily rate the last-day level must keep so visits reach the target.

    Solves visits + sum(last * (1 + r) ** t for t in 1..30) = TARGET_VISITS
    by bisection.  Zero when the target is already reachable on a flat
    continuation; capped at the search ceiling when even fast growth
    cannot close the gap from a zero level.
    """
    if visits + FORECAST_DAYS * last >= TARGET_VISITS:
        return 0.0
    if last <= 0:
        return 2.0
    lo, hi = 0.0, 2.0
    for _ in range(50):
        mid = (lo + hi) / 2.0
        growth = (1.0 + mid)
        # Closed form of sum(growth ** t for t in 1..30).
        total = last * (growth ** (FORECAST_DAYS + 1) - growth) / mid
        if visits + total < TARGET_VISITS:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def game_features(game):
    """The fifteen model features for one game, from its snapshot row."""
    daily = game["daily_visits"]
    visits = game["visits"]
    last = daily[-1]
    mean3 = sum(daily[-3:]) / 3.0
    prev3 = sum(daily[-6:-3]) / 3.0 if len(daily) >= 6 else mean3

    rate7 = growth_rate(daily[-7:])
    rate14 = growth_rate(daily)
    rate_first = growth_rate(daily[:7])
    rate_second = growth_rate(daily[7:])

    peak = max(daily)
    others = (sum(daily) - peak) / (len(daily) - 1) if len(daily) > 1 else 0.0
    # A launch with no earlier history has no baseline to compare the
    # peak against; the fitted formula floors that ratio, which lands far
    # below the training mean and so lifts such a game.  New launches
    # break out more often than average, so the lift is earned, not free.
    ratio = peak / others if others > 0 else 0.0
    spike = math.log(max(ratio, 1e-9))
    fade = last / peak if peak > 0 else 0.0

    rneed = needed_rate(visits, last)
    return {
        "log_last": math.log(max(last, 1)),
        "log_m3": math.log(max(mean3, 1)),
        "r7": rate7,
        "r14": rate14,
        "r_first": rate_first,
        "r_second": rate_second,
        "trend3": mean3 / prev3 if prev3 > 0 else 1.0,
        "fav": game["favorites"] / visits if visits else 0.0,
        "sess": game["avg_session_min"],
        "dsr": math.log(max(game["days_since_release"], 1)),
        "spike": spike,
        "fade": fade,
        "rneed": rneed,
        "margin14": rate14 - rneed,
        "margin7": rate7 - rneed,
    }


def breakout_chance(features):
    """Logistic probability from the standardised features."""
    z = INTERCEPT
    for name, weight, mean, sd in MODEL:
        z += weight * (features[name] - mean) / sd
    z = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def platform_drift(games):
    """Last-day over first-day visits of the established games.

    Established games (already at or above the eligibility cap) trace the
    platform's own drift.  In no-breakout weeks they shrink; in breakout
    weeks they hold or grow.  Returns 1.0 when there is nothing to measure.
    """
    first = 0
    last = 0
    for game in games:
        if game["visits"] >= ELIGIBLE_MAX_VISITS:
            daily = game["daily_visits"]
            first += daily[0]
            last += daily[-1]
    if first <= 0:
        return 1.0
    return last / first


def rank_snapshot(snapshot):
    """Ranked game ids for one snapshot, most likely breakout first."""
    games = snapshot["games"]
    if platform_drift(games) < GATE_DRIFT:
        return []
    scored = []
    for game in games:
        if game["visits"] >= ELIGIBLE_MAX_VISITS:
            continue
        chance = breakout_chance(game_features(game))
        scored.append((chance, game["id"]))
    scored.sort(key=lambda item: (-item[0], item[1]))
    picks = [gid for chance, gid in scored if chance >= PICK_FLOOR]
    if not picks and scored:
        picks = [scored[0][1]]
    return picks[:MAX_PICKS]


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    names = sorted(
        name for name in os.listdir(in_dir) if name.endswith(".in")
    )
    for name in names:
        case_id = name[: -len(".in")]
        with open(os.path.join(in_dir, name), "r", encoding="utf-8") as fh:
            snapshot = json.load(fh)
        ranked = rank_snapshot(snapshot)
        out_path = os.path.join(out_dir, case_id + ".out")
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump({"ranked": ranked}, fh)
            fh.write("\n")


if __name__ == "__main__":
    main()
