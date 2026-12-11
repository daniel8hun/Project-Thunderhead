"""SAM sites for the Ground Battle (26 Nov 2026) - linked air defence, era-matched, placed like a player would.

How the game links a battery (its SEAD missions, missions/templates/air_templates/war_sead_template.blk): the
launchers, tracking radars and search radars are squads, and the trigger action unitsSetSite{detector, tracker,
fireUnit} makes them one site. Proven in a Map Writer battle on 26 Nov: an S-75 battery's radar-less launchers
fired at our planes.

The rules (Dani: "same rules as players, era appropriate, not OP against trash CAS"):
- below BR 8.0: none (no SAM sites in that era; propeller CAS shouldn't meet missiles)
- BR 8.0-11.9: the older systems Gaijin gives its AI (S-75 / Buk / Buk-M1 for the East, Hawk / Hawk / Patriot
  for the West), CAPPED AT 2 LAUNCHERS like a player's site (Gaijin's air mode uses 3-6); no S-300
- BR 12.0+: only the players' own TADS of that side's nations (tankmodels/<x>_fcs.blk: exactly 2 slaved
  launchers each, supportPlanes isSlave); a side whose nations have none at this BR borrows from its closest ally
  (ALLIES - China from the USSR, Israel from the USA...), so fair match stays fair
A lost SAM vehicle costs its side tickets like a lost tank (point capture). Sites don't respawn and don't count
towards "vehicles left". Placement: 0.8-2.5 km behind the side's base, flat dry open ground, the best radar view
over the battle area (line of sight to points 80 m above it - low CAS); launchers 150-300 m to either side."""
import math

EAST = {"ussr", "china"}
# who a side borrows a TADS from when its own nations have none at this BR (closest partner first, technology and
# politics): China / USSR each other; Israel / Japan the USA; Europe among itself, then the USA / Britain
ALLIES = {"china": ["ussr"], "ussr": ["china"], "israel": ["usa"], "japan": ["usa"],
          "usa": ["britain", "germany", "japan"], "britain": ["usa", "france", "germany"],
          "germany": ["usa", "britain", "france", "italy"], "france": ["italy", "germany", "britain", "usa"],
          "italy": ["france", "germany", "usa"], "sweden": ["germany", "usa", "britain"]}
NICE = {"usa": "USA", "ussr": "USSR", "britain": "Britain", "germany": "Germany", "france": "France", "italy": "Italy",
        "japan": "Japan", "china": "China", "sweden": "Sweden", "israel": "Israel"}
# (name, side, from mid BR, launcher, tracker radar (None: the launcher's own), search radar) - classes from the
# game's aces templates/nuclear_escalation/sam_sites.blk; bands from the systems' service dates vs the ground BRs
OLD = [("S-75", "east", 8.0, "ussr_ai_sam_launcher_s_75", "ussr_ai_sam_radar_snr_75", "ussr_ai_sam_radar_p_12"),
       ("Buk", "east", 10.3, "ussr_ai_sam_launcher_9a310", None, "ussr_ai_sam_radar_9s18"),
       ("Buk-M1", "east", 11.3, "ussr_ai_sam_launcher_9a310m1", None, "ussr_ai_sam_radar_9s18m1"),
       ("Hawk (early)", "west", 8.0, "us_ai_sam_launcher_m192_early", "us_ai_sam_radar_an_mpq_33",
        "us_ai_sam_radar_an_mpq_34_cwar"),
       ("Hawk", "west", 9.7, "us_ai_sam_launcher_m192", "us_ai_sam_radar_an_mpq_46", "us_ai_sam_radar_cwar"),
       ("Patriot", "west", 11.0, "us_ai_sam_launcher_m901", "us_ai_sam_radar_an_mpq_53", "us_ai_sam_radar_cwar")]
SINCE = {"S-75": 1957, "Buk": 1980, "Buk-M1": 1983, "Hawk (early)": 1960, "Hawk": 1972, "Patriot": 1984}
# service years of the AI systems, for Historical matching (30 Nov: a 1985 battle must not get a 2022 IRIS-T)
LAUNCHERS = 2
PLAYER_FROM = 12.0
TICKETS = 5  # like a lost tank
MIN_VIEW = 0.35  # a site's radar must see at least this share of the battle area (80 m up)


def player_tads(tanks):
    """{nation: [(tads class, launcher class, br, name)]} - the players' split SAM systems."""
    out = {}
    for k, v in tanks.items():
        if k.endswith("_fcs") and k[:-4] + "_launcher" in tanks:
            out.setdefault(v["nation"], []).append((k, k[:-4] + "_launcher", v["br"], v["name"].replace(" (TADS)", "")))
    return out


