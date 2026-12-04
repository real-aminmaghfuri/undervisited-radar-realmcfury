[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/real-aminmaghfuri/undervisited-radar-realmcfury/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/real-aminmaghfuri/undervisited-radar-realmcfury/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

# Undervisited Radar: Rank the Next Roblox Breakout

Entry for the [Undervisited Radar bounty on make.fun](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4).

Given one snapshot of Roblox games (each with under 25,000 visits), this program ranks the ten games most likely to break out — to reach 100,000 visits within the next 30 days. It reads the snapshot from `$MAKEFUN_INPUT_DIR/<id>.in` and writes `{"ranked": [...]}` to `$MAKEFUN_OUTPUT_DIR/<id>.out`. Pure Python standard library, no network, no randomness: the same input always produces the same output, byte for byte.

## How it works

For every eligible game (fewer than 25,000 visits), the program distills the 14-day visit history into 15 features: growth rates from log-linear fits over the whole window and its two halves, the level of recent traffic, favorites share, average session length, days since release, the size of the biggest single-day spike and whether the game is still at its peak, and the daily growth it would still need to reach 100,000 visits. A logistic regression — weights fitted on the 12 practice snapshots — turns those features into a breakout probability. The loudest signals are growth in the first seven days of the window and the gap between sustained growth and the growth still required, plus staying power (favorites, session length, still at the peak). A surge in the last three days counts against a game: it usually marks a one-day spike that is already fading.

Before ranking, a platform-drift gate asks whether the week can hold a breakout at all. It compares total daily visits of established games (25,000+ visits) on day 14 versus day 1. In the practice data, weeks with no breakout sit at 0.81–0.82 while breakout weeks sit at 0.93 and above; below 0.88 the answer is an empty list. Model confidence is deliberately not used for this call — one no-breakout practice week had a top probability of 0.52.

Picks go out in probability order while P is at least 0.20, at least one pick and at most ten. The cap matters in quiet weeks: with only two breakouts, ten picks would dilute the score below the passing bar even if the top two were right.

## Results

- Practice set (13 cases, kit checker, bar 0.4): **92 of 100 points, 12 of 13 pass.** The single example scores 1.0, and all three no-breakout weeks score 1.0 through the empty-list gate. Only p01 fails — its two breakouts sit just above the 100,000 line and are nearly invisible in the snapshot.
- Honest leave-one-snapshot-out validation: 8.36/12 DCG, 11 of 12 snapshots pass at bar 0.4, 32 of 68 breakouts caught. Hidden-test estimate roughly 76–88 of 100 — an estimate from practice data, not a guarantee.
- Runtime is well under 0.2 seconds per case (cap is 2 seconds), and repeated runs are byte-identical.
