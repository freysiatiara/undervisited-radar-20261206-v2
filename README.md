# undervisited-radar-20261206-v2

Undervisited Radar v3 — rank the next Roblox breakout. A logistic
P(breakout) ranker over one JSON snapshot: level, sustained 7-day growth,
headroom to 100k, session length, history length, spike flags, age,
consistency, 7-day log-slope and a 30-day log-linear projection, with
positive examples up-weighted x3 in the fit. Spike filter (one-day jump
> 3x, or last day > 60% of the 14-day total), week-kind gate from the
platform drift of established games (empty list on no-breakout weeks),
and adaptive list length from the count of strong growers.

Run it: `python3 main.py <snapshot.in> <answer.out>` (also reads
/input/<id>.in and writes /output/<id>.out, as the grader runs it).
Stdlib only, deterministic, no network.

- Bounty: https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4
- [![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
- [![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/freysiatiara/undervisited-radar-20261206-v2/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
- [![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/freysiatiara/undervisited-radar-20261206-v2/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
