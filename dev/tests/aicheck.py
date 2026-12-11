"""Usage: aicheck.py <new battle log.jsonl> [<previous battle log.jsonl>]

A plain scorecard of how your AI team drove in a Ground Battle recording (Battle logs\\*.jsonl), each line
PASS / FAIL against a fixed limit - and, given an older log, the old value next to it, so 'better or worse' is
visible at a glance. Your own tank is left out. The map only lists living units and gives no ids, so tanks
are followed by position.
"""
import json, math, sys

LIMITS = [  # name, unit, limit, PASS when the value is ...
    ("Left the spawn (75% of the AI >150 m from every start spot)", "s", 120, "<="),
    ("Median speed of moving AI tanks (alone ~12 km/h, crowded ~6)", "km/h", 9, ">="),
    ("Moving in a crowd (teammate <30 m), share of driving time", "%", 35, "<="),
    ("Bumper to bumper in min 0.5-3 (nearest teammate <10 m)", "%", 20, "<="),
    ("Wedged on the move (two tanks <3 m apart 20 s+, off the zones)", "", 0, "<="),
    ("Stacked on a zone centre (same, inside a capture zone)", "", 0, "<="),
    ("Idle stands (still 60 s+, no enemy within 600 m, off the zones)", "", 2, "<="),
    ("  (info) stands while fighting or holding a zone", "", None, None),
    ("Team centre's distance from the spawn at minute 5", "m", 300, ">="),
    ("Your AI team's losses (from the map)", "", None, None),
]
D = lambda a, b: math.hypot(a[0] - b[0], a[1] - b[1])


def load(path):
    """[(seconds, your AI tanks, enemies, capture zones)] - your AI = blue, not you, not SPAA ('SAM' icon);
    enemies = red only (you show up yellow)."""
    rows = [json.loads(l) for l in open(path, encoding="utf-8")]
    t0, size = rows[0]["t"], 2048.0
    out = []
    for r in rows:
        objs, col = r.get("objects", []), lambda o: o.get("color[]", [0, 0, 0])
        xy = lambda o: (o["x"] * size, o["y"] * size)
        ai = [xy(o) for o in objs if o.get("type") == "ground_model" and col(o)[2] > 200 and col(o)[0] < 100
              and o.get("icon") not in ("Player", "SAM")]
        foe = [xy(o) for o in objs if o.get("type") == "ground_model" and col(o)[0] > 200 and col(o)[1] < 100]
        zones = [xy(o) for o in objs if o.get("type") == "capture_zone"]
        out.append((r["t"] - t0, ai, foe, zones))
    out = [s for s in out if s[1]]
    # drop glitch samples: most of the team 'jumping' 80 m+ in a few seconds (a bad map reading)
    kept = out[:1]
    for smp in out[1:]:
        jumps = sorted(min(math.hypot(p[0] - q[0], p[1] - q[1]) for q in kept[-1][1]) for p in smp[1])
        if jumps[len(jumps) // 2] < 80 or smp[0] - kept[-1][0] > 30:
            kept.append(smp)
    return kept


def nearest(p, pts):
    return min((D(p, q) for q in pts if q is not p), default=1e9)


def follow(S, pick, keep):
    """Spots held over time: pick(sample) -> points; a spot continues while a point stays within 'keep' m.
    Returns [x, z, first t, last t, sample at first t]."""
    spots = []
    for smp in S:
        t = smp[0]
        for p in pick(smp):
            h = next((h for h in spots if D(h, p) < keep and t - h[3] < 15), None)
            if h:
                h[3] = t
            else:
                spots.append([p[0], p[1], t, t, smp])
    return spots


def score(path):
    S = load(path)
    starts = S[0][1]
    # only samples that show most of the team count (the map sometimes lists just a few units)
    left = next((t for t, ai, _, _ in S if len(ai) >= 0.8 * len(starts) and
                 sum(min(D(p, q) for q in starts) > 150 for p in ai) >= 0.75 * len(ai)), None)
    early = [s for s in S if 30 <= s[0] <= 180]
    bumper = 100.0 * sum(sum(nearest(p, ai) < 10 for p in ai) / len(ai) for _, ai, _, _ in early) / max(1, len(early))
    pairs = lambda smp: [((p[0] + q[0]) / 2, (p[1] + q[1]) / 2) for i, p in enumerate(smp[1]) for q in smp[1][i + 1:] if D(p, q) < 3]
    in_zone = lambda h: any(D(h, z) < 40 for z in h[4][3])
    wedged = [h for h in follow(S, pairs, 6) if h[3] - h[2] >= 20]
    stands = [h for h in follow(S, lambda smp: smp[1], 4) if h[3] - h[2] >= 60]
    idle = [h for h in stands if not in_zone(h) and all(D(h, f) > 600 for f in h[4][2])]
    at5 = min(S, key=lambda s: abs(s[0] - 300))[1]
    c0 = (sum(p[0] for p in starts) / len(starts), sum(p[1] for p in starts) / len(starts))
    moved = D((sum(p[0] for p in at5) / len(at5), sum(p[1] for p in at5) / len(at5)), c0)
    lost = sum(max(0, len(a[1]) - len(b[1])) for a, b in zip(S, S[1:]))
    # driving: a tank's next position = the nearest one in the next sample (no ids); moving = over 2 km/h
    kmh, crowd = [], 0
    for a, b in zip(S, S[1:]):
        if b[0] - a[0] > 8:
            continue
        for p in a[1]:
            m = min(D(p, q) for q in b[1])
            v = m / (b[0] - a[0]) * 3.6
            if m < 60 and v > 2:
                kmh.append(v)
                crowd += nearest(p, a[1]) < 30
    speed = round(sorted(kmh)[len(kmh) // 2], 1) if kmh else 0
    return [round(left) if left is not None else 9999, speed, round(100.0 * crowd / max(1, len(kmh))), round(bumper), sum(not in_zone(h) for h in wedged),
            sum(in_zone(h) for h in wedged), len(idle), len(stands) - len(idle), round(moved), lost]


def main():
    new = score(sys.argv[1])
    old = score(sys.argv[2]) if len(sys.argv) > 2 else None
    print("%-66s %9s %9s  %s" % ("", "this run", "before" if old else "", "limit"))
    fails = 0
    for i, (name, unit, lim, how) in enumerate(LIMITS):
        v = new[i]
        ok = "" if lim is None else ("PASS" if (v <= lim if how == "<=" else v >= lim) else "FAIL")
        fails += ok == "FAIL"
        u = unit if lim is not None else ""
        print("%-66s %9s %9s  %-8s %s" % (name, "%s%s" % (v, u), ("%s%s" % (old[i], u)) if old else "",
                                            "" if lim is None else "%s %s%s" % (how, lim, unit), ok))
    print("RESULT: %s" % ("all checks pass" if not fails else "%d check(s) fail" % fails))


if __name__ == "__main__":
    main()
