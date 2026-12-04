#!/usr/bin/env python3
"""Undervisited Radar — rank the next Roblox breakout.

Given a snapshot of small Roblox games, name the ones most likely to reach
100,000 visits within the next 30 days. Each eligible game (under 25,000
visits) gets a breakout probability from a fifteen-feature logistic model
fitted on the twelve practice snapshots. A platform-drift gate answers with
an empty list on quiet weeks where nothing breaks out, and only games whose
probability clears 0.20 are named, at least one and at most ten.

Reads every ``*.in`` file in ``$MAKEFUN_INPUT_DIR`` (default ``/input``) and
writes the matching ``*.out`` (``{"ranked": [...]}``) into
``$MAKEFUN_OUTPUT_DIR`` (default ``/output``). Standard library only, no
clock, no randomness, deterministic.
"""

import json
import math
import os
import sys

# Logistic weights, means and spreads fitted on all twelve practice
# snapshots (DATA-ANALYSIS.md section 6). Features are standardised before
# the dot product; the intercept is -4.635.
INTERCEPT = -4.635
WEIGHTS = {
    # name: (weight, mean, sd)
    "r_first": (0.424, 0.009, 0.082),
    "margin14": (0.368, -0.156, 0.134),
    "fade": (0.363, 0.677, 0.270),
    "fav": (0.307, 0.052, 0.030),
    "rneed": (-0.296, 0.175, 0.080),
    "log_last": (0.286, 4.697, 1.615),
    "log_m3": (0.279, 4.682, 1.589),
    "r14": (0.279, 0.019, 0.091),
    "trend3": (-0.256, 1.528, 2.485),
    "sess": (0.222, 13.899, 7.748),
    "spike": (-0.194, 0.439, 3.293),
    "dsr": (-0.096, 3.573, 1.582),
    "margin7": (0.085, -0.150, 0.196),
    "r7": (-0.045, 0.026, 0.158),
    "r_second": (-0.045, 0.026, 0.158),
}

GATE = 0.88      # driftEst below this -> answer with an empty list
P_FLOOR = 0.20   # name a game only while its probability clears this
MAX_PICKS = 10


def log_rate(days, start, end):
    """Log-linear growth rate over days[start:end].

    Ordinary least squares of ln(daily) against the day index, using only
    days with a positive count. Fewer than three positive days means no
    measurable slope, so the rate is 0.
    """
    pts = [(i, math.log(v)) for i, v in enumerate(days[start:end], start) if v > 0]
    if len(pts) < 3:
        return 0.0
    n = len(pts)
    mx = sum(x for x, _ in pts) / n
    my = sum(y for _, y in pts) / n
    num = sum((x - mx) * (y - my) for x, y in pts)
    den = sum((x - mx) ** 2 for x, _ in pts)
    return num / den if den else 0.0


def needed_rate(visits, last):
    """Daily growth rate the game still needs to reach 100,000 visits.

    Solves visits + sum_{t=1..30} last * (1 + r)^t = 100,000 by bisection.
    Zero when the goal is already met by thirty flat days at the last level.
    """
    if visits + 30 * last >= 100000:
        return 0.0

    def total(r):
        if r <= 0.0:
            return visits + 30 * last
        return visits + last * (1.0 + r) * ((1.0 + r) ** 30 - 1.0) / r

    lo, hi = 0.0, 10.0
    while total(hi) < 100000 and hi < 1e6:
        hi *= 2.0
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if total(mid) < 100000:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def game_features(game):
    """The fifteen model features for one eligible game."""
    d = game["daily_visits"]
    visits = game["visits"]
    last = d[-1]
    m3 = sum(d[-3:]) / 3.0
    prev3 = sum(d[8:11]) / 3.0

    top = max(d)
    baseline = (sum(d) - top) / 13.0
    if baseline > 0:
        spike = math.log(top / baseline)
    else:
        # A launch with no earlier baseline has no meaningful spike at all.
        # Give it a strongly negative floor instead of a neutral zero, so a
        # one-day-old game is judged on its level and staying power, not on
        # a spike it never had.
        spike = math.log(1e-9)

    r14 = log_rate(d, 0, 14)
    r7 = log_rate(d, 7, 14)
    rneed = needed_rate(visits, last)

    return {
        "log_last": math.log(max(last, 1)),
        "log_m3": math.log(max(m3, 1)),
        "r7": r7,
        "r14": r14,
        "r_first": log_rate(d, 0, 7),
        "r_second": r7,
        "trend3": (m3 / prev3) if prev3 > 0 else 1.0,
        "fav": (game["favorites"] / visits) if visits > 0 else 0.0,
        "sess": game["avg_session_min"],
        "dsr": math.log(game["days_since_release"]),
        "spike": spike,
        "fade": (last / top) if top > 0 else 0.0,
        "rneed": rneed,
        "margin14": r14 - rneed,
        "margin7": r7 - rneed,
    }


def breakout_probability(feats):
    """Logistic probability from the standardised features."""
    z = INTERCEPT
    for name, (w, mean, sd) in WEIGHTS.items():
        z += w * (feats[name] - mean) / sd
    return 1.0 / (1.0 + math.exp(-z))


def drift_est(games):
    """Platform drift among established games (visits >= 25,000).

    Total last-day daily visits divided by total first-day daily visits.
    Quiet weeks sit near 0.81; breakout weeks never drop below 0.93. The
    last day is used (not a fixed index) so short snapshots still work.
    """
    big = [g for g in games if g["visits"] >= 25000]
    day1 = sum(g["daily_visits"][0] for g in big)
    day_last = sum(g["daily_visits"][-1] for g in big)
    if day1 <= 0:
        return 1.0
    return day_last / day1


def rank_snapshot(snapshot):
    """Ranked ids for one snapshot, or [] on a quiet week."""
    games = snapshot["games"]
    if drift_est(games) < GATE:
        return []
    scored = []
    for game in games:
        if game["visits"] >= 25000:
            continue
        p = breakout_probability(game_features(game))
        scored.append((p, game["id"]))
    scored.sort(key=lambda item: -item[0])
    picks = []
    for p, gid in scored:
        if len(picks) >= MAX_PICKS:
            break
        if p >= P_FLOOR or not picks:
            picks.append(gid)
        else:
            break
    return picks


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    for name in sorted(os.listdir(in_dir)):
        if not name.endswith(".in"):
            continue
        case = name[:-3]
        with open(os.path.join(in_dir, name), encoding="utf-8") as fh:
            snapshot = json.load(fh)
        ranked = rank_snapshot(snapshot)
        with open(os.path.join(out_dir, case + ".out"), "w", encoding="utf-8") as fh:
            json.dump({"ranked": ranked}, fh)
            fh.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
