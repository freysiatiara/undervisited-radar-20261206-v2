"""Undervisited Radar: rank the next Roblox breakout (v3).

Reads one snapshot ({"snapshot_date": ..., "games": [...]}) from
/input/<id>.in and writes {"ranked": [...]} (at most 10 eligible game ids,
most likely breakout first) to /output/<id>.out.

Method (v3, fitted on the kit's 12 public practice snapshots with
leave-one-case-out validation):
  * per game, a logistic model estimates P(breakout) from level, sustained
    growth, headroom to 100k, session length, history length, spike flags,
    age, consistency, the 7-day log-slope and a 30-day log-linear
    projection. Positive examples are up-weighted x3 in the fit (2.9%
    base rate), which is what lifts ranking quality at the top of the
    list; L2 = 1.0. LOO: 11/12 practice cases pass at the 0.4 bar
    (nDCG 8.45); the one LOO failure is p04, whose two missed breakouts
    are flat-at-snapshot games that start rising only after it (the
    RULES say nothing in the snapshot shows those).
  * a single-day jump > 3x, or a last day holding > 60% of the 14-day
    total with >= 3 nonzero days, is a spike: spikes essentially never
    break out and are scored ~0 by the spike flag.
  * the week kind is read from the platform drift of established
    (>= 25k visits) games: median last-7/first-7 daily-visits ratio
    plus median day-over-day log-growth. Below 0.865 the week is a
    no-breakout week -> empty list (dev: no-breakout weeks 0.807-0.834,
    breakout weeks 0.895-1.269).
  * otherwise the list length is max(3, #strong growers), capped at 10,
    where a strong grower is an eligible, non-spike game with >= 6
    nonzero days, recent level > 300 and short-window log-growth > 0.12.

Stdlib only, no network, deterministic.
"""

import json
import math
import os
import sys

# Logistic weights fitted on the 12 public practice snapshots (see STATUS.md
# for the fitting procedure and LOO numbers). Feature order: logL, b_sus,
# logNeed, sess10, nz7, spike, logAge, cons, b7, proj.
W = [1.339613, 1.277163, 0.025774, 0.767279, 0.539798,
     -2.459655, -0.204172, 0.094839, -0.470360, 0.755549]
B0 = -5.017118
MU = [4.668517, 0.026018, 11.446982, 1.341058, 1.704516,
      0.100215, 0.893194, 0.706812, 0.019892, 0.131748]
SD = [1.575144, 0.080698, 0.071477, 0.665169, 0.575394,
      0.300287, 0.395436, 0.191306, 0.144343, 0.257513]

JUMP_THR = 3.0
CONC_THR = 0.60
CONC_MIN_NZ = 3
WEEK_GATE = 0.865
PROJ_DECAY = 0.97
PROJ_HORIZON = 30
STRONG_B = 0.12
STRONG_L = 300.0

