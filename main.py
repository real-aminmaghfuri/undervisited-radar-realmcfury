"""Undervisited Radar — rank the eligible games most likely to break out.

Reads one snapshot (games with 14 days of daily visits) and writes the ids
most likely to reach 100,000 total visits within 30 days. The ranking comes
from a 15-feature logistic model fitted on the 12 practice snapshots (see
DATA-ANALYSIS.md section 6), plus a platform-drift gate that answers with an
empty list on weeks where nothing breaks out.
"""

import json
import math
import os

TARGET = 100_000
ELIGIBLE_BELOW = 25_000
GATE_DRIFT = 0.88
PICK_FLOOR = 0.20
MAX_PICKS = 10
INTERCEPT = -4.635

# (weight, mean, sd) per feature, from the fit on all 12 practice snapshots.
PARAMS = {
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


def log_rate(days):
    """Slope of ln(daily) against day index, positive days only.

    Fewer than three positive days means no usable slope, so 0.
    """
    pts = [(i, math.log(v)) for i, v in enumerate(days) if v > 0]
    if len(pts) < 3:
        return 0.0
    mx = sum(p[0] for p in pts) / len(pts)
    my = sum(p[1] for p in pts) / len(pts)
    num = sum((x - mx) * (y - my) for x, y in pts)
    den = sum((x - mx) ** 2 for x, _ in pts)
    return num / den if den else 0.0


def _growth(last, rate):
    """Visits added over 30 days if each day grows by `rate` from `last`."""
    total = 0.0
    term = last * (1.0 + rate)
    for _ in range(30):
        total += term
        term *= (1.0 + rate)
    return total


def needed_rate(visits, last):
    """Daily rate needed for visits + 30 days of growth to reach TARGET."""
    target = TARGET - visits
    if target <= 0:
        return 0.0
    if last <= 0:
        return 1.0
    if 30 * last >= target:
        return 0.0
    lo, hi = 0.0, 1.0
    while _growth(last, hi) < target and hi < 64.0:
        hi *= 2.0
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if _growth(last, mid) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def features(game):
    d = game["daily_visits"]
    visits = game["visits"]
    last = d[-1]
    m3 = sum(d[-3:]) / len(d[-3:])
    prev = d[-6:-3]
    prev3 = sum(prev) / len(prev) if prev else 0.0
    top = max(d)
    top_i = d.index(top)
    rest = d[:top_i] + d[top_i + 1:]
    mean_rest = sum(rest) / len(rest) if rest else 0.0
    if mean_rest > 0:
        spike = math.log(top / mean_rest)
    else:
        # No baseline to compare against (a one-day launch whose other days
        # are all zero): the analyst's fit uses log(1e-9) here, which lifts
        # such launches instead of scoring them as flat.
        spike = math.log(1e-9)
    r7 = log_rate(d[-7:])
    r14 = log_rate(d)
    rneed = needed_rate(visits, last)
    return {
        "log_last": math.log(max(last, 1)),
        "log_m3": math.log(max(m3, 1)),
        "r7": r7,
        "r14": r14,
        "r_first": log_rate(d[:7]),
        "r_second": log_rate(d[7:]),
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


def breakout_prob(feats):
    z = INTERCEPT
    for name, (w, mean, sd) in PARAMS.items():
        z += w * (feats[name] - mean) / sd
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    ez = math.exp(z)
    return ez / (1.0 + ez)


def platform_drift(games):
    """Day-14 / day-1 total daily visits, established games only."""
    first = 0
    last = 0
    for g in games:
        if g["visits"] >= ELIGIBLE_BELOW:
            d = g["daily_visits"]
            first += d[0]
            last += d[-1]
    if first <= 0:
        return 1.0
    return last / first


def forecast(snapshot):
    games = snapshot.get("games", [])
    if platform_drift(games) < GATE_DRIFT:
        return []
    scored = []
    for g in games:
        if g["visits"] >= ELIGIBLE_BELOW:
            continue
        scored.append((breakout_prob(features(g)), g["id"]))
    scored.sort(key=lambda t: (-t[0], t[1]))
    picks = [gid for p, gid in scored if p >= PICK_FLOOR][:MAX_PICKS]
    if not picks and scored:
        picks = [scored[0][1]]
    return picks


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    for name in sorted(os.listdir(in_dir)):
        if not name.endswith(".in"):
            continue
        case = name[:-3]
        with open(os.path.join(in_dir, name), "r", encoding="utf-8") as fh:
            snap = json.load(fh)
        answer = {"ranked": forecast(snap)}
        with open(os.path.join(out_dir, case + ".out"), "w", encoding="utf-8") as fh:
            json.dump(answer, fh)
            fh.write("\n")


if __name__ == "__main__":
    main()