def system_for(nations, lo, hi, tanks, rnd, year=None, years=None):
    """What a side fields at this BR: ("player", name, tads, launcher, lender) / ("old", name, launcher, tracker,
    search) / None. nations None = anyone. lender: the ally it was borrowed from (None = the side's own).
    year (Historical): only systems in service by then (player TADS by their tank year, AI ones by SINCE)."""
    mid = (lo + hi) / 2
    if mid < 8.0 or (year and year < min(SINCE.values())):
        return None
    new = lambda s: not year or (years or {}).get(s[0], 9999) <= year + 1
    pool = list(nations) if nations else sorted({v["nation"] for v in tanks.values()})
    cands = []
    if mid >= PLAYER_FROM:
        tads = player_tads(tanks)
        fits = lambda ns: [(s, n) for n in ns for s in tads.get(n, []) if s[2] <= hi + 0.3 and new(s)]
        cands, lender = fits(pool), None
        if not cands:  # 26 Nov (Dani): no side goes without - borrow from the closest ally that has one
            for i in range(max(len(ALLIES.get(n, [])) for n in pool) if pool else 0):
                ally = [ALLIES[n][i] for n in pool if i < len(ALLIES.get(n, [])) and ALLIES[n][i] not in pool]
                cands = fits(ally)
                if cands:
                    break
            lender = True
        if not cands and not year:
            return None
    if mid >= PLAYER_FROM and cands:
        best = min(abs(s[2] - mid) for s, _ in cands)
        s, n = rnd.choice([c for c in cands if abs(c[0][2] - mid) == best])
        return ("player", s[3], s[0], s[1], n if lender else None)
    side = "east" if rnd.choice(pool) in EAST else "west"
    fit = [s for s in OLD if s[1] == side and s[2] <= mid and (not year or SINCE[s[0]] <= year + 1)]
    if not fit:
        return None
    s = max(fit, key=lambda s: s[2])
    return ("old", s[0], s[3], s[4], s[5])


def _open(lay, x, z):
    """8 Dec (Dani): a site on a clear area - inside the map's sharp picture (outside it nothing is known about
    buildings), and no building, water, trench, woods or rock within 30 m."""
    b = lay.water_px[2] if lay.water_px else None
    if not b or not (b[0] + 40 < x < b[2] - 40 and b[1] + 40 < z < b[3] - 40):
        return False
    if getattr(lay, "rock_px", None):  # the picture's black border (Berlin) knows nothing either
        b2, (w, h) = lay.rock_box, lay.rock_wh
        px, py = int((x - b2[0]) / (b2[2] - b2[0]) * w), int((b2[3] - z) / (b2[3] - b2[1]) * h)
        if not (0 <= px < w and 0 <= py < h) or lay.rock_px[0][px, py] < 12:
            return False
    ring = [(x, z)] + [(x + r * math.cos(k * math.pi / 4), z + r * math.sin(k * math.pi / 4)) for r in (15, 30) for k in range(8)]
    if any(lay.built(px, pz) or lay.wet(px, pz) for px, pz in ring):
        return False
    return not hasattr(lay, "parkable") or all(lay.parkable(px, pz) for px, pz in ring[::4])  # walls, trenches


def _site_ok(lay, x, z, strict=False):
    if strict and not _open(lay, x, z):
        return False
    t = lay.t
    h = t.fine.height(x, z)
    if h is None or h <= t.water + 0.5 or t.slope(x, z) >= 0.12 or lay.wet(x, z) or lay.built(x, z) or \
            lay.rocky(x, z):
        return False
    if any(lay.wet(x + 25 * math.cos(k * math.pi / 2), z + 25 * math.sin(k * math.pi / 2)) for k in range(4)):
        return False  # not on the shoreline either
    # 30 Nov: an I-HAWK launcher stood in American Valley's oasis lake - inland lakes sit above sea level and
    # the map picture draws that one dark grey, not blue. A lake is a basin: skip spots well below their ring.
    ring = [t.height(x + 60 * math.cos(k * math.pi / 4), z + 60 * math.sin(k * math.pi / 4)) for k in range(8)]
    ring = [r for r in ring if r is not None]
    return not ring or sum(ring) / len(ring) - h < 6.0


def _view(lay, x, z, targets):
    """Share of the targets the site's radar (8 m up) sees over the terrain."""
    t = lay.t
    h0 = (t.fine.height(x, z) or 0.0) + 8.0
    seen = 0
    for tx, ty, tz in targets:
        d = math.hypot(tx - x, tz - z)
        n = max(4, int(d / 40))
        for k in range(1, n):
            f = k / n
            g = t.height(x + (tx - x) * f, z + (tz - z) * f)
            if g is not None and g > h0 + (ty - h0) * f - 2.0:
                break
        else:
            seen += 1
    return seen / max(1, len(targets))


