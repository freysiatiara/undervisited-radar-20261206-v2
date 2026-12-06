# STATUS — Undervisited Radar v3 vs v2 (standing entry)

## Live facts (verified 2026-12-06 ~19:0x WIB)
- Bounty: Undervisited Radar: Rank the Next Roblox Breakout — free
  (entryFeeUsd null), acceptingSubmissions true, deadline 2026-12-06T20:00:00Z
  (03:00 WIB 7 Des). Paid top 15 ($493 pot, 1st $151).
- Standing entry v2 `01a23f2c-2d00-755a-a45c-12619d0e4cc3`: R1 #4234/6338,
  R2 #6616/9437, score RAW 92. Not in a paid zone.
- What RAW 92 means: the score is POINTS. Final hidden tests: 15 breakout
  weeks x 6 pts (bars 0.2/0.4/0.6) + 2 no-breakout weeks x 5 pts = 100 max.
  Each test's score is an nDCG-style rank score (correct pick at rank i
  earns 1/log2(i+1), divided by the sum over max(#picks, #breakouts)).
  Dev phase (13 public examples, same arithmetic): ex1 4 pts @bar 1.0,
  p01–p12 8 pts @bar 0.4 = 100 max. v2's rounds score 92 equals its dev
  92/100, so the rounds display the dev points.

## Gap attacked (v2's score-component weakness)
v2's dev profile: 12/13 pass, 92/100, nDCG 9.4852 — p01 FAILS at 0.2961
(bar 0.4). On p01 (quiet week, 2 breakouts) v2 ranks a 4-day launch twin
g60941 #1 above the steady 39-day grower g45301, which is the real
breakout. v2's model over-weights favorites share (g60941's twin g91975
has fav 0.09 vs g45301's 0.045) and under-weights sustained growth +
history. v3 refits the logistic from scratch on the 12 practice snapshots
with positives up-weighted x3 and drops the favorites-share feature
(ablation: keeping it costs p01; dropping it costs p04 — the two cases
cannot both be passed by any single logistic config tried; see below).

## Local benchmark — same harness, same kit checker (`eval_radar.py`)
| Test | v2 score | v3 score | delta |
|---|---|---|---|
| ex1 | 1.0000 PASS | 1.0000 PASS | 0 |
| p01 | 0.2961 FAIL | 0.4693 PASS | +0.173 |
| p02 | 0.7654 PASS | 0.7039 PASS | −0.062 |
| p03 | 0.7654 PASS | 0.7654 PASS | 0 |
| p04 | 0.4704 PASS | 0.3392 FAIL | −0.131 |
| p05 | 0.4539 PASS | 0.6238 PASS | +0.170 |
| p06 | 0.5893 PASS | 0.5272 PASS | −0.062 |
| p07 | 0.6214 PASS | 0.7027 PASS | +0.081 |
| p08 | 0.9364 PASS | 0.9364 PASS | 0 |
| p09 | 0.5869 PASS | 0.7412 PASS | +0.154 |
| p10–p12 (no-breakout) | 1.0000 PASS | 1.0000 PASS | 0 |
| TOTAL | 12/13, 92/100, nDCG 9.4852 | 12/13, 92/100, nDCG 9.8091 | +0.324 nDCG |

v3 wins 4 tests (p01, p05, p07, p09), loses 3 (p02, p04, p06), ties 6.
Honest limits, found in analysis (not hidden):
- p04's ceiling is 3/5 predictable breakouts: g11256 (level 69/day, flat)
  and g18291 are "flat at the snapshot, rise only after it" cases the
  RULES say nothing in the snapshot shows — no snapshot model can catch
  them. v3 still ranks the 3 predictable ones lower than v2 does.
- p01's other breakout g91975 (3-day launch) is a near-twin of the wrong
  pick g60941; v3 passes p01 by ranking g45301 #1, not by finding g91975.

## Generalization (leave-one-case-out, `trainer.py`, honest — model never sees the held-out case)
- v3 config: 88/96 pts (11/12 pass), nDCG 8.4541. Only p01 fails in LOO
  under the runner-up config; the shipped config fails only p04 in LOO.
- Runner-up config (keep fav10, drop logAge, w_pos 8): also 88/96 LOO
  points, LOO nDCG 8.5168 (vs shipped 8.4541) but dev nDCG only 9.5502
  (vs shipped 9.8091) and fails p01. Shipped config chosen for the
  higher dev nDCG and for passing the exact test v2 fails.
- Ensemble of the two configs tested: 80/96 LOO — rejected.
- List-length rules tested in LOO: strong-grower count (shipped) beats
  count-of-P>0.35 (72/96) and expected-count (64/96).

## Engineering checks
- Determinism: p01 run twice → byte-identical output.
- Speed: slowest single case 0.05 s wall (cap 2.0 s) incl. Python start.
- Edge cases: empty games → []; malformed JSON → [] with rc 0;
  malformed rows skipped, valid games still ranked. No crash path wipes
  an answer.
- Stdlib only, no network, no randomness.

## Verdict: GO (modest but real local win)
v3 ties v2 on dev points (92/100) and beats it on total dev nDCG
(+0.324), passing the exact test v2 fails (p01) while losing p04. Under
adu nasib the fresh entry also gets a new final-heat judgment; v2 sits
at R2 #6616, far from the paid top 15. The win is small and honestly
bounded (one test gained, one lost) — it is not a breakthrough, but it
is a measured improvement on the same benchmark, with LOO showing the
model generalizes (11/12) rather than memorizing dev.
