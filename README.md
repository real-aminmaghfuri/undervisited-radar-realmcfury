[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/real-aminmaghfuri/undervisited-radar-realmcfury/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/real-aminmaghfuri/undervisited-radar-realmcfury/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

This repo is my entry for the [Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4) bounty.

# Undervisited Radar

A forecaster that reads one snapshot of Roblox game records and ranks the
games under 25,000 total visits most likely to pass 100,000 visits within
the 30 days after the snapshot.

`main.py` (Python 3.13, standard library only) reads the snapshot from
`$MAKEFUN_INPUT_DIR/<id>.in` (default `/input`) and writes its ranked
shortlist of at most 10 game ids to `$MAKEFUN_OUTPUT_DIR/<id>.out`
(default `/output`), as JSON `{"ranked": [...]}`.

How it picks: each eligible game is scored from its 14 days of daily
visits — recent level, growth rate, whether the growth is sustained or a
single-day spike — plus staying-power signals (share of visits that
became favorites, average session length) and the platform's own drift
that week. Games are ranked by their fitted chance of breaking out, and
the list is sized to the week's expected number of breakouts: a week
with no breakout in sight gets an empty list, a viral week gets ten.

## Run it locally

    mkdir -p out && MAKEFUN_INPUT_DIR=examples/input MAKEFUN_OUTPUT_DIR=out python3 main.py

Score one answer with the kit's checker:

    node <kit>/examples/reference/checker/pack/main.ts <input> <reference> <answer>