def place(lay, army, n_sites, taken=(), strict=None):
    """[(x, z, [(lx, lz), (lx, lz)])] for a side's sites: behind its base, best radar view over the battle.
    8 Dec: clear areas first (_open); only if a map has too few, the rest as before."""
    if strict is None:
        out = place(lay, army, n_sites, taken, True)
        return out + (place(lay, army, n_sites - len(out), list(taken) + [s[:2] for s in out], False)
                      if len(out) < n_sites else [])
    sx, sz, ex, ez = (lay.x0, lay.z0, lay.ex, lay.ez) if army == 1 else (lay.ex, lay.ez, lay.x0, lay.z0)
    d = max(1.0, math.hypot(ex - sx, ez - sz))
    bx, bz = (sx - ex) / d, (sz - ez) / d  # "back", away from the enemy
    targets = []  # 80 m above the battle area between the bases (low CAS - what a radar spot has to see)
    for f in (0.2, 0.4, 0.6, 0.8):
        for side in (-0.35, 0.0, 0.35):
            x = lay.x0 + (lay.ex - lay.x0) * f - (lay.ez - lay.z0) * side
            z = lay.z0 + (lay.ez - lay.z0) * f + (lay.ex - lay.x0) * side
            targets.append((x, (lay.t.height(x, z) or 0.0) + 80.0, z))
    cands = []
    for dist in range(800, 2501, 100):
        for deg in range(-50, 51, 10):
            a = math.radians(deg)
            ux, uz = bx * math.cos(a) - bz * math.sin(a), bx * math.sin(a) + bz * math.cos(a)
            x, z = sx + ux * dist, sz + uz * dist
            if _site_ok(lay, x, z, strict):
                cands.append((x, z, abs(math.sin(a)) * dist))  # sideways metres off the line behind the base
    if not cands:  # small map: closer, but still behind the base
        for dist in range(400, 800, 50):
            for deg in range(-90, 91, 15):
                a = math.radians(deg)
                ux, uz = bx * math.cos(a) - bz * math.sin(a), bx * math.sin(a) + bz * math.cos(a)
                if _site_ok(lay, sx + ux * dist, sz + uz * dist, strict):
                    cands.append((sx + ux * dist, sz + uz * dist, abs(math.sin(a)) * dist))
    # best view first; then higher ground, then closer to the line behind the base
    scored = sorted(((_view(lay, x, z, targets) + (lay.t.height(x, z) or 0.0) / 5000.0 - off / 20000.0, x, z)
                     for x, z, off in cands), reverse=True)
    scored = [s for s in scored if s[0] >= MIN_VIEW]  # a radar that can't see the fight isn't placed (like a player)
    out, used = [], list(taken)
    for _, x, z in scored:
        if any(math.hypot(x - p[0], z - p[1]) < 700 for p in used):
            continue
        launchers = []
        for sgn in (1, -1):  # either side of the site, across the line to the enemy
            spot = None
            for r in (200, 150, 250, 300, 120):
                for wiggle in (0, 30, -30, 60, -60):
                    lx = x + sgn * (-bz) * r + bx * wiggle
                    lz = z + sgn * bx * r + bz * wiggle
                    if _site_ok(lay, lx, lz, strict) and abs((lay.t.height(lx, lz) or 0) - (lay.t.height(x, z) or 0)) <= 12:
                        spot = (lx, lz)  # a battery stands on roughly level ground with its radar
                        break
                if spot:
                    break
            launchers.append(spot)
        if None in launchers:
            continue
        out.append((x, z, launchers))
        used.append((x, z))
        if len(out) == n_sites:
            break
    return out


def unit(name, cls, army, x, y, z, heading, preset, crew):
    c, s = math.cos(heading), math.sin(heading)
    return f'''  tankModels{{
    name:t="{name}"
    tm:m=[[{c:.6g}, 0, {s:.6g}] [0, 1, 0] [{-s:.6g}, 0, {c:.6g}] [{x:.2f}, {y:.2f}, {z:.2f}]]
    unit_class:t="{cls}"
    objLayer:i=1
    closed_waypoints:b=no
    isShipSpline:b=no
    shipTurnRadius:r=100
    weapons:t="{preset}"
    bullets0:t=""
    bullets1:t=""
    bullets2:t=""
    bullets3:t=""
    bulletsCount0:i=0
    bulletsCount1:i=0
    bulletsCount2:i=0
    bulletsCount3:i=0
    crewSkillK:r={crew}
    applyAllMods:b=yes

    props{{
      army:i={army}
      count:i=1
      formation_type:t="rows"
      formation_div:i=3
      formation_step:p2=2.5, 2
      formation_noise:p2=0.1, 0.1
      attack_type:t="fire_at_will"
      use_search_radar:b=yes
      isDelayed:b=no
    }}

    way{{}}
  }}

'''


def _years():
    try:
        import ground_battle
        return ground_battle.YEARS
    except Exception:
        return {}


