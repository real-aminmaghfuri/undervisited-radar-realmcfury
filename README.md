[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/real-aminmaghfuri/undervisited-radar-realmcfury/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/real-aminmaghfuri/undervisited-radar-realmcfury/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

# Undervisited Radar: Rank the Next Roblox Breakout

A single Python program (`main.py`) that looks at a snapshot of small Roblox games and names the ones most likely to break out — to reach 100,000 visits within the next 30 days — among games sitting under 25,000 visits.

Each eligible game gets a breakout probability from a 15-feature logistic regression fitted on twelve practice snapshots. The features come from the game's 14-day visit history (how fast it has been growing, how high its last day is, whether it is still at its peak or already fading), plus how much players favorite it, how long they stay per session, and how long ago it launched. A platform-drift check returns an empty list on quiet weeks where nothing breaks out, and the program only names games whose probability clears 0.20 — at least one, at most ten. Standard library only, deterministic, and fast.

This is my entry for the [Undervisited Radar bounty on make.fun](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4).

## How it works

The program reads one snapshot JSON from `$MAKEFUN_INPUT_DIR` (falling back to `/input`) and writes `{"ranked": [...]}` to `$MAKEFUN_OUTPUT_DIR` (falling back to `/output`). For every eligible game — visits under 25,000 — it computes fifteen features: log levels (last day, three-day mean), log-linear growth rates over seven and fourteen days split into the first and second week, the three-day trend, favorites share, average session length, log days since release, spike size and fade, the daily rate the game still needs to reach 100,000 visits in thirty days, and the margins between its actual growth and that needed rate. Each feature is standardized with the mean and spread fitted on the twelve practice snapshots, then combined with the logistic weights into a breakout probability.

A drift gate decides whether the week is worth answering at all: `driftEst` is the total day-14 visits divided by total day-1 visits among established games (25,000 visits or more). Below 0.88 the answer is an empty list — on the practice data that cleanly separates the three no-breakout weeks (0.81–0.82) from every breakout week (0.93 and up). Otherwise the games are ranked by probability and named while the probability clears 0.20, at least one and at most ten.

## Results

On the thirteen public examples, checked with the kit's own checker: **92 out of 100 points, 12 of 13 cases passed** at the 0.4 bar. The toy example scores a perfect 1.0, all three no-breakout weeks score 1.0 through the empty-list gate, and only p01 fails — its two breakouts sit just over the threshold and are hard to separate from noise.

The same recipe, validated honestly by leaving one snapshot out at a time: 8.36 out of 12 DCG, 11 of 12 snapshots passed, 32 of 68 breakouts caught. That puts the hidden estimate at roughly 76–88 out of 100 points — an estimate, not a promise. The model deliberately avoids raw exponential projection, which scores only 0.21 out of 12: seven-day growth rates are too noisy and explode for tiny spiky games. What separates real breakouts is sustained growth plus staying power — favorites, session length, and still sitting at the peak rather than fading.