def median(vals):
    v = sorted(vals)
    n = len(v)
    if n == 0:
        return 0.0
    if n % 2:
        return float(v[n // 2])
    return (v[n // 2 - 1] + v[n // 2]) / 2.0


def log_slope(pts):
    """Least-squares slope of log(value) vs index for [(i, log y), ...]."""
    n = len(pts)
    if n < 2:
        return 0.0
    xm = sum(p[0] for p in pts) / n
    ym = sum(p[1] for p in pts) / n
    den = sum((p[0] - xm) ** 2 for p in pts)
    if den == 0:
        return 0.0
    return sum((p[0] - xm) * (p[1] - ym) for p in pts) / den


def project_30d(d, visits):
    """30-day log-linear projection; returns P_proj or None (too short).

    Fits a least-squares line to log daily-visits over the last 7 nonzero
    days, clamps the slope, and extrapolates 30 days ahead with per-day
    decay (growth fades). P_proj is the sigmoid of log(projected / 100k):
    a game projected to exactly 100k scores 0.5.
    """
    pts = [(i, math.log(max(y, 1))) for i, y in enumerate(d) if y and y > 0][-7:]
    if len(pts) < 3:
        return None
    slope = max(min(log_slope(pts), 0.35), -0.20)
    last_log = pts[-1][1]
    projected = 0.0
    for t in range(1, PROJ_HORIZON + 1):
        projected += math.exp(last_log + slope * (PROJ_DECAY ** (t - 1)) * t)
    total = visits + projected
    z = 2.0 * math.log(max(total, 1.0) / 100000.0)
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    ez = math.exp(z)
    return ez / (1.0 + ez)

def game_features(g):
    """Feature dict for one game: level, sustained growth, headroom,
    session length, history length, spikes, age, consistency, trend
    slope and the 30-day projection."""
    d = g.get("daily_visits") or []
    visits = g.get("visits") or 0
    nz_idx = [i for i, y in enumerate(d) if y and y > 0]
    nz = [d[i] for i in nz_idx]
    jump = 0.0
    for i in range(1, len(d)):
        if d[i - 1] is not None and d[i - 1] >= 30 and d[i]:
            jump = max(jump, d[i] / d[i - 1])
    level = median(nz[-3:]) if nz else 0.0
    if len(nz) >= 6:
        b_raw = math.log(max(median(nz[-3:]), 1.0) / max(median(nz[-6:-3]), 1.0)) / 3.0
        w = 1.0
    elif len(nz) >= 2:
        span = max(nz_idx[-1] - nz_idx[0], 1)
        b_raw = math.log(max(nz[-1], 1.0) / max(nz[0], 1.0)) / span
        w = (len(nz) - 1) / 8.0
    else:
        b_raw = 0.10
        w = 0.0
    b_short = w * b_raw + (1.0 - w) * 0.10
    # Sustained growth: median of the last 7 nonzero days vs the median
    # of the 7 nonzero days before them, as log-growth per day, shrunk
    # toward a 0.10/day prior. A 7-day window cannot be faked by one hot
    # day the way a 3-day window can.
    b_sus = b_short
    if len(nz) >= 4:
        recent7 = nz[-7:]
        prior7 = nz[-14:-7] if len(nz) > 7 else nz[:-7]
        if len(prior7) >= 3 and median(prior7) > 0:
            raw = math.log(max(median(recent7), 1.0) / max(median(prior7), 1.0)) / 7.0
            ws = len(prior7) / 7.0
            b_sus = ws * raw + (1.0 - ws) * 0.10
    total14 = sum(d)
    conc = (d[-1] / total14) if len(nz) >= CONC_MIN_NZ and total14 > 0 else 0.0
    spike = 1.0 if (jump > JUMP_THR or conc > CONC_THR) else 0.0
    p_proj = project_30d(d, visits)
    cons = (min(nz[-3:]) / max(nz[-3:])) if len(nz) >= 3 and max(nz[-3:]) > 0 else 1.0
    pts = [(i, math.log(max(y, 1))) for i, y in enumerate(d[-7:]) if y and y > 0]
    b7 = log_slope(pts) if len(pts) >= 3 else b_short
    return {
        "logL": math.log(max(level, 1.0)),
        "b_sus": b_sus,
        "b_short": b_short,
        "logNeed": math.log(max(100000 - visits, 1.0)),
        "sess10": min(max(g.get("avg_session_min") or 0.0, 0.0), 25.0) / 10.0,
        "nz7": min(len(nz), 14) / 7.0,
        "spike": spike,
        "logAge": math.log(max(g.get("days_since_release") or 1, 1)) / 4.0,
        "cons": cons,
        "b7": b7,
        "proj": p_proj if p_proj is not None else 0.5,
        "level": level,
        "nz": len(nz),
    }

def breakout_prob(f):
    """P(breakout) from the fitted logistic model (standardised inputs)."""
    x = [
        f["logL"],
        f["b_sus"],
        f["logNeed"],
        f["sess10"],
        f["nz7"],
        f["spike"],
        f["logAge"],
        f["cons"],
        f["b7"],
        f["proj"],
    ]
    z = B0
    for wi, xi, mu, sd in zip(W, x, MU, SD):
        z += wi * (xi - mu) / sd
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    ez = math.exp(z)
    return ez / (1.0 + ez)


def week_signal(games):
    """Platform drift from established games (>= 25k visits): median
    last-7/first-7 daily-visits ratio plus median day-over-day log
    growth. Below WEEK_GATE the week had no breakouts."""
    ratios = []
    dods = []
    for g in games:
        if (g.get("visits") or 0) < 25000:
            continue
        d = g.get("daily_visits") or []
        if not isinstance(d, list) or len(d) < 2:
            continue
        if not all(isinstance(y, (int, float)) and not isinstance(y, bool)
                   and y >= 0 for y in d):
            continue
        b0 = median(d[:7])
        if b0 > 0:
            ratios.append(median(d[-7:]) / b0)
        grows = [math.log(d[i] / d[i - 1]) for i in range(1, len(d))
                 if d[i - 1] is not None and d[i - 1] >= 30 and d[i]]
        if grows:
            dods.append(median(grows))
    mr = median(ratios) if ratios else 1.0
    dod = median(dods) if dods else 0.0
    return mr + dod

def rank_games(games):
    def valid_series(d):
        """A usable daily-visits series: a list of numbers, all >= 0.
        Short histories are valid -- the model shrinks growth for them.
        Anything else is malformed and the game is skipped outright: one
        bad row must never wipe the whole answer."""
        if not isinstance(d, list) or not d:
            return False
        return all(isinstance(y, (int, float)) and not isinstance(y, bool)
                   and y >= 0 for y in d)

    eligible = [g for g in games
                if (g.get("visits") or 0) < 25000
                and valid_series(g.get("daily_visits"))]
    if not eligible:
        return []
    scored = []
    for g in eligible:
        f = game_features(g)
        scored.append((breakout_prob(f), g.get("id"), f))
    # Deterministic tie-break: equal probabilities rank by game id. Ids
    # are coerced to str so a single non-string id cannot crash the sort.
    scored.sort(key=lambda t: (-t[0], str(t[1] or "")))
    if week_signal(games) < WEEK_GATE:
        return []
    strong = 0
    for _, _, f in scored:
        if (not f["spike"] and f["b_short"] > STRONG_B
                and f["level"] > STRONG_L and f["nz"] >= 6):
            strong += 1
    k = min(10, max(3, strong))
    out = []
    seen = set()
    for _, gid, _ in scored:
        if gid is None or gid in seen:
            continue
        seen.add(gid)
        out.append(gid)
        if len(out) >= k:
            break
    return out


def find_input():
    in_dir = "/input"
    try:
        names = sorted(os.listdir(in_dir))
    except OSError:
        names = []
    for name in names:
        if name.endswith(".in"):
            return os.path.join(in_dir, name), name[:-3]
    if len(sys.argv) > 1:
        path = sys.argv[1]
        base = os.path.basename(path)
        cid = base[:-3] if base.endswith(".in") else base
        return path, cid
    return None, None


def main():
    in_path, cid = find_input()
    if len(sys.argv) > 2:
        out_path = sys.argv[2]
    elif cid:
        out_path = os.path.join("/output", cid + ".out")
    else:
        out_path = "/output/out.out"
    ranked = []
    try:
        if in_path:
            with open(in_path, "r", encoding="utf-8") as fh:
                snap = json.load(fh)
            games = snap.get("games") or []
            ranked = rank_games(games)
    except Exception:
        ranked = []
    try:
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
    except OSError:
        pass
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"ranked": ranked}))
    os.chmod(out_path, 0o644)


if __name__ == "__main__":
    main()