def build(lay, cfg, era, mine, theirs, tanks, rnd, skill, capture, trigger, killed, tickets, squad, INIT, wait):
    """Everything the battle needs: {"units": [...], "squads": "...", "triggers": [...], "note": "..."}.
    The helpers come from ground_battle (so this file stays in step with it)."""
    lo, hi = era[3]
    out = {"units": [], "squads": "", "triggers": [], "note": ""}
    notes, taken = [], []
    plan = []  # first both sides (system, sites), then - with fair match on - the same number for both
    for army, key, nations, who in ((2, "sam_red", theirs, "enemy"), (1, "sam_blue", mine, "your team")):
        n = int(cfg.get(key, 0) or 0)
        if n <= 0:
            continue
        sysm = system_for(nations, lo, hi, tanks, rnd, era[4] if len(era) > 4 else None, _years())
        if not sysm:
            notes.append("no SAM site for %s at this BR" % who)
            continue
        sites = place(lay, army, n, taken)
        taken += [(x, z) for x, z, _ in sites]
        if not sites:
            notes.append("no spot behind %s base where a SAM radar sees the battle" % ("the enemy" if army == 2 else "your"))
            continue
        plan.append([army, who, n, sysm, sites, len(sites)])
    if cfg.get("fair") and len(plan) == 2 and cfg.get("sam_red") == cfg.get("sam_blue"):
        even = min(len(p[4]) for p in plan)  # 26 Nov: fair match = as many sites as the other side
        for p in plan:
            p[4] = p[4][:even]
    for army, who, n, sysm, sites, placed in plan:
        sx, sz, ex, ez = (lay.x0, lay.z0, lay.ex, lay.ez) if army == 1 else (lay.ex, lay.ez, lay.x0, lay.z0)
        tag = "Blue" if army == 1 else "Red"
        var = "MW_%s_Tickets" % tag
        for i, (x, z, launchers) in enumerate(sites, 1):
            head = math.atan2(ez - z, ex - x)
            base = "MW_SAM_%s_%d" % (tag, i)
            fire, track, detect = [], [], []
            if sysm[0] == "player":
                _, name, tads, lcls, lender = sysm
                if lender:
                    name += " (borrowed from %s)" % NICE.get(lender, lender)
                p = lambda c: tanks.get(c, {}).get("preset", "")
                out["units"].append(unit(base + "_TADS", tads, army, x, lay.ground(x, z), z, head, p(tads), skill["crew"]))
                track = detect = [base + "_TADS"]
                for j, (lx, lz) in enumerate(launchers, 1):
                    fire.append("%s_TEL%d" % (base, j))
                    out["units"].append(unit(fire[-1], lcls, army, lx, lay.ground(lx, lz), lz, head, p(lcls), skill["crew"]))
            else:
                _, name, lcls, tcls, dcls = sysm
                for j, (lx, lz) in enumerate(launchers[:LAUNCHERS], 1):
                    fire.append("%s_Launcher%d" % (base, j))
                    out["units"].append(unit(fire[-1], lcls, army, lx, lay.ground(lx, lz), lz, head, "", skill["crew"]))
                for role, cls, dx, lst in (("Tracker", tcls, 12, track), ("Search", dcls, -12, detect)):
                    if cls:
                        ux, uz = x + math.cos(head + math.pi / 2) * dx, z + math.sin(head + math.pi / 2) * dx
                        lst.append("%s_%s" % (base, role))
                        out["units"].append(unit(lst[-1], cls, army, ux, lay.ground(ux, uz), uz, head, "", skill["crew"]))
                if not track:  # Buk: each launcher (TELAR) guides its own missiles
                    track = fire
            for role, members in (("Fire", fire), ("Track", track), ("Detect", detect)):
                out["squads"] += squad("%s_%s" % (base, role), members, x, lay.ground(x, z), z)
            out["triggers"].append(trigger(base + "_Link", INIT, "", wait(2) +
                                           '      unitsSetSite{\n        missileChannelsMax:i=1\n'
                                           '        detector:t="%s_Detect"\n        tracker:t="%s_Track"\n'
                                           '        fireUnit:t="%s_Fire"\n        object_type:t="isActive"\n      }\n'
                                           % (base, base, base)))
            for u in sorted(set(fire + track + detect)):  # 9 Dec: always - the flight recorder logs SAM losses
                out["triggers"].append(trigger(u + "_Lost", every_2(), killed(u), tickets(var, TICKETS)
                                               if capture and not cfg.get("ticket_bar") else ""))
        notes.append("%s SAM: %s x%d%s" % (who, name, len(sites), " (fair match: as many as the other side)"
                                              if len(sites) < placed else " (no good spot for more)"
                                              if len(sites) < n else ""))
    out["note"] = "; ".join(notes)
    return out


def every_2():
    return "      periodicEvent{\n        time:r=2\n      }\n"
