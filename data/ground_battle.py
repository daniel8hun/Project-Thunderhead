"""Ground Battle tab for the Ask3lad Map Writer: you plus AI tanks against an AI enemy tank team.

Builds a mission from Ask3lad's Ground mission (his app rewrites it on every Apply, so your tank and its
loadout are always current), on the map and spot picked in the Map Writer tab. The AI tanks, their nations,
battle ratings, roles and best shells come from battle.json ("tanks", made by make_ground.py from the game
files); close air support aircraft and their bomb / rocket loadouts from its "aircraft" part.
Modes: Team deathmatch, or Point capture (points you can drag on the preview map).
Shares its mission helpers, nations and sides with air_battle.py.
"""
import io, json, math, os, random, re

import air_battle
from air_battle import (DATA, NATIONS, NAME, NATO, WW2_SIDES, POSTWAR_SIDES, top_block, children, tm, 
                        hint, killed, every, wait, INIT, armada, attack, squad)

GROUND_MISSION = "ask3lad_testdrive.blk"
TANKS = DATA.get("tanks", {})  # every tank, also ones only YOU can drive (for matching your vehicle)
AI_TANKS = {k: v for k, v in TANKS.items() if not v.get("player_only")}  # split SAM parts: never given to the AI
# 5 Dec: the BRs to pick from (the game's steps, x.0 / x.3 / x.7) up to the top tier the AI tanks reach
BR_STEPS = [b for b in (round(i + f, 1) for i in range(1, 16) for f in (0.0, 0.3, 0.7))
            if b <= max((v["br"] for v in AI_TANKS.values()), default=13.3)]
# 20 Dec (Dani): aircraft go by the BR the game gives them in ground battles ("gbr"; the air one where it has none)
PLANES = {k: dict(v, br=v.get("gbr", v["br"])) for k, v in air_battle.ai_planes(DATA.get("aircraft", {})).items()}
try:  # 27 Nov: service year per tank, for Historical matching (dev/generators/make_tank_years.py)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tank_years.json"), encoding="utf-8") as _f:
        _y = json.load(_f)
        YEARS, YEAR_BY_EQUIPMENT = _y.get("tanks", {}), set(_y.get("by_equipment", []))
except (OSError, ValueError):
    YEARS, YEAR_BY_EQUIPMENT = {}, set()  # no nuclear event copies (see air_battle.ai_planes)
try:  # 30 Nov: service year per aircraft, for Historical matching (dev/generators/make_plane_years.py)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "plane_years.json"), encoding="utf-8") as _f:
        PLANE_YEARS = json.load(_f).get("planes", {})
except (OSError, ValueError):
    PLANE_YEARS = {}
for _k, _v in PLANES.items():
    _v["year"] = air_battle.AI_PLANES[_k]["year"] = PLANE_YEARS.get(_k)


def ww2_era(era):
    """By BR, a WW2 battle: only aircraft of the war (30 Nov: a Pucara and Wyverns around a Tiger II)."""
    lo, hi = era[3]
    return ((lo + hi) / 2 if era[0].startswith(("Auto", "BR ")) else hi) < 7.0
# label, your nations, enemy nations, BR range
PRESETS = [
    ("Early war 1939-41 (any nations)", None, None, (1.0, 2.7)),
    ("France 1940: Britain/France vs Germany", ["britain", "france"], ["germany"], (1.7, 3.3)),
    ("North Africa 1941-43: Britain/USA vs Germany/Italy", ["britain", "usa"], ["germany", "italy"], (2.3, 4.0)),
    ("Eastern Front 1941-42: USSR vs Germany", ["ussr"], ["germany"], (2.7, 4.3)),
    ("Pacific 1942-45: USA/Britain vs Japan", ["usa", "britain"], ["japan"], (1.7, 4.0)),
    ("Eastern Front 1943-45: USSR vs Germany", ["ussr"], ["germany"], (4.0, 6.3)),
    ("Western Front 1944-45: USA/Britain/France vs Germany", ["usa", "britain", "france"], ["germany"], (4.3, 6.7)),
    ("Korea 1950-53: USA/Britain vs USSR/China", ["usa", "britain"], ["ussr", "china"], (5.7, 7.0)),
    ("Cold War 1960s: NATO vs USSR", NATO, ["ussr"], (7.7, 9.0)),
    ("Cold War 1980s: NATO vs USSR", NATO, ["ussr"], (9.7, 11.0)),
    ("Gulf War 1991: USA/Britain/France vs Iraq (Soviet tanks)", ["usa", "britain", "france"], ["ussr"], (10.0, 11.7)),
    ("Modern: NATO vs Russia/China", NATO, ["ussr", "china"], (11.3, 13.3)),
]
# AI skill. Tanks: the game's own unitSetProperties fields (its missions use accuracy 0.1-0.3 for cannon fodder,
# 0.9-1.0 for dangerous units; adaptiveAccuracyTime = seconds to settle on a target). Aircraft: air_battle's levels.
# accuracy isn't capped at 1 (the game's own tank tutorial uses 10 for a gunner that must hit); "pause" =
# DelayAfterShoot, seconds between the AI's shots on top of the reload (its missions use 0.2-3)
# "sight" = how far (m) an AI tank looks around before it stops whatever it's doing and fights;
# "roll" = share of its speed it keeps while shooting (0 = stops to aim: no gun wobble from driving);
# Ace was sight 1000 / roll 0: in the 12 Nov Greece log both teams stopped ~900 m apart for 15 min, aiming at
# each other through hills, 0 AI kills - so they now only stop to fight within 500 m and keep rolling slowly.
# "spread" = maxDeviationAngle, how far (deg) its aim may stray (the game's missions use 0-45, mostly 5)
SKILLS = [("Rookie", dict(crew=0.0, accuracy=0.2, rate=0.5, settle=15.0, retarget=8.0, pause=3.0, sight=400, roll=0.7, spread=8.0)),
          ("Normal", dict(crew=0.4, accuracy=0.6, rate=0.8, settle=8.0, retarget=5.0, pause=2.5, sight=600, roll=0.5, spread=4.0)),
          ("Veteran", dict(crew=0.7, accuracy=1.5, rate=1.0, settle=4.0, retarget=4.0, pause=1.5, sight=800, roll=0.25, spread=1.5)),
          ("Ace", dict(crew=1.0, accuracy=4.0, rate=1.0, settle=1.0, retarget=3.0, pause=0.5, sight=500, roll=0.3, spread=0.0))]
ACE = 3  # the AI always plays on Ace (tested: the lower levels were no challenge); the table stays for tuning
MODES = ["Team deathmatch", "Point capture"]
def cas_presets(v):
    """An aircraft's ground-attack loadouts the AI can use: bombs and rockets. Tested in game (CAS test match,
    6 min, 4 CAS with guided-only loadouts): no kills, only gun strafing - the AI can't use guided ones."""
    guided = v.get("cas_guided", [])
    return [p for p in v.get("cas", []) if p not in guided]
TANK_MAPS = ("Ground", "Ground (large)", "Mixed", "Ask3lad custom")
LETTERS = "ABCDE"


# ---------------------------------------------------------------- who drives / flies
def era_for(cfg, me, me_id=None):
    """(label, my nations, enemy nations, (lo, hi)[, year]) from the preset or my tank. With Historical matching
    the 5th item is your tank's service year: the teams are then picked by year (pick_hist), not by BR."""
    # 20 Dec (Dani): "Pick the BR myself" and "Use a preset" are two switches. A battle saved before that has
    # neither key: it used a preset, with a BR of its own when one was set.
    b = cfg.get("br") if cfg.get("use_br", cfg.get("br") is not None) else None
    if not cfg["auto"] and cfg.get("use_preset", True):
        label, mine, theirs, rng = PRESETS[cfg["preset"]]
        if b:  # like the game's +-1.0 (CAS / interceptors follow); the preset then only gives the nations
            return ("BR %.1f (%.1f-%.1f), nations of: %s" % (b, b - 1.0, b + 1.0, label.split(":")[0]), mine, theirs,
                    (round(b - 1.0, 1), round(b + 1.0, 1)))
        return label, mine, theirs, rng
    if not me:
        raise RuntimeError("Your tank isn't in battle.json - %s" % ("untick 'Match my tank' and use a preset" if cfg["auto"]
                           else "tick 'Use a preset' (its nations are needed)"))
    own = b if not cfg["auto"] else None  # a BR of my choosing, the nations still from my tank
    br = own or me["br"]
    year = YEARS.get(me_id) if cfg["auto"] and cfg.get("match") == 1 else None
    if year:
        sides = WW2_SIDES if year <= 1945 else POSTWAR_SIDES
        mine, theirs = sides.get(me["nation"], ([me["nation"]], None))
        # 16 Dec (Dani): a vehicle with no known service year is ranked by its equipment - and the label says so
        label = "Historical: %s (%d%s), %s vs %s" % (
            me["name"], year, ", based on its equipment" if me_id in YEAR_BY_EQUIPMENT else "",
            "/".join(NAME.get(n, n) for n in mine), "/".join(NAME.get(n, n) for n in theirs or ["anyone"]))
        return label, mine, theirs, (round(br - 1.0, 1), round(br + 1.0, 1)), year
    sides = WW2_SIDES if br < 7.0 else POSTWAR_SIDES
    mine, theirs = sides.get(me["nation"], ([me["nation"]], None))
    label = "%s, %s vs %s" % ("BR %.1f (%.1f-%.1f)" % (br, br - 1.0, br + 1.0) if own else "Auto: around BR %.1f" % br,
                              "/".join(NAME.get(n, n) for n in mine), "/".join(NAME.get(n, n) for n in theirs or ["anyone"]))
    return label, mine, theirs, (round(br - 1.0, 1), round(br + 1.0, 1))


def pick(table, roles, nations, lo, hi, count, rnd, widen_ok=True, extra=lambda v: True):
    """count random units of these roles and nations within the BR range (widened a little if there are none)."""
    if count <= 0:
        return []
    for widen in (0.0, 0.7, 1.5, 3.0) if widen_ok else (0.0,):
        cands = [k for k, v in table.items() if v["role"] in roles and lo - widen <= v["br"] <= hi + widen and extra(v)
                 and (nations is None or v["nation"] in nations) and not (v["foreign"] and nations is not None)]
        if cands:
            break
    rnd.shuffle(cands)
    return [cands[i % len(cands)] for i in range(count)] if cands else []


AXIS = ("germany", "japan", "italy")


def pick_hist(roles, nations, year, br, count, rnd, max_back=25):
    """Historical matching (27 Nov, Dani): only vehicles in service by your tank's year (+1). Older ones step by
    step - 5, 10, 15 years back; 25 only as the last resort (no T-34s around a Leopard 1 while there's anything
    newer). Among those, BR close to yours is preferred so the fight stays playable."""
    if count <= 0:
        return []
    cands = []
    for back, ahead in ((5, 1), (10, 1), (15, 1), (25, 1), (25, 5)):  # +5 only when nothing else exists (WW1)
        if back > max_back:
            break
        cands = [k for k, v in AI_TANKS.items() if v["role"] in roles and k in YEARS
                 and year - back <= YEARS[k] <= year + ahead and (nations is None or v["nation"] in nations)
                 and not (v["foreign"] and nations is not None)
                 and not (year > 1945 and v["nation"] in AXIS and YEARS[k] <= 1945)]  # the Wehrmacht, IJA... were gone
        if len(cands) >= min(count, 4):
            break
    if not cands:
        return []
    rnd.shuffle(cands)  # ties stay random
    cands.sort(key=lambda k: abs(AI_TANKS[k]["br"] - br) + 0.05 * abs(YEARS[k] - year))
    pool = cands[:max(2 * count, 6)]
    rnd.shuffle(pool)
    if max_back < 25:  # optional extras: no repeats (30 Nov: five Sholefs when it was the only tank destroyer)
        count = min(count, len(pool))
    return [pool[i % len(pool)] for i in range(count)]


def pick_team(nations, n, mix, era, rnd):
    """n tanks for one side: light/medium/heavy, plus tank destroyers / SPAA if ticked."""
    lo, hi = era[3]
    if len(era) > 4:  # Historical
        year, br = era[4], (lo + hi) / 2
        nt = round(n * rnd.choice((0.0, 0.1, 0.2, 0.3))) if mix["td"] and n >= 3 else 0
        ns = rnd.choice((0, 0, 1, 1, 2) if n >= 8 else (0, 0, 1)) if mix["spaa"] and n >= 3 else 0
        # 30 Nov: tank destroyers / SPAA are optional extras - only from the last 10 years, never by widening
        # to 25 (a 1990 battle pulled a 1970s tank destroyer); missing ones are filled with tanks
        extra = pick_hist(("td",), nations, year, br, nt, rnd, 10) + pick_hist(("spaa",), nations, year, br, ns, rnd, 10)
        team = pick_hist(("light", "medium", "heavy"), nations, year, br, n - len(extra), rnd) + extra
        if len(team) < n:
            raise RuntimeError("Not enough tanks for %s in service by %d - pick other nations or use By BR"
                               % ("/".join(NAME.get(x, x) for x in nations or ["any"]), year))
        return team
    # every match a bit different: 0-30 % tank destroyers, and SPAA only sometimes (0-2, more likely in big teams)
    nt = round(n * rnd.choice((0.0, 0.1, 0.2, 0.3))) if mix["td"] and n >= 3 else 0
    ns = rnd.choice((0, 0, 1, 1, 2) if n >= 8 else (0, 0, 1)) if mix["spaa"] and n >= 3 else 0
    # SPAA may come from a wider BR range: with the two-vehicle SAMs left out, some nations' top tiers have none
    extra = pick(AI_TANKS, ("td",), nations, lo, hi, nt, rnd, False) + pick(AI_TANKS, ("spaa",), nations, lo, hi, ns, rnd)
    team = pick(AI_TANKS, ("light", "medium", "heavy"), nations, lo, hi, n - len(extra), rnd) + extra
    if len(team) < n:
        raise RuntimeError("Not enough tanks for %s in this era - pick other nations or another preset"
                           % "/".join(NAME.get(x, x) for x in nations or ["any"]))
    return team


# Close air support the game's BR range can't find but history had (names as the game shows them). Korea:
# the Chinese / North Korean air forces flew Il-10 attack aircraft and Tu-2 bombers on ground attack, and used
# MiG-15s and Il-28s as interim ground-attack jets (globalsecurity.org, "PLAAF history - Korea - strength").
# The later attack conversions (Il-28Sh, MiG-15bis ISh) came after the war and stay out.
HISTORIC_CAS = {"Korea": (("ussr", "china"), ("IL-10", "Tu-2", "IL-28", "MiG-15bis"), ("IL-28Sh", "MiG-15bis ISh"))}


def air_range(era):
    """By BR: the aircraft BR range for this battle - the battle's own range, like the game (20 Dec, Dani: the
    table that turned tank BR into air BR put A-10s and Apaches over an 8.7 tank)."""
    return era[3]


def pick_hist_air(roles, nations, year, count, rnd, extra=lambda v: True):
    """Historical (30 Nov, Dani): aircraft in service by the battle's year (+1), same steps as the tanks - 5, 10,
    15 years back, 25 only as the last resort; no wartime German / Japanese / Italian aircraft after 1945. The ones
    closest to the year are preferred."""
    if count <= 0:
        return []
    cands, best = [], []
    for back in (5, 10, 15, 25):  # never ahead of the year: a 1938 battle had no Ki-45s yet
        cands = [k for k, v in PLANES.items() if v["role"] in roles and k in PLANE_YEARS and extra(v)
                 and year - back <= PLANE_YEARS[k] <= year + 1 and (nations is None or v["nation"] in nations)
                 and not (v.get("foreign") and nations is not None)
                 and not (year > 1945 and v["nation"] in AXIS and PLANE_YEARS[k] <= 1945)]
        best = best or cands
        if len(cands) >= min(count, 4):
            break
    cands = cands or best
    if not cands:
        return []
    rnd.shuffle(cands)
    cands.sort(key=lambda k: abs(PLANE_YEARS[k] - year))
    pool = cands[:max(2 * count, 8)]
    rnd.shuffle(pool)
    return [pool[i % len(pool)] for i in range(count)]


def pick_cas(nations, n, era, rnd):
    """n ground-attack aircraft with bombs / rockets: half attackers, the rest fighter-bombers and bombers (strategic
    ones too)."""
    if len(era) > 4:  # Historical: by the battle's year
        has = lambda v: bool(cas_presets(v))
        out = pick_hist_air(("strike",), nations, era[4], (n + 1) // 2, rnd, has)
        return out + pick_hist_air(("fighter", "jet", "bomber"), nations, era[4], n - len(out), rnd, has)
    lo, hi = air_range(era)
    ww2 = ww2_era(era)  # WW2 eras: only aircraft of the war (30 Nov: was only 'no post-war jets')
    has = lambda v: bool(cas_presets(v)) and not (ww2 and (v["year"] or 0) > 1945)
    for key, (sides, names, later) in HISTORIC_CAS.items():
        if era[0].startswith(key) and nations and set(nations) <= set(sides):
            hist = [k for k, v in PLANES.items() if v["nation"] in nations and v["name"].startswith(names) and has(v)
                    and v["name"] not in later]
            rnd.shuffle(hist)
            return [hist[i % len(hist)] for i in range(n)] if hist else []
    out = pick(PLANES, ("strike",), nations, lo, hi, (n + 1) // 2, rnd, False, has)
    # no helicopters: AI ones went down within ~30 s of every spawn, from either start height (2026-11-12 recording)
    out += pick(PLANES, ("fighter", "jet", "bomber"), nations, lo, hi, n - len(out), rnd, True, has)
    return out


def in_service(k, year, back=15):
    """Historical matching: in service by this year (+1), not older than 'back' years, no wartime Axis vehicle
    after the war. True for everything when year is None (By BR)."""
    if year is None:
        return True
    y = YEARS.get(k)
    return y is not None and year - back <= y <= year + 1 and \
        not (year > 1945 and TANKS[k]["nation"] in ("germany", "japan", "italy") and y <= 1945)


def counterpart(cls, nations, rnd, year=None):
    """Fair match: the vehicle of these nations closest to this one - same role, same kind of weapon (ATGM,
    SAM; for SPAA also radar or not), similar gun calibre, BR within 1.7 (closer is better). One of the best 3,
    so it isn't always the same. None if there's nothing of that role."""
    v = TANKS[cls]

    def cost(w):
        c = 3 * abs(w["br"] - v["br"]) + 5 * (w["atgm"] != v["atgm"]) + 5 * (w["sam"] != v["sam"])
        c += 3 * (w["radar"] != v["radar"]) if v["role"] == "spaa" else 0
        return c + 0.02 * abs((w["cal"] or 0) - (v["cal"] or 0))
    cands = [k for k, w in AI_TANKS.items() if w["role"] == v["role"] and abs(w["br"] - v["br"]) <= 1.7
             and (nations is None or w["nation"] in nations) and not (w["foreign"] and nations is not None)
             and in_service(k, year)]
    cands.sort(key=lambda k: cost(TANKS[k]))
    return rnd.choice(cands[:3]) if cands else None


def plane_counterpart(cls, nations, kind, rnd, year=None, table=None):
    """Fair match for aircraft: same role (attacker / bomber / fighter / helicopter), jet or not, BR within 1
    (30 Nov; 2 only if there's nothing closer). Historical: also in service then (15 years back at most).
    table: Air Battle's own aircraft (their air BR) - here they go by the ground-battle one."""
    P = PLANES if table is None else table
    v = P[cls]
    ok = (lambda w: bool(cas_presets(w))) if kind == "CAS" else (lambda w: True)

    def dated(k):
        y = PLANE_YEARS.get(k)
        return year is None or (y is not None and year - 15 <= y <= year + 1
                                and not (year > 1945 and P[k]["nation"] in AXIS and y <= 1945))
    for gap in (1.0, 2.0):
        cands = [k for k, w in P.items() if w["role"] == v["role"] and w["jet"] == v["jet"] and ok(w)
                 and abs(w["br"] - v["br"]) <= gap and (nations is None or w["nation"] in nations)
                 and not w.get("foreign") and dated(k)]
        if cands:
            break
    cands.sort(key=lambda k: abs(P[k]["br"] - v["br"]))
    return rnd.choice(cands[:3]) if cands else None


def pick_fighters(nations, n, era, rnd):
    """n fighters for air cover, era-matched like the close air support."""
    if len(era) > 4:  # Historical: by the battle's year
        return pick_hist_air(("fighter", "jet"), nations, era[4], n, rnd)
    lo, hi = air_range(era)
    ww2 = ww2_era(era)
    ok = lambda v: not v.get("foreign") and not (ww2 and (v["year"] or 0) > 1945)
    return pick(PLANES, ("fighter", "jet"), nations, lo, hi, n, rnd, True, ok)


AMBIENCE = [("Off", 0, 0), ("Light", 2, 2), ("Busy", 4, 4)]  # (label, low-pass planes, dogfighters) per side
# 19 Dec (Dani): one or two more of each (was 1 / 1 and 3 / 2); duels fought over the battle, each plane only at its
# partner; and helicopters that only patrol (HELIS a side, drawn per battle: 4-16 in all)
HELIS = (2, 8)
# 19 Dec, what five recordings and two test builds (20 helicopters in 5 groups each) settled:
# - a helicopter standing in the air when the mission begins may fall (by type) -> they come in by a respawn;
# - a unit's speed is in m/s, and WITHOUT a speed order a helicopter does 85-150 m/s and can't take its corners ->
#   its speed goes with every order;
# - dummy units as corners (the War Thunder Wiki's CDK guide) show as markers, and hidden ones (neutral + never noticed + never
#   a target together) break the steering -> the corners are plain AREAS: they steer just as well and can't be seen.
# m: the AI notices a patrol helicopter only this close. 19 Dec 03:12 recording (Alaska Town): at 2500 with rounds of
# up to 2.2 km the helicopters flew over the enemy's base and SAM site (5 shot down 80 m - 1.8 km from it) - now 1000,
# and the rounds stay on their own half (heli_loop), 1 km or more from where the enemy's SAM site can stand
HELI_SEEN = 1000
# 19 Dec (Dani: "SAMs need to be nerfed"): the same for the dogfighters, wider so duel partners still find each other.
# Why now: with unseen() the SAM sites took 1 of 58 helicopters and no low pass in four battles, while the dogfighters
# without it lost 25 of 31 to them in the same battle.
DUEL_SEEN = 1500
# 30 Nov (Dani): low passes faster and lower - asked speed over what the AI normally flies (its flight model still
# caps it), 40-120 m over the battle area's highest ground
PASS_KMH, PASS_PROP_KMH, PASS_ALT = 1300, 750, (40, 120)
# 30 Nov: the game's own "drop flares all the time" (its PvE bomber presets)
FLARES = ('        weaponTriggers{\n          trigger:t="countermeasures"\n          set:b=yes\n          releaseAfter:r=0.3\n'
          '          releaseSeriesNum:i=-1\n          releaseSeriesInterval:r=3\n        }\n')


def fly_to(obj, target, follow, alt, kmh):
    """Order: fly to a unit (follow it) or an area, within a height band - the game's missions send planes at
    the "player" this way."""
    return f'''      unitMoveTo{{
        object_marking:i=0
        object_var_name:t=""
        object_var_comp_op:t="equal"
        object_var_value:i=0
        target:t="{target}"
        target_var_name:t=""
        target_var_comp_op:t="equal"
        target_var_value:i=0
        target_marking:i=0
        waypointReachedDist:r=200
        recalculatePathDist:r=-1
        follow_target:b={"yes" if follow else "no"}
        fastClimb:b=no
        destTimeMode:b=no
        teleportHeightType:t="absolute"
        useUnitHeightForTele:b=yes
        shouldKeepFormation:b=no
        teleportHeightValue:r=1000
        horizontalDirectionForTeleport:b=yes
        object:t="{obj}"
        move_type:t="move"
        speed:r={kmh}
        altRange:p2={alt[0]:.0f}, {alt[1]:.0f}
      }}
'''


def pick_helis(nations, n, era, rnd):
    """n helicopters of these nations for the patrols. None in a WW2 battle or before the 1960s; by BR otherwise
    (most helicopters have no service year in our data)."""
    if n <= 0 or (len(era) > 4 and era[4] < 1962) or (len(era) <= 4 and ww2_era(era)):
        return []
    lo, hi = air_range(era)
    return pick(PLANES, ("heli",), nations, lo, hi, n, rnd, True, lambda v: not v.get("foreign"))


def unseen(obj):
    """Action: the AI notices this unit only within HELI_SEEN metres (set again with every order: a respawn resets
    a unit's settings). Patrol helicopters, and since 19 Dec the low passes (5 of 6 lost to SAMs in the 03:12 recording)."""
    return f'      unitSetProperties{{\n        object:t="{obj}"\n        stealthRadius:r={HELI_SEEN}\n      }}\n'


def heli_loop(lay, mid, own, rnd, pts=(), j=0, avoid=()):
    """Four corners of one helicopter's round, each (x, ground, z); turned and flown either way at random.
    Deathmatch (no pts): a circle of 500-900 m whose middle lies 30-90 % of the way from the battle's middle to the
    helicopter's own base and up to 700 m to either side - overwatch from its own half.
    Point capture (19 Dec, Dani): around the ground between two neighbouring capture points - helicopter j takes
    pair j of A-B, B-C, ... in turn (one point only: that point and the battle's middle); the round's middle is
    the pair's middle moved up to a quarter of the way towards either point and up to 300 m sideways, its radius
    0.35-0.6 of the points' distance (500-900 m). So both sides' helicopters share those places.
    avoid: [(x, z)] of the enemy's SAM sites - no corner within HELI_SEEN + 300 m of one (they don't notice a
    helicopter further away): up to 20 draws, then the deathmatch round, which keeps to its own half."""
    t = lay.t

    def own_half():
        d = math.hypot(own[0] - mid[0], own[1] - mid[1]) or 1.0
        back, side = d * rnd.uniform(0.3, 0.9), rnd.uniform(-700, 700)
        return (mid[0] + (own[0] - mid[0]) / d * back - (own[1] - mid[1]) / d * side,
                mid[1] + (own[1] - mid[1]) / d * back + (own[0] - mid[0]) / d * side,
                max(500, min(rnd.uniform(500, 900), back)))

    def between():
        pairs = list(zip(pts, pts[1:])) or [(pts[0], mid)]
        (ax, az), (bx, bz) = pairs[j % len(pairs)]
        d = math.hypot(bx - ax, bz - az) or 1.0
        along, side = rnd.uniform(-0.25, 0.25), rnd.uniform(-300, 300)
        return ((ax + bx) / 2 + (bx - ax) * along - (bz - az) / d * side,
                (az + bz) / 2 + (bz - az) * along + (bx - ax) / d * side,
                max(500, min(900, d * rnd.uniform(0.35, 0.6))))

    for attempt in range(21):
        cx, cz, r = between() if pts and attempt < 20 else own_half()
        a0, turn = rnd.uniform(0, 2 * math.pi), rnd.choice((1, -1))
        out = []
        for k in range(4):
            x, z = cx + r * math.cos(a0 + turn * k * math.pi / 2), cz + r * math.sin(a0 + turn * k * math.pi / 2)
            x, z = min(max(x, t.box[0] + 300), t.box[2] - 300), min(max(z, t.box[1] + 300), t.box[3] - 300)
            out.append((x, t.surface(x, z) or t.height(x, z) or 0.0, z))
        if not pts or all(math.hypot(c[0] - sx, c[2] - sz) >= HELI_SEEN + 300 for c in out for sx, sz in avoid):
            break
    return out


def heli_triggers(loops, kmh):
    """(triggers, {helicopter: actions that send it off}). A patrol helicopter flies its round corner to corner the
    way the War Thunder Wiki's CDK guide "How to make AI helicopters move in user missions" says: behaviour
    "missionHitThePoint" + unitMoveTo, here with its speed and unseen() (a respawn resets a unit's settings). That
    behaviour is one step, "fly at the point": nothing in it turns away from the ground or back to the battlefield,
    so a helicopter that misses an order flies on straight - an odd one leaving the map is to be expected.
    19 Dec 11:24 recording: the order came every second for as long as it was inside a corner's circle - and every
    type but the Mi-28NM hung there sinking, 30 crashes 29-63 s after coming in, all at their first corner (Dani:
    "fly very unnaturally", "fall out of the sky when they spawn again"). Now ONE order per corner: leg k is on only
    while the helicopter is on its way to corner k; entering that corner's circle (250 m) it gets corner k+1, leg k
    goes off and leg k+1 on. It comes in over its own base (MW_Spawn_) and is sent to corner 1 from there, at the
    start (MW_Heli_Start, 2 s after the respawn that brings these "delayed" units in) and after every respawn."""
    out, start, go_first = [], wait(1), {}
    for n, pts in loops.items():
        start += (f'      unitRespawn{{\n        delay:r=1\n        offset:p3=0, 0, 0\n        object:t="{n}"\n'
                  f'        target:t="MW_Spawn_{n}"\n      }}\n' + set_speed([n], kmh[n]))
        legs = ["MW_HeliLeg_%s_%d" % (n, k + 1) for k in range(len(pts))]

        def go(k):
            return (unseen(n) + set_speed([n], kmh[n]) + f'      unitLoadBehTree{{\n        name:t="missionHitThePoint"\n'
                    f'        objects:t="{n}"\n        loadType:t="tree"\n      }}\n'
                    f'      unitMoveTo{{\n        object_marking:i=0\n        object_var_name:t=""\n'
                    f'        object_var_comp_op:t="equal"\n        object_var_value:i=0\n'
                    f'        target:t="MW_Heli_{n}_{k + 1}"\n'
                    f'        target_var_name:t=""\n        target_var_comp_op:t="equal"\n        target_var_value:i=0\n'
                    f'        target_marking:i=0\n        waypointReachedDist:r=10\n        recalculatePathDist:r=-1\n'
                    f'        follow_target:b=no\n        fastClimb:b=no\n        destTimeMode:b=no\n'
                    f'        teleportHeightType:t="absolute"\n        useUnitHeightForTele:b=yes\n'
                    f'        shouldKeepFormation:b=no\n        teleportHeightValue:r=1000\n'
                    f'        horizontalDirectionForTeleport:b=yes\n        shouldKeepAirFormation:b=yes\n'
                    f'        object:t="{n}"\n        move_type:t="move"\n        altRange:p2=-100000, 100000\n      }}\n')
        for k in range(len(pts)):
            nk = (k + 1) % len(pts)
            out.append(trigger(legs[k], every(1), in_area(n, "MW_Heli_%s_%d" % (n, k + 1)),
                               go(nk) + switch(False, [legs[k]]) + switch(True, [legs[nk]]), repeat=True, enabled=False))
        go_first[n] = switch(False, legs[1:]) + switch(True, legs[:1]) + go(0)
    if loops:
        # The send-off is given ONCE. 12:10 recording: one helicopter of six flew straight off the map on 4 of its 5
        # lives, as if the order had not reached it. Saying it twice, 5 s apart (12:45 recording) did not stop that
        # (3 fly-offs) and brought the sinking back: 12 low crashes 16-28 s after coming in, against 2 - every order
        # reloads the helicopter's behaviour. Left as it is: an odd one leaves; the others fly.
        out.append(trigger("MW_Heli_Start", INIT, "", start + wait(2) + "".join(go_first.values()) +
                           wait(1) + switch(True, ["MW_Respawn_" + n for n in loops])))  # (not while they wait off the field)
    return out, go_first


def duel(plane, partner, area_):
    """19 Dec (Dani): an ambience fighter attacks only its partner (attack_target: nothing else, not your support
    aircraft), and the fight stays over the battle (the game's own fightInArea, as in its single missions)."""
    return (f'      unitSetProperties{{\n        object:t="{plane}"\n        enemyFireEvasion:t="always"\n'
            f'        stealthRadius:r={DUEL_SEEN}\n      }}\n'
            f'      unitAttackTarget{{\n        playerAttracted:b=no\n        object:t="{plane}"\n'
            f'        attack_type:t="attack_target"\n        target:t="{partner}"\n        fireRandom:b=yes\n'
            f'        fightInArea:t="{area_}"\n        fightAreaRadius:r=2500.0\n        fightAreaOuterRadius:r=4500.0\n      }}\n')


def ambience_triggers(flybys, dogfight, top, period, kmh):
    """30 Nov (Dani: "an F-16 and a MiG-29 did a flyby - more frequent of these and we are golden"): low passes
    over YOU wherever you are - in at PASS_ALT over the battle's highest ground, out to MW_Exit_ once within 700 m,
    back in every 'period' s, the planes staggered; dogfighters ordered in pairs, each only at its partner, every
    15 s (19 Dec; was the two groups at each other every 30 s)."""
    out, names = [], [n for a in (1, 2) for n in flybys[a]]
    for k, n in enumerate(sorted(names, key=lambda n_: n_.split("_")[-1] + n_)):  # alternate the sides
        near = (f'      unitDistanceBetween{{\n        value:r=700\n        math:t="2D"\n        object_type:t="any"\n'
                f'        object_marking:i=0\n        object_var_name:t=""\n        object_var_comp_op:t="equal"\n'
                f'        target_type:t="any"\n        target_marking:i=0\n        check_objects:t="any"\n'
                f'        check_targets:t="any"\n        object:t="{n}"\n        target:t="You"\n      }}\n')
        out.append(trigger("MW_In_" + n, every(period), "", unseen(n) + fly_to(n, "You", True, (top + PASS_ALT[0], top + PASS_ALT[1]), kmh[n]) +
                           f'      triggerEnable{{\n        target:t="MW_Out_{n}"\n      }}\n', enabled=False, repeat=True))
        out.append(trigger("MW_Out_" + n, every(1), near, fly_to(n, "MW_Exit_" + n, False, (top + 300, top + 900), kmh[n]) +
                           f'      triggerDisable{{\n        target:t="MW_Out_{n}"\n      }}\n', enabled=False, repeat=True))
        out.append(trigger("MW_Go_" + n, INIT, "", wait(5 + k * period / max(1, len(names))) +
                           f'      triggerEnable{{\n        target:t="MW_In_{n}"\n      }}\n'))
    if dogfight[1] and dogfight[2]:
        pairs = [(a, dogfight[2][i % len(dogfight[2])]) for i, a in enumerate(dogfight[1])] + \
                [(b, dogfight[1][i % len(dogfight[1])]) for i, b in enumerate(dogfight[2])]
        out.append(trigger("MW_Dogfight", every(15), "", "".join(duel(a, b, "MW_Dogfight_Area") for a, b in pairs),
                           repeat=True))
    return out


def missiles_up(objects):
    """Condition: any of these has a missile it fired still in the air (the game's own check, from its missions)."""
    obj = "".join(f'        object:t="{o}"\n' for o in objects)
    return f'      unitWhenStatus{{\n        object_type:t="hasMissilesInWorld"\n        check_objects:t="any"\n' \
        f'        object_marking:i=0\n        object_var_name:t=""\n        object_var_comp_op:t="equal"\n' \
        f'        object_var_value:i=0\n        target_type:t="isAlive"\n        check_period:r=1.0\n{obj}      }}\n'


def restore_ammo(objects):
    """Rearm aircraft in the air, so close air support keeps making runs."""
    return "".join(f'      unitRestore{{\n        target_marking:i=0\n        ressurectIfDead:b=no\n        fullRestore:b=no\n'
                   f'        target:t="{o}"\n        ammoRestore:b=yes\n      }}\n' for o in objects)


# ---------------------------------------------------------------- mission text
def anti_air(cls):
    """SPAA or a vehicle with SAMs: the only ones that shoot at aircraft (8 Dec, Dani: IFVs kept aiming at planes;
    the game's own tank missions switch targetAir off per unit the same way)."""
    v = TANKS.get(cls, {})
    return v.get("role") == "spaa" or bool(v.get("sam"))


def tank(name, cls, army, x, y, z, heading, skill, delayed=False):
    v = TANKS[cls]
    return f'''  tankModels{{
    name:t="{name}"
    tm:m={tm(x, y, z, heading)}
    unit_class:t="{cls}"
    objLayer:i=1
    closed_waypoints:b=no
    isShipSpline:b=no
    shipTurnRadius:r=100
    weapons:t="{v["preset"]}"
    bullets0:t="{v.get("shell", "")}"
    bullets1:t=""
    bullets2:t=""
    bullets3:t=""
    bulletsCount0:i=200
    bulletsCount1:i=0
    bulletsCount2:i=0
    bulletsCount3:i=0
    crewSkillK:r={skill["crew"]}
    applyAllMods:b=yes

    props{{
      army:i={army}
      count:i=1
      formation_type:t="rows"
      formation_div:i=3
      formation_step:p2=2.5, 2
      formation_noise:p2=0.1, 0.1
      attack_type:t="fire_at_will"
      targetAir:b={"yes" if anti_air(cls) else "no"}
      use_search_radar:b=yes
      isDelayed:b={"yes" if delayed else "no"}
    }}

    way{{}}
  }}

'''


def lineup(first, n, rnd, year=None):
    """Like a player's lineup: the first tank plus n-1 others of its nation, up to 1.0 BR below it (SPAA stay SPAA).
    Historical: only vehicles in service by that year (in_service)."""
    v = TANKS[first]
    roles = ("spaa",) if v["role"] == "spaa" else ("light", "medium", "heavy", "td")
    cands = [k for k, w in AI_TANKS.items() if w["nation"] == v["nation"] and w["role"] in roles and not w["foreign"]
             and v["br"] - 1.0 <= w["br"] <= v["br"] and k != first and in_service(k, year)]
    rnd.shuffle(cands)
    rest = cands[:n - 1]
    return [first] + [rest[i % len(rest)] if rest else first for i in range(n - 1)]


def area_tm(x, y, z, heading, r=5.0, h=None):
    c, s = math.cos(heading) * r, math.sin(heading) * r
    return "[[%.5g, 0, %.5g] [0, %.5g, 0] [%.5g, 0, %.5g] [%.2f, %.2f, %.2f]]" % (c, s, h or r, -s, c, x, y, z)


def area(name, x, y, z, heading, kind="Sphere", r=5.0, h=None):
    return f'''  {name}{{
    type:t="{kind}"
    tm:m={area_tm(x, y, z, heading, r, h)}
    objLayer:i=0

    props{{}}
  }}

'''


# 9 Dec, the flight recorder: breadcrumbs in key triggers (air_battle.crumbs - the families and the key file there)
UNIT_RX = r"((?:Blue|Red)_\d+_\d+)"
LOG_FAMILIES = (
    ("Leg", r"MW_Road(\w*?)_%s_(\d+)" % UNIT_RX, "reached a waypoint (detail: route*10 + waypoint)", "start", "leg"),
    ("Clock", r"MW_KickIn(\w*?)_%s_(\d+)" % UNIT_RX, "leg clock ran out (detail: route*10 + leg)", "after_wait", "leg"),
    ("Nudge", r"MW_Nudge(\w*?)_%s_(\d+)" % UNIT_RX, "stuck: backed up and retried", "start", "leg"),
    ("Swing", r"MW_Swing(\w*?)_%s_(\d+)" % UNIT_RX, "stuck: swung round the side spot", "start", "leg"),
    ("Kick", r"MW_Kick(\w*?)_%s_(\d+)" % UNIT_RX, "stuck: teleported onto the waypoint", "start", "leg"),
    ("Dodge", r"MW_Dodge(\w*?)_%s_(\d+)" % UNIT_RX, "hit by unseen: took cover", "start", "leg"),
    ("Fall", r"MW_Fall(\w*?)_%s_(\d+)" % UNIT_RX, "hit by unseen: fell back", "start", "leg"),
    ("Seen", r"MW_Judge_%s" % UNIT_RX, "hit with the shooter in sight: fought back", "start", "unit"),
    ("Lost", r"MW_Lost_%s" % UNIT_RX, "destroyed", "start", "unit"),
    ("Pull", r"MW_Unstick2_%s" % UNIT_RX, "stuck (useless): put back at its spawn", "start", "unit"),
    ("Rescue", r"MW_Rescue_%s" % UNIT_RX, "rescue: put back at its spawn", "start", "unit"),
    ("Evade", r"MW_Evade_((?:Blue|Red)_Flyby_\d+)", "flyby: missile in the air, breaking", "start", "unit"),
    ("Hop", r"MW_Hop_%s_\d{1,2}" % UNIT_RX, "replacement / rescued / unstuck tank: reached a waypoint of its drive in", "start", "unit"),
    ("HopGo", r"MW_Hop_%s_1\d\d" % UNIT_RX, "capture: reached a waypoint on the way to the next point", "start", "unit"),
    ("HopBack", r"MW_Hop_%s_2\d\d" % UNIT_RX, "capture: reached a waypoint on the way back to its own point", "start", "unit"),
    ("TakeGo", r"MW_Take_Go_%s" % UNIT_RX, "capture: its point is held - set off for the next one", "start", "unit"),
    ("TakeBack", r"MW_Take_Back_%s" % UNIT_RX, "capture: its point is lost - set off back to it", "start", "unit"),
    ("Hunt", r"MW_Hunt_%s_\d" % UNIT_RX, "deathmatch: hunt order (an enemy position)", "start", "unit"),
    ("Sweep", r"MW_Sweep_(\d)_(\d)(?:_\w+)?", "all points held: goers sweep out (detail: army*10 + clock)", "start", "code"),
    ("SweepEnd", r"MW_SweepEnd_(\d)_(\w)", "enemy took a point: sweep over (detail: army*10 + point)", "start", "code"),
    ("Point", r"MW_PtHeld_(\d)_(\w)", "point taken (detail: army*10 + point A=0)", "start", "code"),
    ("SamLost", r"(MW_SAM_\w+)_Lost", "SAM site unit destroyed", "start", "unit"),
    ("PtDodge", r"MW_PtDodge_%s_\w" % UNIT_RX, "point phase, hit by unseen: took cover", "start", "unit"),
    ("PtFall", r"MW_PtFall_%s_\w" % UNIT_RX, "point phase, hit by unseen: fell back", "start", "unit"),
    ("PtPush", r"MW_PtPush_%s_\w" % UNIT_RX, "point phase, hit by unseen: pushed into the point", "start", "unit"),
    ("PtMiss", r"MW_Pt(?:Dodge|Fall|Push)_%s_(\w)" % UNIT_RX, "point reaction not used: too far from that point "
     "(detail: 1-5 = point A-E)", "else", "unit"),
    ("AnyFall", r"MW_AnyFall_%s" % UNIT_RX, "hit off its route: fell back (capture: rally spot, far from every point; deathmatch: own push spot)", "else", "unit"),
    ("AnyPush", r"MW_AnyPush_%s" % UNIT_RX, "hit off its route: pushed on (capture: to its point; deathmatch: at an enemy position)", "else", "unit"),
    ("Down", r"MW_Down_%s_(?:Blue|Red)_\d+_\d+" % UNIT_RX, "fireteam mate killed within 250 m: picked a move", "start", "unit"),
    ("Alone", r"MW_Alone2_%s" % UNIT_RX, "enemy in sight, no teammate within 250 m: fell back", "else", "unit"),
    ("Smoke", r"MW_Smoke_%s" % UNIT_RX, "hit by unseen, cover / fall back: popped smoke", "start", "unit"))
crumbs = air_battle.crumbs


def trigger(name, events, conditions, actions, else_actions="", enabled=True, repeat=False):
    """air_battle's trigger, plus else-actions (done when the conditions are false)."""
    t = air_battle.trigger(name, events, conditions, actions, enabled, repeat)
    return t.replace("    else_actions{}\n", "    else_actions{\n%s    }\n" % else_actions) if else_actions else t


slow_motion = air_battle.slow_motion  # 26 Nov: moved there, Air Battle uses it too


def move(objects, target, arrive=30, how="navmesh"):
    """Order: drive to this area along the map's navigation mesh (its roads and passable ground) until within
    'arrive' metres. "move" drove straight at it: tanks got stuck on buildings 100-300 m short and crossed lakes."""
    if not objects:
        return ""
    if len(objects) > 1:  # one order per tank: a shared order made them a group that waited for its members -
        # with lineups most members are still waiting to spawn, so the group stalled short of the point
        return "".join(move([o], target, arrive, how) for o in objects)
    obj = "".join(f'        object:t="{o}"\n' for o in objects)
    return f'''      unitMoveTo{{
        object_marking:i=0
        object_var_name:t=""
        object_var_comp_op:t="equal"
        object_var_value:i=0
        target:t="{target}"
        target_var_name:t=""
        target_var_comp_op:t="equal"
        target_var_value:i=0
        target_marking:i=0
        waypointReachedDist:r={arrive}
        recalculatePathDist:r=-1
        follow_target:b=no
        fastClimb:b=no
        destTimeMode:b=no
        teleportHeightType:t="absolute"
        useUnitHeightForTele:b=yes
        shouldKeepFormation:b=no
        teleportHeightValue:r=1000
        horizontalDirectionForTeleport:b=yes
{obj}        move_type:t="{how}"
      }}
'''


def tank_ai(objects, skill, spaa=()):
    """How well the AI tanks fight (sent at the start and after every respawn)."""
    if not objects:
        return ""
    obj = "".join(f'        object:t="{o}"\n' for o in objects)
    air = "".join(f'      unitSetProperties{{\n        object:t="{o}"\n        targetAir:b=yes\n'
                  f'        airAccuracy:r={min(1.0, skill["accuracy"])}\n        airEffShootingRate:r=1\n      }}\n'
                  for o in objects if o in spaa) + \
        "".join(f'      unitSetProperties{{\n        object:t="{o}"\n        targetAir:b=no\n      }}\n'
                for o in objects if o not in spaa)  # 8 Dec: the rest leave planes alone
    return f'''      unitSetProperties{{
{obj}        attack_type:t="fire_at_will"
        accuracy:r={skill["accuracy"]}
        effShootingRate:r={skill["rate"]}
        adaptiveAccuracyTime:r={skill["settle"]}
        targetChangeInterval:r={skill["retarget"]}
        targetChangeProb:r=0.5
        DelayAfterShoot:r={skill["pause"]}
        moveSpeedKAtShooting:r={skill["roll"]}
        maxDeviationAngle:r={skill["spread"]}
        checkVisibilityTarget:b=yes
        useAuxWeapon:b=yes
        avoidFriendlyFire:b=yes
        ignoreCollisions:b=no
        ignoresObstaclesAfterTime:b=yes
      }}
''' + air


def enemy_within(obj, targets, dist):
    """Condition: any of these (units or squads) alive within dist metres of obj."""
    tgt = "".join(f'        target:t="{t}"\n' for t in targets)
    return f'''      unitDistanceBetween{{
        value:r={dist}
        math:t="2D"
        object_type:t="isAlive"
        target_type:t="isAlive"
        check_objects:t="any"
        check_targets:t="any"
        object_marking:i=0
        target_marking:i=0
        object_var_name:t=""
        object_var_comp_op:t="equal"
        object:t="{obj}"
{tgt}      }}
'''


def engage(obj, targets, player):
    """Order: fight - targets listed most dangerous first (fireRandom off: the game takes them in order)."""
    tgt = "".join(f'        target:t="{t}"\n' for t in targets)
    pa = "        playerAttracted:b=yes\n        playerAttractedCount:i=4\n" if player else "        playerAttracted:b=no\n"
    return f"      unitAttackTarget{{\n{pa}        object:t=\"{obj}\"\n{tgt}        attack_type:t=\"attack_target\"\n" \
        "        fireRandom:b=no\n      }\n"


def sleep(obj):
    """Order: take this (dead) unit off the map - no wreck left for the others to get stuck on."""
    return f'      unitPutToSleep{{\n        target:t="{obj}"\n      }}\n'


def was_hit(obj):
    """Condition: this unit was hit (the game doesn't say by whom)."""
    return f'      unitWhenHit{{\n        target:t="{obj}"\n      }}\n'


def collide(objects, ignore):
    """Order: the AI's caution near other units off (ignore) / on. Near a teammate it drives at half speed."""
    yn = "yes" if ignore else "no"
    return "".join(f'      unitSetProperties{{\n        object:t="{o}"\n        ignoreCollisions:b={yn}\n      }}\n' for o in objects)


def set_speed(objects, kmh):
    return "".join(f'      unitSetProperties{{\n        object:t="{o}"\n        speed:r={kmh}\n      }}\n' for o in objects)


def useless(obj):
    """Condition: the game counts this unit as useless (can't do anything - stuck). Its tank tutorials use it."""
    return f'''      unitWhenStatus{{
        object_type:t="isUseless"
        check_objects:t="any"
        object_marking:i=0
        object_var_name:t=""
        object_var_comp_op:t="equal"
        object_var_value:i=0
        target_type:t="isAlive"
        check_period:r=1.0
        object:t="{obj}"
      }}
'''


def near_wreck(obj, target, dist):
    """Condition: any live unit of obj within dist metres of target, dead or alive (target_type "any", as in the
    game's missions). 9 Dec, adaptive AI stage 2: a teammate killed near."""
    return enemy_within(obj, [target], dist).replace('target_type:t="isAlive"', 'target_type:t="any"', 1)


def smoke(obj):
    """Action: a smoke cloud at this unit (the tank smoke-shell effect; unitPlayEffect targets units in the game's
    missions). 9 Dec, adaptive AI stage 3 - whether it blocks the AI's sight is NOT known (in-game test)."""
    return f'''      unitPlayEffect{{
        effect_type:t="specify"
        effect:t="smoke_shell_explosion"
        offset:p3=0.0, 0.0, 0.0
        show:b=yes
        loop:b=no
        scale:r=1.0
        radiusOffset:p2=0.0, 0.0
        attach:b=no
        loopSpawn:b=no
        delay:p2=1.0, 1.0
        target:t="{obj}"
      }}
'''


def in_sight(obj, targets):
    """Condition: obj has any of these in its line of sight (the game's own check, from its tank missions)."""
    tgt = "".join(f'        target:t="{t}"\n' for t in targets)
    return f'      unitsInLineOfSight{{\n        check_objects:t="any"\n        check_targets:t="any"\n' \
        f'        distance:r=0.0\n        object:t="{obj}"\n{tgt}      }}\n'


def roll(var, lo, hi):
    """Action: var = a random whole number lo..hi, drawn live in the mission (9 Dec: adaptive AI)."""
    return f'      varSetRandomInt{{\n        var:t="{var}"\n        from:i={lo}\n        to_not_including:i={hi + 1}\n      }}\n'


def var_set(var, n):
    return f'      varSetInt{{\n        value:i={n}\n        var:t="{var}"\n      }}\n'


def switch(on, names):
    """Action: switch these triggers on / off - one block, several targets (the game's missions do the same)."""
    names = list(dict.fromkeys(names))
    if not names:
        return ""
    tgt = "".join(f'        target:t="{t}"\n' for t in names)
    return f'      trigger{"Enable" if on else "Disable"}{{\n{tgt}      }}\n'


def tickets(var, n):
    """Take n tickets from a side."""
    return f'      varModify{{\n        operator:t="add"\n        value:r={-n}\n        var:t="{var}"\n      }}\n'


def var_add(var, n):
    return f'      varModify{{\n        operator:t="add"\n        value:r={n}\n        var:t="{var}"\n      }}\n'


def count_down(var):
    return f'      varModify{{\n        operator:t="add"\n        value:r=-1\n        var:t="{var}"\n      }}\n'


def tickets_at(var, func, n):
    return f'''      varCompareInt{{
        var_value:t="{var}"
        value:i={n}
        comparasion_func:t="{func}"
      }}
'''


def in_area(obj, zone):
    return f'''      unitWhenInArea{{
        math:t="2D"
        object_type:t="isAlive"
        object_marking:i=0
        check_objects:t="any"
        object_var_name:t=""
        object_var_comp_op:t="equal"
        object:t="{obj}"
        target:t="{zone}"
      }}
'''


def zone_held(zone, army):
    return f'      missionIsZoneCaptured{{\n        target:t="{zone}"\n        army:i={army}\n      }}\n'


def capture_zone(zone, index):
    # no capture_tags: Ask3lad's player tank is his own unit class without the game's "tank" tag, so a tag
    # filter would shut you out (the AI could capture, you couldn't)
    return f'''      missionMarkAsCaptureZone{{
        army:i=0
        timeMultiplier:r=0.5
        onlyPlayersCanCapture:b=no
        disableZone:b=no
        name_for_respawn_base:t=""
        target:t="{zone}"
        iconIndex:i={index}
        canCaptureOnGround:b=yes
        canCaptureByGM:b=yes
        zoneType:t="capture"
        useHUDMarkers:b=yes
        captureNoPenalty:b=yes
        showBorderOnMap:b=yes
        borderWidthCoef:r=1
        borderTransparencyCoef:r=1
        canCaptureInAir:b=no
        zoneDefenders{{}}
      }}
'''


def drop_unused(text, keep_units, keep_areas):
    """Ask3lad's targets, props and paths go; so does every trigger that refers to them (or to a dropped trigger)."""
    s, e = top_block(text, "units")
    units = [(re.search(r'name:t="([^"]*)"', b).group(1), b) for _, b in children(text[s:e])]  # by unit name
    gone = {n for n, _ in units if n not in keep_units}
    kept_units = "".join(b + "\n" for n, b in units if n in keep_units)
    s, e = top_block(text, "areas")
    areas = children(text[s:e])
    gone |= {n for n, _ in areas if n not in keep_areas}
    kept_areas = "".join(b + "\n" for n, b in areas if n in keep_areas)
    s, e = top_block(text, "wayPoints")
    gone |= {n for n, _ in children(text[s:e])}
    s, e = top_block(text, "triggers")
    keep = dict(children(text[s:e]))
    while True:  # a trigger that names anything gone goes too (and then so do triggers naming it)
        drop = [n for n, b in keep.items() if any('"%s"' % g in b for g in gone)]
        if not drop:
            break
        for n in drop:
            del keep[n]
        gone |= set(drop)
    return kept_units, kept_areas, keep


# ---------------------------------------------------------------- where things go
_water = {}


DARK_WATER = {"avg_american_valley"}  # maps whose lakes are drawn dark grey, not blue (checked by eye, 30 Nov).
# A general "wide dark grey = water" rule floods asphalt / shade on other maps (football field 62%, Sweden 42%).
DARK_ROOFS = {"avg_abandoned_town", "avg_abandoned_factory", "avg_soviet_suburban", "avg_port_novorossiysk",
              "avg_berlin"}  # maps whose picture draws buildings dark grey (checked 27 Nov, scratchpad roofsheet2.png)


WATER_PRICE = 100000  # a route's price for one step through water (road 1, open ground 8, wear up to 200): more
#                       than any way round, worn or not - a route wades only where there is no other way at all
WADE = 1.2  # metres: ground this far below the map's water level is water no tank drives through


def deep_water(dst, mw, box, size):
    """16 Dec (Dani's Poland test: a red tank under water in the lake's west bay): the picture's colour rule misses
    water that isn't dark or blue enough - that bay, Kursk's river, Ireland's lake, Container Port's harbour (15 of
    the 60 maps had some). The height data knows better: a map has ONE water level, and ground more than WADE
    below it is under water. Returns that as a mask image (the picture's size), or None without height data."""
    try:
        from PIL import Image
        g, level = mw.terrain(dst).fine, mw.terrain(dst).water
        S = 512
        out = bytearray(S * S)
        for j in range(S):
            r = int((box[3] - (j + 0.5) / S * (box[3] - box[1]) - g.oz) / g.cell)
            if 0 <= r < g.n:
                for i in range(S):
                    c = int((box[0] + (i + 0.5) / S * (box[2] - box[0]) - g.ox) / g.cell)
                    if 0 <= c < g.n and mw.NODATA != g.h[r * g.n + c] < (level - WADE) * 4:  # heights are in 0.25 m
                        out[j * S + i] = 255
        return Image.frombytes("L", (S, S), bytes(out)).resize(size, Image.NEAREST) if any(out) else None
    except Exception:
        return None


def water_mask(dst, mw):
    """(water, buildings, box) masks from the map's sharpest picture. Water = dark bluish pixels, or wide areas of
    blue-green-grey (AI tanks drive straight across lakes); buildings = light grey pixels (a point inside a town
    block can't be reached)."""
    if dst not in _water:
        _water[dst] = None
        try:
            from PIL import Image
            views = sorted(mw.MAPS[dst].get("views", []), key=lambda v_: v_["box"][2] - v_["box"][0])
            if views:
                from PIL import ImageChops, ImageFilter
                img = Image.open(io.BytesIO(mw.read_pack(views[0]["img"]))).convert("RGB")
                r, _, b = img.split()  # _ = green
                dark = img.convert("L").point(lambda v_: 255 if v_ < 55 else 0)
                bluish = ImageChops.subtract(b, r, 1, 3).point(lambda v_: 255 if v_ > 0 else 0)  # blue >= red - 2
                grey = ImageChops.lighter(ImageChops.difference(r, _), ImageChops.difference(_, b))
                built = ImageChops.multiply(grey.point(lambda v_: 255 if v_ < 10 else 0),
                                            img.convert("L").point(lambda v_: 255 if v_ > 85 else 0))
                # snow, sand and pale maps look grey all over: there the building mask is useless, so drop it
                small = built.resize((64, 64))
                if sum(1 for i in range(64) for j in range(64) if small.getpixel((i, j)) > 127) > 0.2 * 64 * 64:
                    built = Image.new("L", built.size, 0)
                # 27 Nov: on some maps the roofs are DARK grey and the light grey is pavement - Abandoned Town's
                # holding spots avoided the yards and sat against the blocks, tanks drove into the walls. Dark grey =
                # buildings only on the maps checked by eye (elsewhere it is asphalt, fields or cliffs).
                if dst in DARK_ROOFS:
                    roof = ImageChops.multiply(grey.point(lambda v_: 255 if v_ < 14 else 0),
                                               img.convert("L").point(lambda v_: 255 if 30 < v_ < 88 else 0))
                    built = ImageChops.lighter(built, roof)
                # lighter lakes and seas (21 Nov: Poland's lake was missed - routes and a point went across it):
                # blue over green over red, not bright; only wide areas (snow shading and roofs are small or grey).
                # Checked on all 60 Ground maps: seas, rivers and lakes, no land.
                on = lambda a_, c_, t_: ImageChops.subtract(a_, c_, 1, 0).point(lambda v_: 255 if v_ >= t_ else 0)
                lake = ImageChops.multiply(ImageChops.multiply(on(b, _, 5), on(b, r, 15)),
                                           ImageChops.multiply(on(_, r, 6), img.convert("L").point(lambda v_: 255 if v_ < 110 else 0)))
                lake = lake.filter(ImageFilter.MinFilter(9)).filter(ImageFilter.MaxFilter(9))
                # 30 Dec: "dark and bluish" lines 1-2 pixels thin are road edges and shadows, not water (Advance to
                # the Rhine: along every street) - a spot beside them was refused as "by water"
                thin = ImageChops.multiply(dark, bluish)
                wet = ImageChops.lighter(thin.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3)), lake)
                if dst in DARK_WATER:  # 30 Nov: wide dark-grey water (American Valley's lake: an I-HAWK stood in it)
                    deep = ImageChops.multiply(grey.point(lambda v_: 255 if v_ < 14 else 0),
                                               img.convert("L").point(lambda v_: 255 if v_ < 62 else 0))
                    wet = ImageChops.lighter(wet, deep.filter(ImageFilter.MinFilter(15)).filter(ImageFilter.MaxFilter(15)))
                # 30 Dec: no water where a building stands (the level's own objects, see obstacles()) - the colour
                # rules took Sun City's new navy roofs for water: spots beside houses refused, base lines orange.
                # Water the height data knows (below) stays water.
                ob = obstacles(dst, mw)
                if ob:
                    S, ob_box, pb = ob[2], ob[3], views[0]["box"]
                    solid = Image.frombytes("L", (S, S), ob[0]).point(lambda v_: 255 if v_ == 3 else 0)
                    ext = ((pb[0] - ob_box[0]) / (ob_box[2] - ob_box[0]) * S, (ob_box[3] - pb[3]) / (ob_box[3] - ob_box[1]) * S,
                           (pb[2] - ob_box[0]) / (ob_box[2] - ob_box[0]) * S, (ob_box[3] - pb[1]) / (ob_box[3] - ob_box[1]) * S)
                    solid = solid.filter(ImageFilter.MaxFilter(3)).transform(wet.size, Image.EXTENT, ext, Image.NEAREST)
                    wet = ImageChops.subtract(wet, solid)
                deep = deep_water(dst, mw, views[0]["box"], wet.size)
                if deep:
                    wet = ImageChops.lighter(wet, deep)
                _water[dst] = (wet, built, views[0]["box"])
        except Exception:
            _water[dst] = None
    return _water[dst]


# ---------------------------------------------------------------- roads (the AI drives along them)
# Tested in scratchpad/rd.py: white top-hat + the game's orange drawn roads, water and wide blobs out, then a
# Dijkstra over the result. Sizes are pixels of the map's sharpest picture; a route's waypoints are in world metres.
_roads, _routes = {}, {}
_STEPS = ((-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0),
          (-1, -1, 1.4142), (-1, 1, 1.4142), (1, -1, 1.4142), (1, 1, 1.4142))
ROAD_GRID = 1024  # the router's grid on a 4 km map (13 Dec: was 512 = 8 m cells; now 4 m, so narrow streets stay
#                   open); 512 on smaller ones (2 km: 4 m too) - road_grid(), rr[7]
BLOCKED = 255  # route cost code: off the game's navmesh - no route goes there
NAV_REACH = 24  # metres: a spot this close to the navmesh can be driven to (AI moves use the navmesh)
NAV_AREA = 60  # metres: off the mesh with mesh this close on 3 or 4 sides = a block in a town (see _enclosed)
_navs = {}


def nav_polys(dst, mw):
    """13 Dec: the game's own navigation mesh of the map (levels/<map>.bin, the mesh AI tank moves drive on), as
    polygons [(x, z), ...] - packed by dev/generators/make_navmesh.py. None if the map has none in our data
    (Maginot Line keeps its mesh in a form we can't read: the map picture guesses the roads there)."""
    if dst not in _navs:
        _navs[dst] = None
        name = dst + ".nav"
        if name in getattr(mw, "PACKED", ()):
            try:
                import zlib
                from array import array
                blob = mw.read_pack(name)
                a = array("i", zlib.decompress(blob[blob.index(b"\n") + 1:]))
                out, i = [], 0
                while i < len(a):
                    n = a[i]
                    out.append([(a[i + 1 + 2 * k] / 10.0, a[i + 2 + 2 * k] / 10.0) for k in range(n)])
                    i += 1 + 2 * n
                _navs[dst] = out or None
            except Exception:
                _navs[dst] = None
    return _navs[dst]


_obs = {}


def obstacles(dst, mw):
    """13 Dec: what stands on the map - from the level's placed objects and their models' sizes
    (dev\\generators\\make_obstacles.py, data\\mapdata7.pack). (cls, top, S, box, populated): bytes per route-grid
    cell, rows from the north edge - cls 0 nothing, 1 tree, 2 low (wall, fence: 1-2.5 m), 3 building / tall
    solid; top = the tallest object there, metres. None if the map isn't in our data."""
    if dst not in _obs:
        _obs[dst] = None
        name = dst + ".obs"
        if name in getattr(mw, "PACKED", ()):
            try:
                import zlib
                blob = mw.read_pack(name)
                cut = blob.index(b"\n")
                hdr = json.loads(blob[:cut])
                raw, S = zlib.decompress(blob[cut + 1:]), hdr["S"]
                from PIL import Image, ImageFilter
                # where the level places objects at all (+-~100 m): outside it (Berlin's outer city) only the
                # picture knows the buildings
                some = Image.frombytes("L", (S, S), raw[:S * S]).point(lambda q: 255 if q else 0)
                some = some.resize((S // 8, S // 8), Image.BOX).point(lambda q: 255 if q else 0)
                some = some.filter(ImageFilter.MaxFilter(7)).resize((S, S), Image.NEAREST).tobytes()
                _obs[dst] = (raw[:S * S], raw[S * S:], S, hdr["box"], some)
            except Exception:
                _obs[dst] = None
    return _obs[dst]


def nav_mask(dst, mw, box, W, H):
    """The navmesh drawn on a W x H picture of box (white = drivable), or None. Outlines too, so a lane thinner
    than a pixel stays joined up."""
    polys = nav_polys(dst, mw)
    if not polys:
        return None
    from PIL import Image, ImageDraw
    img = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(img)
    sx, sz = W / (box[2] - box[0]), H / (box[3] - box[1])
    for q in polys:
        pts = [((x - box[0]) * sx, (box[3] - z) * sz) for x, z in q]
        d.polygon(pts, fill=255, outline=255)
    return img


def _ribbons(mask):
    """Only the thin, long components: a road is a ribbon, a rock field or a town block is a wide blob (it does
    not survive an erosion), so those go."""
    from PIL import Image, ImageFilter
    W, H = mask.size
    px, keep, seen = mask.tobytes(), bytearray(W * H), bytearray(W * H)
    for start in range(W * H):
        if not px[start] or seen[start]:
            continue
        seen[start] = 1
        stack, comp = [start], []
        x0 = x1 = start % W
        z0 = z1 = start // W
        while stack:
            i = stack.pop()
            comp.append(i)
            x, z = i % W, i // W
            if x < x0: x0 = x
            elif x > x1: x1 = x
            if z < z0: z0 = z
            elif z > z1: z1 = z
            for j, ok in ((i - 1, x > 0), (i + 1, x + 1 < W), (i - W, z > 0), (i + W, z + 1 < H)):
                if ok and px[j] and not seen[j]:
                    seen[j] = 1
                    stack.append(j)
        if math.hypot(x1 - x0, z1 - z0) < 35:  # a speck, not a road
            continue
        blob = bytearray(W * H)
        for i in comp:
            blob[i] = 255
        thin = sum(1 for v_ in Image.frombytes("L", (W, H), bytes(blob)).crop((x0, z0, x1 + 1, z1 + 1))
                   .filter(ImageFilter.MinFilter(5)).tobytes() if v_)
        if thin <= 0.15 * len(comp):  # survived the erosion: a ribbon
            for i in comp:
                keep[i] = 255
    return Image.frombytes("L", (W, H), bytes(keep))


def _enclosed(npx, S, r):
    """255 where a cell off the navmesh has mesh within r cells on at least 3 of its 4 sides (left, right, up,
    down): inside a town block or a walled yard - the mesh goes round it, so the AI can't drive there. A cell
    beside a lane over open ground sees mesh on one side only."""
    far = r + 1
    hits = bytearray(S * S)
    for row in range(S):  # nearest mesh cell to the left, then to the right, along each row
        o, last = row * S, -far
        for x in range(S):
            if npx[o + x]:
                last = x
            elif x - last <= r:
                hits[o + x] += 1
        last = S + far
        for x in range(S - 1, -1, -1):
            if npx[o + x]:
                last = x
            elif last - x <= r:
                hits[o + x] += 1
    for x in range(S):  # and up / down each column
        last = -far
        for z in range(S):
            if npx[z * S + x]:
                last = z
            elif z - last <= r:
                hits[z * S + x] += 1
        last = S + far
        for z in range(S - 1, -1, -1):
            if npx[z * S + x]:
                last = z
            elif last - z <= r:
                hits[z * S + x] += 1
    return bytes(255 if h >= 3 else 0 for h in hits)


def _main_part(cost, S):
    """255 where a cell belongs to the biggest joined-up part of the routable cells (8-neighbours), else 0.
    One labelling pass over a grid with a 1-cell border (no edge checks): ~1 s for 1024 x 1024."""
    from array import array
    Q = S + 2
    ok = bytearray(Q * Q)
    for z in range(S):
        o = (z + 1) * Q + 1
        ok[o:o + S] = bytes(0 if c == BLOCKED else 1 for c in cost[z * S:(z + 1) * S])
    lab = array("i", bytes(4 * Q * Q))
    nbr = (-1, 1, -Q, Q, -Q - 1, -Q + 1, Q - 1, Q + 1)
    best, best_n, n = 0, 0, 0
    for s in range(Q * Q):
        if not ok[s] or lab[s]:
            continue
        n += 1
        lab[s], st, k = n, [s], 0
        while st:
            i = st.pop()
            k += 1
            for d in nbr:
                j = i + d
                if ok[j] and not lab[j]:
                    lab[j] = n
                    st.append(j)
        if k > best_n:
            best, best_n = n, k
    out = bytearray(S * S)
    for z in range(S):
        row = lab[(z + 1) * Q + 1:(z + 1) * Q + 1 + S]
        out[z * S:(z + 1) * S] = bytes(255 if q == best else 0 for q in row)
    return out


def road_rasters(dst, mw):
    """(costs, box, road mask, rock mask, picture size) of the map's sharpest view, cached per map.
    Roads: thin bright lines (white top-hat: L minus its grey opening) plus the orange of the game's drawn roads,
    minus water (coasts and surf read as roads); wide blobs dropped. Rock: bright colourless ground - the router
    makes it expensive, so routes keep to valleys and streets."""
    if dst in _roads:
        return _roads[dst]
    _roads[dst] = None
    try:
        from PIL import Image, ImageChops, ImageFilter
        views = sorted(mw.MAPS[dst].get("views", []), key=lambda v_: v_["box"][2] - v_["box"][0])
        if views:
            box = views[0]["box"]
            img = Image.open(io.BytesIO(mw.read_pack(views[0]["img"]))).convert("RGB")
            W, H = img.size
            lum, r, g, b = img.convert("L"), *img.split()
            top = ImageChops.subtract(lum, lum.filter(ImageFilter.MinFilter(9)).filter(ImageFilter.MaxFilter(9)))
            hist, acc, thr = top.histogram(), 0, 6
            for v_ in range(255, -1, -1):  # the brightest 6 % of the picture, threshold at least 6
                acc += hist[v_]
                if acc >= 0.06 * W * H:
                    thr = max(6, v_)
                    break
            road = top.point(lambda v_: 255 if v_ >= thr else 0)
            # the game's drawn roads are orange: red well above blue, a little above green
            orange = ImageChops.multiply(  # strict: R-B ~150 and R-G ~75 on the drawn roads, not dry grass
                ImageChops.subtract(r, b).point(lambda v_: 255 if v_ > 90 else 0),
                ImageChops.subtract(r, g).point(lambda v_: 255 if 40 < v_ < 110 else 0))
            # water out, grown by 9 px like Layout.wet: surf and coasts otherwise read as roads. The same water as
            # Layout.wet (lakes too - 21 Nov: Poland's routes went straight over its lake, which only the preview's
            # check knew about); water costs 250 a step, so routes go round it
            wm = water_mask(dst, mw)
            sea = wm[0] if wm and wm[0].size == img.size else ImageChops.multiply(
                lum.point(lambda v_: 255 if v_ < 55 else 0), ImageChops.subtract(b, r, 1, 3).point(lambda v_: 255 if v_ > 0 else 0))
            wet9 = sea.filter(ImageFilter.MaxFilter(9))
            # bright ribbons go through the blob filter; the drawn roads are roads as they are (a whole network is
            # one component, which the blob test would throw away)
            road = ImageChops.lighter(_ribbons(ImageChops.subtract(road, wet9)), ImageChops.subtract(orange, wet9))
            # 8 Dec: woods - darker green than the ground around them (Flanders: AI tanks stuck in its woods and
            # trench lines; routes went straight through). A price, not a wall: checked on Flanders, Poland, Normandy,
            # Hurtgen, Tunisia, Karelia (scratchpad woods.png) - pale and desert maps get none
            darker = ImageChops.subtract(lum.filter(ImageFilter.BoxBlur(max(3, W // 64) * 3)), lum).point(lambda v_: 255 if v_ >= 10 else 0)
            wood = ImageChops.multiply(ImageChops.multiply(ImageChops.subtract(g, r).point(lambda v_: 255 if v_ >= 4 else 0),
                                                           ImageChops.subtract(g, b).point(lambda v_: 255 if v_ >= 12 else 0)), darker)
            wood = wood.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(3))
            flat = ImageChops.lighter(ImageChops.difference(r, g), ImageChops.difference(g, b))
            rock = ImageChops.multiply(flat.point(lambda v_: 255 if v_ < 14 else 0),
                                       lum.point(lambda v_: 255 if v_ > 110 else 0)).filter(ImageFilter.MaxFilter(3))
            S = ROAD_GRID if box[2] - box[0] > 3000 else ROAD_GRID // 2
            rp = road.filter(ImageFilter.MaxFilter(3)).resize((S, S), Image.NEAREST).tobytes()
            kp = rock.resize((S, S), Image.NEAREST).tobytes()
            wp = sea.resize((S, S), Image.NEAREST).tobytes()
            dp = wood.resize((S, S), Image.NEAREST).tobytes()
            cost = bytearray(S * S)
            for i in range(S * S):
                cost[i] = 1 if rp[i] else (250 if wp[i] else (60 if kp[i] else (30 if dp[i] else 8)))
            # 13 Dec: the game's navmesh (the mesh AI tank moves drive on). Where it is dense - towns, a factory,
            # Breslau's whole centre - it is the only way through: off it = blocked (Sweden: routes went through
            # blocks of houses and across the harbour). Elsewhere it is a few lanes over open ground the AI also
            # drives on (Eastern Europe has it only in its town), so off it the picture's guess still counts.
            # On it: a lane (costs as a road), also over "water" (a bridge), "rock" or "woods".
            # 13 Dec: the real buildings, walls and trees (placed objects) instead of the picture's guess where
            # we have them: a building blocks, a wall or fence costs like rock (a tank can push through some),
            # trees like woods. The navmesh below still wins (it knows the gaps).
            ob = obstacles(dst, mw)
            if ob and ob[2] == S and [round(v) for v in ob[3]] == [round(v) for v in box]:
                ocls = ob[0]
                for i in range(S * S):
                    k = ocls[i]
                    if k == 3:
                        cost[i] = BLOCKED
                    elif k == 2 and cost[i] != 250:
                        cost[i] = 60
                    elif k == 1 and cost[i] in (1, 8):
                        cost[i] = 30
            nav, reach, raw = nav_mask(dst, mw, box, S, S), None, bytes(cost)  # raw: picture + objects, no mesh
            if nav:
                from PIL import ImageFilter
                npx = nav.tobytes()
                cell = (box[2] - box[0]) / S
                dense = _enclosed(npx, S, max(2, round(NAV_AREA / cell)))
                for i in range(S * S):
                    if npx[i]:
                        cost[i] = 1
                    elif dense[i]:
                        cost[i] = BLOCKED
                # only the main part: bits of mesh inside yards or on roofs aren't joined to it (Abandoned
                # Factory: a base set down on one got no route at all)
                main = _main_part(cost, S)
                for i in range(S * S):
                    if not main[i]:
                        cost[i] = BLOCKED
                strict = bytes(255 if npx[i] and main[i] else 0 for i in range(S * S))
                k = 2 * max(1, round(NAV_REACH / cell)) + 1
                near = Image.frombytes("L", (S, S), strict).filter(ImageFilter.MaxFilter(min(k, 25))).tobytes()
                # reach: drivable to - near the mesh, or off it where it isn't dense (open ground)
                reach = (bytes(255 if near[i] or not dense[i] else 0 for i in range(S * S)), strict, dense)
            _roads[dst] = (bytes(cost), box, road, rock, (W, H), reach, raw, S)
    except Exception:
        _roads[dst] = None
    return _roads[dst]


# How strongly a route keeps to roads: cost per step of (road, open ground, rock / town blocks). "road" follows
# roads even on a long way round, "mixed" cuts corners, "direct" goes nearly straight (only water still costs).
# LIMIT: longest way round (x the straight line) a style may take before the next, more direct one is tried.
STYLES = {"road": (1, 8, 60, 40), "mixed": (1, 3, 12, 14), "direct": (1, 1.5, 4, 6)}  # 8 Dec: + woods
LIMIT = {"road": 1.45, "mixed": 1.3, "direct": 9.0}
ORDER = [("road", "mixed", "direct"), ("mixed", "direct"), ("direct",)]  # tank 1, 2, 3, then again
_styled = {}


def style_cost(dst, cost, style):
    """The cost raster with a style's prices. Water: WATER_PRICE a step (16 Dec: was 250 - a route waded through
    25 m of pond rather than drive 800 m round it, and across Eastern Europe's river rather than over a bridge its
    team had worn)."""
    if (dst, style) not in _styled:
        rd, op, rk, wd = STYLES[style]
        tbl = {1: rd, 8: op, 60: rk, 30: wd, 250: WATER_PRICE, BLOCKED: None}
        _styled[(dst, style)] = [tbl[c] for c in cost]
    return _styled[(dst, style)]


_fields = {}


def drive_field(dst, mw, src):
    """How far a drive (metres, along the 'mixed' route - the cheapest by route cost) every spot of the map is from
    src, on a 256 grid: one Dijkstra over the whole map, so a capture point's drive from each base costs nothing
    more to check. None without a map picture."""
    rr = road_rasters(dst, mw)
    if not rr:
        return None
    S2, box = rr[7] // 2, rr[1]
    key = (dst, int((src[0] - box[0]) / (box[2] - box[0]) * S2), int((box[3] - src[1]) / (box[3] - box[1]) * S2))
    if key in _fields:
        return _fields[key]
    import heapq
    c5 = style_cost(dst, rr[0], "mixed")
    S = rr[7]
    cost = []
    for z in range(S2):  # 2x2 cells into one: the cheapest of them (a road stays a road), water if half is,
        for x in range(S2):  # off the navmesh if all four are
            q = [c5[(2 * z + a_) * S + 2 * x + b_] for a_ in (0, 1) for b_ in (0, 1)]
            q = [v_ for v_ in q if v_ is not None]
            cost.append(None if not q else (WATER_PRICE if sum(v_ == WATER_PRICE for v_ in q) >= 2 else min(v_ for v_ in q if v_ != WATER_PRICE)))
    start = snap_cell(cost, S2, min(S2 - 1, max(0, key[1])), min(S2 - 1, max(0, key[2])))
    if start is None:
        return None
    dist, metres = [1e18] * (S2 * S2), [1e18] * (S2 * S2)
    cell = (box[2] - box[0]) / S2
    dist[start], metres[start], pq = 0.0, 0.0, [(0.0, start)]
    while pq:
        d, i = heapq.heappop(pq)
        if d > dist[i]:
            continue
        z, x = divmod(i, S2)
        for dx, dz, w in _STEPS:
            jx, jz = x + dx, z + dz
            if 0 <= jx < S2 and 0 <= jz < S2:
                j = jz * S2 + jx
                if cost[j] is None:
                    continue
                nd = d + cost[j] * w
                if nd < dist[j]:
                    dist[j], metres[j] = nd, metres[i] + w * cell
                    heapq.heappush(pq, (nd, j))
    if len(_fields) > 40:
        _fields.clear()
    _fields[key] = out = (metres, box, S2)
    return out


def snap_cell(cost, S, x, z, r=40):
    """The nearest routable cell to grid cell (x, z) (itself if it is one), within r cells; None if none."""
    if cost[z * S + x] is not None:
        return z * S + x
    for d in range(1, r + 1):
        best = None
        for i in range(-d, d + 1):
            for jx, jz in ((x + i, z - d), (x + i, z + d), (x - d, z + i), (x + d, z + i)):
                if 0 <= jx < S and 0 <= jz < S and cost[jz * S + jx] is not None:
                    e = (jx - x) ** 2 + (jz - z) ** 2
                    if best is None or e < best[0]:
                        best = (e, jz * S + jx)
        if best:
            return best[1]
    return None


def field_at(f, x, z):
    dist, box, S2 = f
    i = int((x - box[0]) / (box[2] - box[0]) * S2)
    j = int((box[3] - z) / (box[3] - box[1]) * S2)
    if not (0 <= i < S2 and 0 <= j < S2):
        return 1e18
    if dist[j * S2 + i] < 1e17:
        return dist[j * S2 + i]
    r = max(1, int(NAV_REACH / ((box[2] - box[0]) / S2)))  # 13 Dec: off the navmesh - its nearest drivable cell
    near = [dist[v * S2 + u] for v in range(max(0, j - r), min(S2, j + r + 1)) for u in range(max(0, i - r), min(S2, i + r + 1))]
    return min(near)


def pick_route(dst, mw, a, b, wear, n, branch=None):
    """The n-th tank's route: its style's turn (road-bound, mixed, direct), falling back to a more direct style
    when that would be too long a way round. Same wear as route(): tanks of one style still spread out."""
    r = None
    for st in ORDER[n % len(ORDER)]:
        r = route(dst, mw, a, b, wear, branch, st)
        if not r or r[2] <= LIMIT[st]:
            break
    return r


def _search(cost, used, S, start, goal_, box):
    """A* over the route grid from cell start to cell goal_ inside box (x0, x1, z0, z1, cells): the cheapest way
    by cost + used (the wear), 8 directions. Returns prev (cell -> the cell before it, -1 = not reached)."""
    import heapq
    x0, x1, z0, z1 = box
    gz, gx = divmod(goal_, S)
    hyp, push, pop = math.hypot, heapq.heappush, heapq.heappop
    dist, prev = [1e18] * (S * S), [-1] * (S * S)
    dist[start] = 0.0
    pq = [(hyp(start % S - gx, start // S - gz), 0.0, start)]
    while pq:
        _, d, i = pop(pq)
        if i == goal_:
            break
        if d > dist[i]:
            continue
        z, x = divmod(i, S)
        for dx, dz, w in _STEPS:
            jx, jz = x + dx, z + dz
            if x0 <= jx <= x1 and z0 <= jz <= z1:
                j = jz * S + jx
                c = cost[j]
                if c is None:
                    continue
                nd = d + (c + used[j]) * w
                if nd < dist[j]:
                    dist[j], prev[j] = nd, i
                    push(pq, (nd + hyp(jx - gx, jz - gz), nd, j))
    return prev


def route(dst, mw, a, b, wear=None, branch=None, style="road"):
    """wear (a bytearray, one per team): every route found adds to the cost of the cells it uses, so the next
    tank takes the next-best road and a team fans out over parallel roads instead of queueing on one. Routes
    with wear are only remembered when 'branch' names them (the preview's 1st / 2nd / 3rd branch).
    How a tank gets from a to b: (waypoints (x, z), share of them on a road, length / straight-line length),
    or None if the map has no picture. Roads cost 1, open ground 8, rock 60 per step; A* gives the same path as
    Dijkstra but stops early, which keeps a battle's worth of routes down to seconds."""
    key = (dst, int(a[0] // 30), int(a[1] // 30), int(b[0] // 30), int(b[1] // 30), branch, style)
    keep_ = wear is None or branch is not None
    if keep_ and key in _routes:  # same two spots within 30 m: same route, cut to the exact ends
        r = _routes[key]
        return None if not r else ([(a[0], a[1])] + r[0][1:-1] + [(b[0], b[1])], r[1], r[2], r[3])
    out = None
    rr = road_rasters(dst, mw)
    if rr:
        cost, box = style_cost(dst, rr[0], style), rr[1]
        S = rr[7]
        used = wear if wear is not None else bytes(S * S)
        mx, mz = box[2] - box[0], box[3] - box[1]
        clip = lambda v_: max(0, min(S - 1, v_))
        sx, sz = (clip(int((a[0] - box[0]) / mx * S)), clip(int((box[3] - a[1]) / mz * S)))
        gx, gz = (clip(int((b[0] - box[0]) / mx * S)), clip(int((box[3] - b[1]) / mz * S)))
        # row-major, like the cost bytes; 13 Dec: an end off the navmesh starts / ends at its nearest drivable cell
        start, goal_ = snap_cell(cost, S, sx, sz, 60), snap_cell(cost, S, gx, gz, 60)
        if start is None or goal_ is None:
            start, goal_ = sz * S + sx, gz * S + gx
        else:
            sz, sx = divmod(start, S)
            gz, gx = divmod(goal_, S)
        if start == goal_:
            out = ([(a[0], a[1]), (b[0], b[1])], 1.0, 1.0, [False, False])
        else:
            # 15 Dec (Port Novorossiysk deathmatch took over a minute to build: on open 4 km maps the search
            # spread over most of the map for every route): it looks inside the box round both ends first
            # (+ half their distance, 300 m at least) - the best route rarely leaves it - and over the whole
            # map only when the box got in the way ('held'). Same routes as before in 79 of 80 test routes on 8
            # maps, in about 60 % of the time. Port Novorossiysk stays slow (~50 s): there most routes are long
            # ways round the harbour and need the whole map. Tried and dropped: a stronger pull to the goal
            # (little gain, worse routes) and a strip found on a half-size grid (routes up to 2.4 x dearer).
            m_ = max(int(300 / (mx / S)), int(0.5 * math.hypot(gx - sx, gz - sz)))
            bx = (max(0, min(sx, gx) - m_), min(S - 1, max(sx, gx) + m_), max(0, min(sz, gz) - m_), min(S - 1, max(sz, gz) + m_))
            prev = _search(cost, used, S, start, goal_, bx)
            i, held = goal_, prev[goal_] < 0  # held: the box got in the way - no way inside, the way runs
            while i >= 0 and not held:        # along its edge (it wanted out), or it wades through water
                z_, x_ = divmod(i, S)
                held = cost[i] >= 250 or (bx[0] > 0 and x_ - bx[0] < 3) or (bx[1] < S - 1 and bx[1] - x_ < 3) or \
                    (bx[2] > 0 and z_ - bx[2] < 3) or (bx[3] < S - 1 and bx[3] - z_ < 3)
                i = prev[i]
            if held:
                prev = _search(cost, used, S, start, goal_, (0, S - 1, 0, S - 1))
            if prev[goal_] >= 0:
                cells, i = [], goal_
                while i >= 0:
                    cells.append(i)
                    i = prev[i]
                cells.reverse()
                on = sum(1 for i in cells if cost[i] == 1) / float(len(cells))
                kept = straighten(cells, cost, S)
                pts = [(box[0] + (i % S + 0.5) / S * mx, box[3] - (i // S + 0.5) / S * mz) for i in kept]
                pts[0], pts[-1] = (a[0], a[1]), (b[0], b[1])
                length = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(pts, pts[1:]))
                out = (pts, on, length / max(1.0, math.hypot(b[0] - a[0], b[1] - a[1])),
                       [cost[i] == 1 for i in kept])  # which points are on a road
                if wear is not None:  # +3 on the route and the cells beside it (a road costs 1, open ground 8)
                    for i in cells:
                        for j in (i, i - 1, i + 1, i - S, i + S):
                            if 0 <= j < S * S:
                                wear[j] = min(200, wear[j] + WEAR_STEP)
    if len(_routes) > 400:
        _routes.clear()
    if keep_:
        _routes[key] = out
    return out


def straighten(cells, cost, S, most=24):
    """13 Dec: the grid path without its staircase - keeps a cell only where the straight line from the last
    kept one would leave drivable ground (off the navmesh, water) or run longer than 'most' cells."""
    def clear(i, j):
        z0, x0 = divmod(i, S)
        z1, x1 = divmod(j, S)
        n = 2 * max(abs(x1 - x0), abs(z1 - z0))
        for k in range(1, n):
            c = cost[int(z0 + (z1 - z0) * k / n + 0.5) * S + int(x0 + (x1 - x0) * k / n + 0.5)]
            if c is None or c >= 250:
                return False
        return True
    out, a = [cells[0]], 0
    while a < len(cells) - 1:
        b = min(len(cells) - 1, a + most)
        while b > a + 1 and not clear(cells[a], cells[b]):
            b -= 1
        out.append(cells[b])
        a = b
    return out


def road_grid(dst, mw):
    """The size of a map's route grid (cells a side)."""
    rr = road_rasters(dst, mw)
    return rr[7] if rr else ROAD_GRID


def noise_wear(rnd, S=ROAD_GRID, amp=14):
    """8 Dec: a smooth random price over the whole map (0..amp a step; a road costs 1, open ground 8), new for every
    battle and team: the cheapest roads and valleys change, so the same map never gets the same routes."""
    from PIL import Image
    n = rnd.randint(5, 14)  # how big its hills are: a few wide ones or many small
    img = Image.frombytes("L", (n, n), bytes(rnd.randrange(256) for _ in range(n * n)))
    return bytearray(v_ * amp // 255 for v_ in img.resize((S, S), Image.BICUBIC).tobytes())


# 8 Dec: how a slot's tanks get there, drawn per battle. style = how much it keeps to roads; vias = detours as
# (along the way 0..1, sideways x the distance, + = left); pause = seconds held at each waypoint (bounding
# overwatch); delay = seconds after the others it leaves (reserve).
def plan_tactic(rnd, side):
    """side: the team's favourite flank this battle (+1 / -1), so a team sometimes masses on one side."""
    kind = rnd.choices(["road", "cut", "straight", "hook", "wide", "zigzag", "probe"], [3, 3, 2, 4, 3, 2, 2])[0]
    s = side if rnd.random() < 0.6 else -side
    vias = {"hook": [(rnd.uniform(0.3, 0.6), s * rnd.uniform(0.2, 0.45))],
            "wide": [(rnd.uniform(0.35, 0.7), s * rnd.uniform(0.5, 0.85))],
            "zigzag": [(rnd.uniform(0.2, 0.35), s * rnd.uniform(0.15, 0.3)), (rnd.uniform(0.55, 0.75), -s * rnd.uniform(0.15, 0.3))],
            "probe": [(rnd.uniform(0.25, 0.45), rnd.uniform(-0.1, 0.1)), (rnd.uniform(0.55, 0.7), s * rnd.uniform(0.3, 0.55))]
            }.get(kind, [])
    style = {"road": "road", "cut": "mixed", "straight": "direct"}.get(kind) or rnd.choice(["road", "mixed", "mixed", "direct"])
    pause = (6, 15) if rnd.random() < 0.3 else None  # 9 Dec (Dani: slow start): was 8-25 s at every waypoint
    delay = rnd.uniform(15, 40) if rnd.random() < 0.1 else 0.0  # was 30-110 s for 15 % (last tank out at 133 s)
    return dict(kind=kind, style=style, vias=vias, pause=pause, delay=delay)


def team_plan(rnd, leads, side):
    """A team in fireteams of 1-3 slots (random every battle), each fireteam one tactic: the same detours, pauses and
    departure, while the route wear still spreads its tanks over parallel ways. {slot's first tank: tactic}"""
    leads, out = list(leads), {}
    rnd.shuffle(leads)
    while leads:
        k = min(len(leads), rnd.choice((1, 2, 2, 3)))
        t_ = plan_tactic(rnd, side)
        for n_ in leads[:k]:
            out[n_] = t_
        leads = leads[k:]
    return out


def tactic_route(dst, mw, lay, a, b, wear, tac):
    """A route a -> b the tactic's way: through its detour points (moved to drivable ground, not water, rock or
    woods), in its style. Falls back to the plain styles (pick_route's order) if a detour can't be driven."""
    rr = road_rasters(dst, mw)
    d = math.hypot(b[0] - a[0], b[1] - a[1])
    if rr and d > 300 and tac.get("vias"):
        cost, box, S = rr[0], rr[1], rr[7]

        def free(x, z):
            i, j = int((x - box[0]) / (box[2] - box[0]) * S), int((box[3] - z) / (box[3] - box[1]) * S)
            return 0 <= i < S and 0 <= j < S and cost[j * S + i] in (1, 8) and lay.ok(x, z)
        ux, uz = (b[0] - a[0]) / d, (b[1] - a[1]) / d
        pts = [a]
        for t_, side in tac["vias"]:
            cx, cz = a[0] + ux * d * t_ - uz * d * side, a[1] + uz * d * t_ + ux * d * side
            got = next(((cx + r_ * math.cos(k_ * 0.785), cz + r_ * math.sin(k_ * 0.785)) for r_ in (0, 40, 80, 120, 160)
                        for k_ in range(8 if r_ else 1) if free(cx + r_ * math.cos(k_ * 0.785), cz + r_ * math.sin(k_ * 0.785))), None)
            if got:
                pts.append(got)
        pts.append(b)
        if len(pts) > 2:
            legs = [route(dst, mw, p, q, wear, None, tac["style"]) for p, q in zip(pts, pts[1:])]
            if all(legs):
                way = legs[0][0] + [p for l_ in legs[1:] for p in l_[0][1:]]
                road = legs[0][3] + [f for l_ in legs[1:] for f in l_[3][1:]]
                length = sum(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(way, way[1:]))
                if length / max(1.0, d) <= 2.8:
                    return way, sum(road) / float(len(road)), length / max(1.0, d), road, True
    order = {"road": ("road", "mixed", "direct"), "mixed": ("mixed", "direct"), "direct": ("direct",)}[tac.get("style", "road")]
    r = None
    for st in order:
        r = route(dst, mw, a, b, wear, None, st)
        if not r or r[2] <= LIMIT[st]:
            break
    return r and r + (False,)


_clear = {}


def clearance(dst, mw):
    """13 Dec: (clearance, wide): how far (route-grid cells, up to CLEAR_MAX) each cell is from anything a tank
    can't drive through - a building, the edge of the navmesh in a town, water - and the most of that within 3
    cells. Both small = a narrow street, a gap, a bridge."""
    if dst not in _clear:
        _clear[dst] = None
        rr = road_rasters(dst, mw)
        if rr:
            from PIL import Image, ImageChops, ImageFilter
            S = rr[7]
            grown = Image.frombytes("L", (S, S), bytes(255 if c == BLOCKED or c == 250 else 0 for c in rr[0]))
            acc = Image.new("L", (S, S), 0)
            for r in range(CLEAR_MAX):  # grow the walls a cell at a time: +1 for every step a cell isn't reached yet
                acc = ImageChops.add(acc, grown.point(lambda q: 0 if q else 1))
                grown = grown.filter(ImageFilter.MaxFilter(3))
            # wide: the most open cell within 3 cells - next to one wall with open ground on the other side is
            # wide; between two walls (a street, a gap, a bridge) both stay small
            _clear[dst] = (acc.tobytes(), acc.filter(ImageFilter.MaxFilter(7)).tobytes())
    return _clear[dst]


CLEAR_MAX = 8  # cells (32 m): wider than this is open ground
NARROW = 4  # cells: a passage no more than ~2 x 16 m wide counts as a chokepoint


def chokepoints(dst, mw, groups, avoid=(), n=4, apart=150.0):
    """13 Dec: where a side has no way round - a narrow street, a gap between buildings, a bridge, a pass between
    lakes. groups: [[route, route, ...], ...] - the routes to one goal (each route [(x, z), ...]), spread apart
    by the route wear; a cell 2/3 of a group's routes cross (within 2 cells, ~8 m) where the drivable ground is
    narrow is a chokepoint on the way to that goal. avoid: spots (bases, capture points) - nothing within 120 m counts.
    [(score, x, z, width m)], best first, at least 'apart' metres apart; score = goals it is on x narrowness."""
    rr, cw = road_rasters(dst, mw), clearance(dst, mw)
    if not rr or not cw:
        return []
    cl, wide = cw
    S, box = rr[7], rr[1]
    mx, mz = box[2] - box[0], box[3] - box[1]
    cell = mx / S
    score = {}
    for routes in groups:
        if len(routes) < 2:
            continue
        seen = {}  # cell -> routes of this group through it (within 1 cell)
        for pts in routes:
            mine = set()
            for (ax, az), (bx, bz) in zip(pts, pts[1:]):
                steps = max(1, int(math.hypot(bx - ax, bz - az) / cell))
                for t in range(steps + 1):
                    i = int((ax + (bx - ax) * t / steps - box[0]) / mx * S)
                    j = int((box[3] - az - (bz - az) * t / steps) / mz * S)
                    for dj in (-2, -1, 0, 1, 2):
                        for di in (-2, -1, 0, 1, 2):
                            if 0 <= i + di < S and 0 <= j + dj < S:
                                mine.add((j + dj) * S + i + di)
            for c in mine:
                seen[c] = seen.get(c, 0) + 1
        need = max(2, int(math.ceil(len(routes) * 2 / 3.0)))
        for c, cnt in seen.items():
            if cnt >= need and cl[c] > 0 and wide[c] <= NARROW:  # cl 0 = the wall itself
                score[c] = score.get(c, 0) + (NARROW + 1 - wide[c])
    cands = []
    for c, sc in score.items():
        j, i = divmod(c, S)
        x, z = box[0] + (i + 0.5) * cell, box[3] - (j + 0.5) * mz / S
        if not any(math.hypot(x - p[0], z - p[1]) < 120 for p in avoid):
            cands.append((sc, x, z, 2 * wide[c] * cell))
    cands.sort(reverse=True)
    out = []
    for c in cands:
        if all(math.hypot(c[1] - o[1], c[2] - o[2]) >= apart for o in out):
            out.append(c)
        if len(out) == n:
            break
    return out


WHEEL_ARRIVE = 30  # m: how close a wheeled vehicle has to get to a spot (it can't turn on the spot)
SCOUT_ARRIVE = 70  # m: the same on a scout's rounds


def water_m(dst, mw, a, b):
    """Metres of water (route cost 250) on the straight line a -> b."""
    rr = road_rasters(dst, mw)
    if not rr:
        return 0.0
    cost, box, S = rr[0], rr[1], rr[7]
    mx, mz = box[2] - box[0], box[3] - box[1]
    n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 4.0))
    wet = 0
    for t in range(n + 1):
        i, j = int((a[0] + (b[0] - a[0]) * t / n - box[0]) / mx * S), int((box[3] - a[1] - (b[1] - a[1]) * t / n) / mz * S)
        wet += 0 <= i < S and 0 <= j < S and cost[j * S + i] == 250
    return wet * math.hypot(b[0] - a[0], b[1] - a[1]) / n


def dry_waypoints(dst, mw, pts, wps, limit=30):
    """15 Dec (Dani's Poland recording: "AI are submarines in the lake"): the planned route goes round the water,
    but between two waypoints the game drives its own way - and 10 of that battle's 97 legs ran straight
    through 50-200 m of lake. So where the straight line from one waypoint to the next crosses water, a point of
    the route in between becomes a waypoint too, until no leg does (or 'limit' waypoints; 16 Dec: 30, a route along Poland's lake shore needed 20).
    pts: the route; wps: its waypoints. Returns (waypoints, the ones added - their circle is tighter)."""
    near = [min(range(len(pts)), key=lambda j: math.hypot(pts[j][0] - w[0], pts[j][1] - w[1])) for w in wps]
    stops = [(0, pts[0])] + sorted(zip(near, wps)) + [(len(pts) - 1, pts[-1])]
    added, k = set(), 0
    rr = road_rasters(dst, mw)

    def dry(p):  # a waypoint in the water is no help (a route that has to wade: its wet stretch stays one leg)
        i_, j_ = int((p[0] - rr[1][0]) / (rr[1][2] - rr[1][0]) * rr[7]), int((rr[1][3] - p[1]) / (rr[1][3] - rr[1][1]) * rr[7])
        return not (0 <= i_ < rr[7] and 0 <= j_ < rr[7]) or rr[0][j_ * rr[7] + i_] != 250
    while k < len(stops) - 1 and len(stops) - 2 < limit:
        (i, a), (j, b) = stops[k], stops[k + 1]
        m = rr and j - i > 1 and water_m(dst, mw, a, b) >= 12 and \
            next((m_ for d_ in range((j - i) // 2 + 1) for m_ in ((i + j) // 2 - d_, (i + j) // 2 + d_) if i < m_ < j and dry(pts[m_])), None)
        if m:
            stops.insert(k + 1, (m, pts[m]))
            added.add(pts[m])
        else:
            k += 1
    return [p for _, p in stops[1:-1]], added


def route_waypoints(pts, keep=2, apart=120.0, road=None):
    """Up to 'keep' points along a route, evenly spaced by its length (a third and two thirds of the way), at
    least 'apart' metres from each other and from both ends - a waypoint you are already inside is no waypoint."""
    cum, d = [0.0], 0.0
    for p, q in zip(pts, pts[1:]):
        d += math.hypot(q[0] - p[0], q[1] - p[1])
        cum.append(d)
    if d < 2 * apart:
        return []
    out = []
    for k in range(1, keep + 1):
        want, i = d * k / (keep + 1), 1
        while i < len(cum) - 1 and cum[i] < want:
            i += 1
        seg = cum[i] - cum[i - 1]
        t = 0.0 if seg <= 0 else (want - cum[i - 1]) / seg
        x = pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * t
        z = pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * t
        if road:  # snap to the nearest road point within 12 % of the route: tanks can always reach a road
            near = [j for j in range(len(pts)) if road[j] and abs(cum[j] - want) <= 0.12 * d]
            if near:
                x, z = pts[min(near, key=lambda j: abs(cum[j] - want))]
        if all(math.hypot(x - q[0], z - q[1]) > apart for q in out) and \
                math.hypot(x - pts[0][0], z - pts[0][1]) > apart and \
                math.hypot(x - pts[-1][0], z - pts[-1][1]) > apart:
            out.append((x, z))
    return out


class Layout:
    """Your base (at your spot), the enemy base (towards the map's middle) and the default capture points,
    all on dry, fairly flat ground of the detailed terrain."""

    def __init__(self, dst, spot, distance, n_points, mw, bases=None):
        if mw.MAPS[dst].get("kind") not in TANK_MAPS:
            raise RuntimeError("%s (%s map): tanks can't drive there. Pick a Ground map."
                               % (mw.MAPS[dst]["label"], mw.MAPS[dst].get("kind", "?").lower()))
        self.t = t = mw.terrain(dst)
        self.dst, self.mw = dst, mw
        self.loose = []  # 30 Dec: start / respawn spots that had to be taken by a wall (nothing clear nearby)
        self.water_px = water_mask(dst, mw)
        try:  # rocky outcrops: the "highest ground" a tank picks there is often inside the rock (2026-11-11 Attica).
            # Rock is speckled on the map picture; grass, fields and forest are even: local brightness spread
            from PIL import Image, ImageChops, ImageFilter
            v = sorted(mw.MAPS[dst]["views"], key=lambda v_: v_["box"][2] - v_["box"][0])[0]
            lum = Image.open(io.BytesIO(mw.read_pack(v["img"]))).convert("L")
            road = road_rasters(dst, mw)[2]
            self.rock_box = v["box"]
            r = max(2, round(16 / ((v["box"][2] - v["box"][0]) / lum.width)))  # ~16 m around
            self.rock_wh = lum.size
            self.rock_px = (lum.filter(ImageFilter.BoxBlur(r)).load(),
                            ImageChops.multiply(lum, lum).filter(ImageFilter.BoxBlur(r)).load(),
                            road.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.BoxBlur(r)).load())
            # 8 Dec: thin dark lines - trenches (Flanders: AI tanks sat half in one on a point), walls, ditches.
            # Only for picking where tanks park (contour lines count too on some maps: that only moves a spot)
            self.ditch_px = ImageChops.subtract(lum.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5)),
                                                lum).point(lambda q: 255 if q >= 14 else 0).load()
        except Exception:
            self.rock_px = None
        if t.fine.cell > 16:  # air maps with a tank corner: our height data there is too rough to set tanks down
            raise RuntimeError("%s has no detailed ground terrain in the Map Writer's data - tanks would float or sink. "
                               "Pick a Ground map." % mw.MAPS[dst]["label"])
        # where tanks may go: the map's own tank battle areas (all modes together, plus 150 m), else the
        # detailed terrain; fights head for its middle
        areas_ = [a["box"] for a in mw.AREAS.get(dst, []) if a.get("label") == "Tank battle area" and "box" in a]
        # 30 Dec: only battle areas that lie on the map's tank picture. Some of the game's area templates name
        # another map's level, so our data gives a few maps areas that aren't theirs: Advance to the Rhine had
        # Korea's and nothing else - its battles were set down 2 km west of the city, where we know no building
        # (tanks started inside houses). None left = the tank picture itself is the battle area (it is in the game).
        views = sorted(mw.MAPS[dst].get("views", []), key=lambda v_: v_["box"][2] - v_["box"][0])
        pic, margin = (views[0]["box"] if views else None), 150

        def on_picture(bx):
            x0_, x1_, z0_, z1_ = min(c[0] for c in bx), max(c[0] for c in bx), min(c[1] for c in bx), max(c[1] for c in bx)
            both = max(0.0, min(x1_, pic[2]) - max(x0_, pic[0])) * max(0.0, min(z1_, pic[3]) - max(z0_, pic[1]))
            return both >= 0.9 * max(1.0, (x1_ - x0_) * (z1_ - z0_))
        if pic and areas_:
            areas_ = [bx for bx in areas_ if on_picture(bx)]
            if not areas_:
                areas_, margin = [[(pic[0], pic[1]), (pic[2], pic[3])]], 0
        corners = [c for bx in areas_ for c in bx]
        b = t.fine.box
        if corners:
            xs, zs = [c[0] for c in corners], [c[1] for c in corners]
            self.box = (max(min(xs) - margin, b[0] + 100), max(min(zs) - margin, b[1] + 100),
                        min(max(xs) + margin, b[2] - 100), min(max(zs) + margin, b[3] - 100))
        else:
            self.box = (b[0] + 100, b[1] + 100, b[2] - 100, b[3] - 100)
        if pic and corners:  # 30 Dec: never beyond the tank picture - past it we know no building, street or lake
            cut = (max(self.box[0], pic[0]), max(self.box[1], pic[1]), min(self.box[2], pic[2]), min(self.box[3], pic[3]))
            if cut[2] - cut[0] > 300 and cut[3] - cut[1] > 300:
                self.box = cut
        cx, cz = (self.box[0] + self.box[2]) / 2, (self.box[1] + self.box[3]) / 2
        if bases:  # both bases dragged on the preview
            got = [self.near(x, z, 60) for x, z in bases]
            for g_, who in zip(got, ("Your", "The enemy")):
                if g_ is None:
                    raise RuntimeError("%s base isn't on flat dry ground - move it on the preview (or press Reset)" % who)
            (self.x0, self.z0), (self.ex, self.ez) = got
            self.finish(n_points, mw.AREAS.get(dst, []))
            return
        if spot is None:  # no spot clicked: the two teams either side of the middle, along the area's long side
            wide = self.box[2] - self.box[0] >= self.box[3] - self.box[1]
            # 30 Dec: on a small map (Advance to the Rhine: 1 km) both teams 150 m in from the edge, not on it
            distance = min(distance, max(300, max(self.box[2] - self.box[0], self.box[3] - self.box[1]) - 300))
            spot = (cx - distance / 2, cz, 0.0) if wide else (cx, cz - distance / 2, math.pi / 2)
        x0, z0, ang = spot
        p = self.near(x0, z0, 1000)
        if p is None:
            raise RuntimeError("No flat dry ground near your spot - click another spot on the Map Writer tab")
        self.x0, self.z0 = x0, z0 = p
        if math.hypot(cx - x0, cz - z0) > 300:
            ang = math.atan2(cz - z0, cx - x0)
        enemy = None
        for f in (1.0, 0.85, 0.7, 0.55, 0.4):  # enemies ahead (towards the middle); closer if the map is small
            for side in (0, 0.25, -0.25, 0.5, -0.5):
                a = ang + side
                enemy = self.near(x0 + math.cos(a) * distance * f, z0 + math.sin(a) * distance * f, 150)
                if enemy:
                    break
            if enemy:
                break
        if enemy is None:
            raise RuntimeError("No room for the enemy team on this map from your spot - try another spot or a shorter distance")
        self.ex, self.ez = enemy
        self.finish(n_points, mw.AREAS.get(dst, []))

    def finish(self, n_points, map_areas):
        self.face = math.atan2(self.ez - self.z0, self.ex - self.x0)
        self.gap = max(1.0, math.hypot(self.ex - self.x0, self.ez - self.z0))
        self._points, self._want = None, (n_points, map_areas)

    @property
    def points(self):  # the default capture points, worked out when first asked for (a few seconds)
        if self._points is None:
            self._points = self.default_points(*self._want)
        return self._points

    def spawn_spots(self, army, n):
        """n respawn spots spread around a side's base (up to 350 m, never more than 30 m towards the enemy,
        30 m apart), in random order - a beaten team no longer respawns into its own wrecks. 30 Dec: the order
        comes from the base's position, so the preview shows the spots the battle gets."""
        sx, sz, tx, tz = (self.x0, self.z0, self.ex, self.ez) if army == 1 else (self.ex, self.ez, self.x0, self.z0)
        d = max(1.0, math.hypot(tx - sx, tz - sz))
        ux, uz = (tx - sx) / d, (tz - sz) / d
        cands = [(sx + r * math.cos(a), sz + r * math.sin(a)) for r in range(40, 351, 25)
                 for a in [2 * math.pi * k / 24 for k in range(24)]]
        cands = [(x, z) for x, z in cands if (x - sx) * ux + (z - sz) * uz <= 30 and self.ok(x, z)]
        random.Random(int(sx) * 100003 + int(sz)).shuffle(cands)
        out = []
        # clear of buildings first (26 Nov); 13 Dec: near the navmesh first; 30 Dec: then on a street, and spots
        # by a wall only to get to 10 (fewer spots than asked for is fine, they are reused)
        for strict in (3, 2, 1, 0):  # see roomy()
            for x, z in cands:
                if len(out) >= (n if strict else min(n, 10)):
                    break
                if self.roomy(x, z, strict) and all(math.hypot(x - p[0], z - p[1]) >= 30 for p in out):
                    out.append((x, z))
                    if not strict:
                        self.loose.append((x, z))
        return out

    def battle_spot(self, army, frac, across):
        """A fighting position: frac of the way from the side's base to the enemy's, across = -0.5 .. 0.5 of the
        front's width (up to 1.2 km), moved to the highest good ground within 80 m."""
        sx, sz, tx, tz = (self.x0, self.z0, self.ex, self.ez) if army == 1 else (self.ex, self.ez, self.x0, self.z0)
        ux, uz = (tx - sx) / self.gap, (tz - sz) / self.gap
        width = min(self.gap * 0.8, 1200.0)
        off = across * width
        cx, cz = sx + ux * self.gap * frac - uz * off, sz + uz * self.gap * frac + ux * off
        cands = [(cx + r * math.cos(a), cz + r * math.sin(a)) for r in (0, 30, 55, 80) for a in
                 [2 * math.pi * k / 8 for k in range(8 if r else 1)]]
        good = [(self.t.height(x, z), x, z) for x, z in cands if self.ok(x, z) and not self.rocky(x, z)]
        clear = [c for c in good if self.clear(c[1], c[2])]  # not right by a wall (26 Nov: tanks stuck in buildings)
        driven = [c for c in clear if self.reachable(c[1], c[2])]  # 13 Dec: by the navmesh, if any is
        if driven or clear or good:
            return max(driven or clear or good)[1:]
        return self.near(cx, cz, 200) or (sx + ux * self.gap * frac, sz + uz * self.gap * frac)

    def aa_spots(self, army, n=3):
        """Where a side's SPAA work from: the n highest open spots within 300 m of their base, never more than
        50 m towards the enemy, at least 80 m apart. They move between them (no SPAA stands still forever)."""
        sx, sz, tx, tz = (self.x0, self.z0, self.ex, self.ez) if army == 1 else (self.ex, self.ez, self.x0, self.z0)
        d = max(1.0, math.hypot(tx - sx, tz - sz))
        ux, uz = (tx - sx) / d, (tz - sz) / d
        cands = []
        for r in range(60, 301, 30):
            for k in range(16):
                a = 2 * math.pi * k / 16
                x, z = sx + r * math.cos(a), sz + r * math.sin(a)
                if (x - sx) * ux + (z - sz) * uz <= 50 and self.point_ok(x, z) and not self.rocky(x, z):
                    cands.append((self.t.height(x, z), x, z))
        out = []
        for h, x, z in sorted(cands, reverse=True):
            if all(math.hypot(x - p[0], z - p[1]) >= 80 for p in out):
                out.append((x, z))
            if len(out) == n:
                break
        if not out:  # nothing open nearby: 100 m behind the base
            out = [self.near(sx - ux * 100, sz - uz * 100, 150) or (sx, sz)]
        return out

    def ok(self, x, z):
        t, bx = self.t, self.box
        h = t.fine.height(x, z)
        return h is not None and h > t.water + 0.5 and t.slope(x, z) < 0.2 and \
            bx[0] < x < bx[2] and bx[1] < z < bx[3] and not self.wet(x, z) and not self.built(x, z)

    @property
    def nav(self):
        """13 Dec: True when the map's navmesh is in our data - then it, not the picture's guess, says where
        the streets are (no building on it) and what is a bridge."""
        rr = road_rasters(self.dst, self.mw)
        return bool(rr and rr[5])

    def _nav_at(self, k, x, z):
        """rr[5][k] (0 reach, 1 on the mesh) at a spot; off the route grid (Rheinland's picture covers less than its
        battle area) nothing is known: reachable, not on the mesh."""
        rr = road_rasters(self.dst, self.mw)
        if not rr or not rr[5]:
            return True
        b, S = rr[1], rr[7]
        i, j = int((x - b[0]) / (b[2] - b[0]) * S), int((b[3] - z) / (b[3] - b[1]) * S)
        if not (0 <= i < S and 0 <= j < S):
            return k == 0
        return rr[5][k][j * S + i] > 0

    def reachable(self, x, z):
        """Within NAV_REACH of the navmesh's main part, or where the mesh isn't dense (open ground AI tanks drive
        on too), or the map has no navmesh in our data."""
        return self._nav_at(0, x, z)

    def on_nav(self, x, z):
        """On the navmesh's main network itself."""
        return self._nav_at(1, x, z)

    def clear(self, x, z, r=10):
        """No building or water within r metres (the map picture's masks). 26 Nov: AI tanks sent to a spot right
        by a wall pushed into the building and got stuck inside it - shells and bombs couldn't reach them.
        13 Dec: built() / wet() know the navmesh (a street, a bridge is clear)."""
        for d in (r / 4, r / 2, r):  # 30 Dec: r / 4 too - a thin wall right by the spot slipped between the rings
            for k in range(8):
                a = math.pi * k / 4
                if self.built(x + d * math.cos(a), z + d * math.sin(a)) or self.wet(x + d * math.cos(a), z + d * math.sin(a)):
                    return False
        return True

    def covered(self, x, z, tx, tz):
        """13 Dec: something solid (a wall, a building, sandbags - 1.5 m+) or trees 3-14 m from (x, z) towards
        (tx, tz) (+-20 deg): a tank there is behind cover from that side. False without the obstacle layer."""
        a = math.atan2(tz - z, tx - x)
        for r in (3, 5, 7, 9, 11, 14):
            for off in (0.0, 0.35, -0.35):
                ob = self.obstacle_at(x + r * math.cos(a + off), z + r * math.sin(a + off))
                if ob and ob[0] and ob[1] >= 1.5:
                    return True
        return False

    def hold_spot(self, x, z, ang, used=()):
        """A holding spot by a capture point, near this direction: good open ground 20-45 m out, clear of buildings,
        8 m from the spots already taken. None if there's none. 8 Dec: first away from trenches and woods.
        13 Dec: first of all behind cover from outside (where attackers come from)."""
        for strict in (2, 1, 0):
            for r in (25, 30, 20, 35, 40, 45):
                for off in (0, 0.26, -0.26, 0.52, -0.52, 0.79, -0.79):
                    hx, hz = x + r * math.cos(ang + off), z + r * math.sin(ang + off)
                    if self.ok(hx, hz) and self.clear(hx, hz) and all(math.hypot(hx - u[0], hz - u[1]) >= 8 for u in used) \
                            and (not strict or self.parkable(hx, hz) and self.reachable(hx, hz)) \
                            and (strict < 2 or self.covered(hx, hz, hx + (hx - x) * 4, hz + (hz - z) * 4)):
                        return hx, hz
        return None

    def parkable(self, x, z):
        """No trench or wall within 8 m, and not woods or rock on the route map (8 Dec)."""
        rr = road_rasters(self.dst, self.mw)
        if rr:
            b, S = rr[1], rr[7]
            i, j = int((x - b[0]) / (b[2] - b[0]) * S), int((b[3] - z) / (b[3] - b[1]) * S)
            if not (0 <= i < S and 0 <= j < S) or rr[6][j * S + i] not in (1, 8):
                return False  # 13 Dec: the picture's own guess (the navmesh says nothing of woods off it)
        if getattr(self, "ditch_px", None) is None:
            return True
        b, (w, h) = self.rock_box, self.rock_wh
        for dx, dz in [(0, 0)] + [(8 * math.cos(k * 0.785), 8 * math.sin(k * 0.785)) for k in range(8)]:
            px, py = int((x + dx - b[0]) / (b[2] - b[0]) * w), int((b[3] - z - dz) / (b[3] - b[1]) * h)
            if 0 <= px < w and 0 <= py < h and self.ditch_px[px, py]:
                return False
        return True

    def patrol_spots(self, x, z, n, rnd):
        """n overwatch spots 60-130 m round a capture point, spread round it, each the highest parkable ground of
        a few tries near its direction (8 Dec: holders patrol round a point instead of sitting on it)."""
        out, a0 = [], rnd.uniform(0, 2 * math.pi)
        for k in range(n):
            ang = a0 + 2 * math.pi * k / n + rnd.uniform(-0.3, 0.3)
            tries = [(x + r * math.cos(ang + o), z + r * math.sin(ang + o)) for r in (rnd.uniform(60, 130), 70, 100, 125)
                     for o in (0, 0.2, -0.2)]
            # 13 Dec: + near the navmesh; behind cover from outside first, then the highest
            good = [(self.covered(px, pz, px + (px - x) * 2, pz + (pz - z) * 2), self.t.height(px, pz), px, pz) for px, pz in tries
                    if self.ok(px, pz) and self.clear(px, pz) and self.parkable(px, pz) and self.reachable(px, pz)]
            good = [g_[1:] for g_ in good if g_[0]] or [g_[1:] for g_ in good] or \
                [(self.t.height(px, pz), px, pz) for px, pz in tries
                 if self.ok(px, pz) and self.clear(px, pz) and self.parkable(px, pz)] or \
                [(self.t.height(px, pz), px, pz) for px, pz in
                 [(x + r * math.cos(ang + o), z + r * math.sin(ang + o)) for r in range(50, 161, 15) for o in (0, 0.25, -0.25, 0.5, -0.5)]
                 if self.ok(px, pz) and self.clear(px, pz)]
            # 9 Dec: ...or without the trench/woods check (Aral Sea point B got none: its holders sat on it 10 min)
            if good:
                out.append(max(good)[1:])
        return out

    def rocky(self, x, z):
        """Bare rock here on the map picture: speckled ground (roads are speckled too, so they don't count)."""
        if not self.rock_px:
            return False
        b, (w, h) = self.rock_box, self.rock_wh
        px, py = int((x - b[0]) / (b[2] - b[0]) * w), int((b[3] - z) / (b[3] - b[1]) * h)
        if not (0 <= px < w and 0 <= py < h):
            return False
        m, m2, rd = (p_[px, py] for p_ in self.rock_px)
        return rd < 60 and m2 * 255 - m * m > 16 * 16

    def point_ok(self, x, z):
        """A capture point: good ground, and its 40 m around mostly free of buildings (AI tanks must get in)."""
        if not self.ok(x, z):
            return False
        ring = [(x + dx, z + dz) for dx in range(-40, 41, 10) for dz in range(-40, 41, 10) if dx * dx + dz * dz <= 1600]
        if not self.reachable(x, z):  # 13 Dec: AI tanks must be able to drive in (they move on the navmesh)
            return False
        return sum(self.built(*q) or self.wet(*q) for q in ring) < 0.2 * len(ring)

    def wet(self, x, z):
        """Lake or river on the map picture (the height data only knows the sea level). 13 Dec: not where the
        navmesh runs (a bridge)."""
        return self.mask_at(0, x, z) and not (self.nav and self.on_nav(x, z))

    def built(self, x, z):
        """A building on the map picture. 13 Dec: not where the navmesh runs (Sweden's light grey streets); in a
        town the mesh covers, anything well off it (a block of houses, a yard behind walls)."""
        if self.nav and self.on_nav(x, z):
            return False
        ob = self.obstacle_at(x, z)  # 13 Dec: the real buildings where the level has objects, else the picture's guess
        solid = ob[0] == 3 if ob and ob[2] else self.mask_at(1, x, z)
        return solid or (self.nav and not self.reachable(x, z))

    def top_near(self, x, z, half):
        """The tallest object (m) within half metres of a spot, or None where the level has no objects round
        here (then only the picture can say). For sight lines: buildings, walls and trees block the view."""
        ob = obstacles(self.dst, self.mw)
        if not ob:
            return None
        cls, top, S, b, some = ob
        cx, cz = (b[2] - b[0]) / S, (b[3] - b[1]) / S
        i0, i1 = int((x - half - b[0]) / cx), int((x + half - b[0]) / cx)
        j0, j1 = int((b[3] - z - half) / cz), int((b[3] - z + half) / cz)
        ic, jc = int((x - b[0]) / cx), int((b[3] - z) / cz)
        if not (0 <= ic < S and 0 <= jc < S) or not some[jc * S + ic]:
            return None
        return max((top[j * S + i] for j in range(max(0, j0), min(S, j1 + 1)) for i in range(max(0, i0), min(S, i1 + 1))),
                   default=0)

    def obstacle_at(self, x, z):
        """(cls, top m, populated) of the obstacle layer at a spot (see obstacles()), or None outside it /
        without one. populated: the level places objects round here at all."""
        ob = obstacles(self.dst, self.mw)
        if not ob:
            return None
        cls, top, S, b, some = ob
        i, j = int((x - b[0]) / (b[2] - b[0]) * S), int((b[3] - z) / (b[3] - b[1]) * S)
        if not (0 <= i < S and 0 <= j < S):
            return None
        return cls[j * S + i], top[j * S + i], some[j * S + i]

    def mask_at(self, k, x, z):
        if not self.water_px:
            return False
        img, b = self.water_px[k], self.water_px[2]
        W, H = img.size
        i, j = int((x - b[0]) / (b[2] - b[0]) * W), int((b[3] - z) / (b[3] - b[1]) * H)
        return 0 <= i < W and 0 <= j < H and img.getpixel((i, j)) > 0

    def crosses_water(self, a, b):
        """Does the straight line a -> b run through water for more than ~30 m?"""
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(d / 15))
        return sum(self.wet(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n + 1)) >= 3

    def roomy(self, x, z, strict):
        """30 Dec, for start and respawn spots - strict 3: clear of walls and water (10 m) and reachable, 2: clear,
        1: on a street (the navmesh) with 5 m clear - where the game itself starts tanks in a town, 0: anything."""
        if strict >= 2:
            return self.clear(x, z) and (strict < 3 or self.reachable(x, z))
        return strict < 1 or (self.nav and self.on_nav(x, z) and self.clear(x, z, 5))

    def near(self, x, z, r, strict=0):
        """The nearest good spot within r metres (rings of 10 m); strict: see roomy()."""
        for d in range(0, int(r) + 1, 10):
            for k in range(max(1, d // 5)):
                a = 2 * math.pi * k / max(1, d // 5)
                px, pz = x + d * math.cos(a), z + d * math.sin(a)
                if self.ok(px, pz) and self.roomy(px, pz, strict):
                    return px, pz
        return None

    def ground(self, x, z):
        return self.t.safe_ground(x, z) or 0.0

    def along(self, x, z):
        """(fraction of the way from your base to theirs, sideways metres) of a point."""
        dx, dz = x - self.x0, z - self.z0
        c, s = math.cos(self.face), math.sin(self.face)
        return (dx * c + dz * s) / self.gap, -dx * s + dz * c

    def default_points(self, n, map_areas):
        """Capture points spread across the battle area, so taking them is a drive (21 Nov): one in the middle, the
        others out on the flanks (up to ~40 % of the bases' distance sideways), each about as far a drive from both
        bases (within 12 %, by the routes - round lakes, through towns), on good ground; the map's own capture points
        where they fit. Lettered left to right. Falls back to the old placement (the map's points / a line across the
        middle) when the map has no picture."""
        if n <= 0:
            return []
        try:
            got = self.spread_points(n, map_areas)
            if len(got) == n:
                return got
        except Exception:
            pass
        return self.middle_points(n, map_areas)

    def spread_points(self, n, map_areas):
        fa, fb = drive_field(self.dst, self.mw, (self.x0, self.z0)), drive_field(self.dst, self.mw, (self.ex, self.ez))
        if not fa or not fb:
            return []
        real = [tuple(a["c"]) for a in map_areas if a.get("cat") == "capture"]
        c, s_ = math.cos(self.face), math.sin(self.face)
        step = max(30.0, self.gap / 25.0)
        cands = []  # (x, z, sideways, along, unfairness, the map's own point?)
        grid = [(self.x0 + c * t * self.gap - s_ * w, self.z0 + s_ * t * self.gap + c * w, False)
                for t in [0.3 + 0.05 * k for k in range(9)] for w in [step * k for k in range(-int(0.55 * self.gap / step), int(0.55 * self.gap / step) + 1)]]
        for x, z, mine in grid + [(p[0], p[1], True) for p in real]:
            t, w = self.along(x, z)
            if not (0.25 <= t <= 0.75 and abs(w) <= 0.6 * self.gap) or not self.point_ok(x, z):
                continue
            da, db = field_at(fa, x, z), field_at(fb, x, z)
            if da >= 1e17 or db >= 1e17:
                continue
            cands.append((x, z, w, t, abs(da - db) / max(1.0, da + db), mine))
        out = []
        for spread, fair in ((0.4, 0.12), (0.4, 0.2), (0.25, 0.2)):  # narrower only if the map has no fair flanks
            side = min(spread * self.gap, 450.0)
            targets = [0.0] if n == 1 else [side * (2.0 * k / (n - 1) - 1) for k in range(n)]
            targets.sort(key=abs)  # the middle one first, then the flanks
            out = []
            for tw in targets:
                best = None
                for x, z, w, t, u, mine in cands:
                    if u > fair or any(math.hypot(x - q[0], z - q[1]) < max(200.0, 0.2 * self.gap) for q in out):
                        continue
                    score = abs(w - tw) + 0.5 * abs(t - 0.5) * self.gap + 400 * u - (80 if mine else 0)
                    if best is None or score < best[0]:
                        best = (score, x, z)
                if best:
                    out.append(best[1:])
            if len(out) == n:
                break
        return sorted(out, key=lambda p: -self.along(*p)[1])

    def middle_points(self, n, map_areas):
        """The old placement: the map's own capture points nearest the middle, else a line across it."""
        mx, mz = (self.x0 + self.ex) / 2, (self.z0 + self.ez) / 2
        real = [tuple(a["c"]) for a in map_areas if a.get("cat") == "capture"]
        real = [p for p in real if 0.25 <= self.along(*p)[0] <= 0.75 and abs(self.along(*p)[1]) < self.gap * 0.6
                and self.point_ok(*p)]
        # nearest the middle first; one that's across water from a base last (Poland, 21 Nov: a point behind the lake)
        wet = lambda p: any(self.crosses_water(b_, p) for b_ in ((self.x0, self.z0), (self.ex, self.ez)))
        real = sorted(real, key=lambda p: (wet(p), math.hypot(p[0] - mx, p[1] - mz)))
        pts = []
        for p in real:
            if all(math.hypot(p[0] - q[0], p[1] - q[1]) > 120 for q in pts):
                pts.append(p)
        pts = pts[:n]
        step = min(300.0, self.gap * 0.4)
        k = 0
        while len(pts) < n and k < 4 * n + 8:  # fill up across the middle: 0, +1, -1, +2, -2 ... steps sideways
            off = (k + 1) // 2 * step * (1 if k % 2 else -1)
            q = self.near(mx - math.sin(self.face) * off, mz + math.cos(self.face) * off, 100)
            if q and self.point_ok(*q) and all(math.hypot(q[0] - p[0], q[1] - p[1]) > 120 for p in pts):
                pts.append(q)
            k += 1
        return sorted(pts, key=lambda p: -self.along(*p)[1])

    def start_spots(self, sx, sz, n, head, you):
        """Start spots in 1-4 groups 130 m apart across the base line (yours in the middle group), like a real
        match - one block of 19 left through one road in single file (17 Nov recordings). One block as before
        if the ground there doesn't allow it."""
        k = 1 if n <= 4 else 2 if n <= 8 else 3 if n <= 14 else 4
        while k > 1:
            offs = [130 * (j - (k - 1) / 2) for j in range(k)]
            offs.sort(key=abs)  # the base spot first: you start there
            per = [len(range(j, n, k)) for j in range(k)]
            try:
                spots = []
                for j, off in enumerate(offs):
                    c = self.near(sx - math.sin(head) * off, sz + math.cos(head) * off, 60)
                    if not c:
                        raise RuntimeError("no ground")
                    spots.append(self.slots(c[0], c[1], per[j], head, you and j == 0, [q for s_ in spots for q in s_]))
                return [spots[i % k][i // k] + (i % k,) for i in range(n)]  # slot i -> group i mod k
            except RuntimeError:
                k -= 1
        return [p_ + (0,) for p_ in self.slots(sx, sz, n, head, you)]

    def spawn_plan(self, n_blue, n_red):
        """30 Dec: {army: (start spots [(x, z, group)], respawn spots [(x, z)])} for n AI tanks a side - one
        place for the battle and the preview's dots. self.loose = the spots that had to be taken by a wall."""
        key = (n_blue, n_red)
        if getattr(self, "_plan_key", None) != key:
            self.loose, plan = [], {}
            for army, n, (sx, sz, head) in ((1, n_blue, (self.x0, self.z0, self.face)),
                                            (2, n_red, (self.ex, self.ez, self.face + math.pi))):
                plan[army] = (self.start_spots(sx, sz, n, head, army == 1), self.spawn_spots(army, max(10, 2 * n)))
            self._plan, self._plan_key = plan, key
        return self._plan

    def slots(self, sx, sz, n, heading, first_taken, taken=None):
        """Rows of 8 across the heading, 20 m apart, rows 25 m back; each moved to good ground nearby.
        30 Dec: spots clear of walls and reachable first (further rows back before a spot by a wall), then on a
        street, by a wall only if the team doesn't fit (noted in self.loose) - before, only the spot's centre was
        checked and tanks started in walls. taken: the other start groups' spots (14 m from those too)."""
        out, used = [], (taken if taken is not None else []) + ([(sx, sz)] if first_taken else [])
        for strict in (3, 2, 1, 0):
            for i in range(1 if first_taken else 0, n * 3 + 8):
                if len(out) == n:
                    break
                row, col = divmod(i, 8)
                off = (col + 1) // 2 * 20 * (1 if col % 2 else -1)
                x = sx - math.cos(heading) * 25 * row - math.sin(heading) * off
                z = sz - math.sin(heading) * 25 * row + math.cos(heading) * off
                q = self.near(x, z, 50, strict)
                if q and all(math.hypot(q[0] - u[0], q[1] - u[1]) >= 14 for u in used):
                    out.append(q); used.append(q)
                    if strict < 1:
                        self.loose.append(q)
        if len(out) < n:
            raise RuntimeError("Not enough flat ground for %d tanks there - try another spot or smaller teams" % n)
        return out


WEAR_STEP = 3  # route wear per tank, see route()
COVER = 6  # route cost added per step on ground the enemy sees well (a road costs 1, open ground 1.5-8)


def cover_wear(dst, mw, lay, wear, threats, pts, keep=None):
    """AI plan phase 2, step 2: each team's route wear starts with the ground its enemy sees well (a killing
    zone), so routes keep to cover - a factory, the back of a ridge - and cross open ground only where there's no
    other way (the styles' detour limits still apply). threats: {army: where the other side will be};
    pts: what the analysis must cover. Returns {army: threat count}."""
    import sightlines as sl_
    rr = road_rasters(dst, mw)
    if not rr:
        return {}
    sight, box, S, C = sl_.Sight(lay, pts, dst=dst, mw=mw), rr[1], rr[7], sl_.CELL
    mx, mz = box[2] - box[0], box[3] - box[1]
    out = {}
    if keep is not None:  # 9 Dec: kept for the adaptive AI's cover spots - {"sight": Sight, army: {cell: enemies seeing it}}
        keep["sight"] = sight
    for army, th in threats.items():
        th = th[::max(1, len(th) // 60 + (len(th) % 60 > 0))]  # at most ~60, spread over the list
        out[army] = len(th)
        if not th:
            continue
        w = wear[army]
        cnt = sight.exposure(th)
        if keep is not None:
            keep[army] = cnt
        for cell, c in cnt.items():
            f = c / float(len(th))
            if f < 0.15:
                continue
            add = int(COVER * min(1.0, f / 0.5))
            j, i = divmod(cell, sight.nx)
            xa, za = sight.x0 + i * C, sight.z0 + j * C
            u0, u1 = int((xa - box[0]) / mx * S), int((xa + C - box[0]) / mx * S)
            v0, v1 = int((box[3] - za - C) / mz * S), int((box[3] - za) / mz * S)
            for v in range(max(0, v0), min(S - 1, v1) + 1):
                for u in range(max(0, u0), min(S - 1, u1) + 1):
                    if w[v * S + u] < add:
                        w[v * S + u] = add
    return out


def sight_picture(dst, mw, lay, path, spawn_of, planned, zone_xy, blue, red, x0, z0, ex, ez):
    """Each side's view of the other: exposure from the enemy's threat points, hull-down spots on its own
    half. Writes <path>_blue.png and <path>_red.png; returns the timings."""
    import time
    import sightlines as sl_
    t0 = time.time()
    every_pt = [p for rs in planned.values() for r_ in rs for p in r_] + list(spawn_of.values()) + zone_xy
    sight = sl_.Sight(lay, every_pt, dst=dst, mw=mw)
    out = {"grid": time.time() - t0}
    for army, mine, theirs in ((1, blue, red), (2, red, blue)):
        t1 = time.time()
        threats = sorted({spawn_of[n] for n in theirs if n in spawn_of}) + list(zone_xy)
        for r_ in planned.get(3 - army, []):  # along their routes, every ~150 m
            threats += r_[::max(1, len(r_) // max(1, int(sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(r_, r_[1:])) / 150)))]
        threats = threats[:90]
        exp = sight.exposure(threats)
        lo, hi = (0.1, 0.6) if army == 1 else (0.4, 0.9)
        wide = max(600.0, 0.6 * lay.gap)  # the battle corridor: no spots far out on a flank
        spots = sight.hull_down(threats, lambda x, z: lo <= lay.along(x, z)[0] <= hi and abs(lay.along(x, z)[1]) <= wide)
        col = (60, 140, 255) if army == 1 else (255, 70, 70)
        sl_.picture(dst, mw, sight, {"exposure": exp, "threat_count": len(threats), "threats": threats,
                                     "spots": [(s_, (60, 220, 90)) for s_ in spots],
                                     "routes": [(r_, col) for r_ in planned.get(army, [])],
                                     "marks": [((x0, z0), (60, 140, 255)), ((ex, ez), (255, 70, 70))], "zones": zone_xy},
                    "%s_%s.png" % (path, "blue" if army == 1 else "red"))
        out["blue" if army == 1 else "red"] = (time.time() - t1, len(threats), len(spots))
    return out


# ---------------------------------------------------------------- build
RING = 8  # holding spots around each capture zone

def build_battle(wt, dst, spot, cfg, mw, points=None, bases=None):
    """Write the battle mission. mw = the map_writer module; points / bases = moved on the preview."""
    src = os.path.join(wt, "UserMissions", "Ask3lad", GROUND_MISSION)
    if not os.path.isfile(src):
        raise RuntimeError("Can't find %s.\nIn Ask3lad Test Drive, Apply the Ground mission once." % GROUND_MISSION)
    text = open(src, encoding="utf-8", errors="replace").read()
    rnd = random.Random()
    me_id = mw.player_vehicle(wt, "ask3lad_ground_player")
    era = era_for(cfg, TANKS.get(me_id), me_id)
    label, mine, theirs = era[0], cfg.get("my_nations") or era[1], cfg.get("enemy_nations") or era[2]
    mix = {"td": cfg["td"], "spaa": cfg["spaa"]}
    allies = pick_team(mine, cfg["allies"] - 1, mix, era, rnd)
    enemies = pick_team(theirs, cfg["enemies"], mix, era, rnd)
    capture = cfg["mode"] == 1
    lay = Layout(dst, spot, cfg["distance"], cfg["points"] if capture else 0, mw, bases)
    pts = list(points or lay.points)[:cfg["points"]] if capture else []
    bad = [LETTERS[i] for i, p in enumerate(pts) if not lay.point_ok(*p)]
    if bad:
        raise RuntimeError("Point %s isn't on open, flat, dry ground (water, a slope or a town block) - move it on the "
                           "preview (or press Reset)" % ", ".join(bad))
    if capture and not pts:
        raise RuntimeError("No room for capture points between the teams - try another spot or a longer distance")
    skill = SKILLS[cfg["skill"]][1]
    x0, z0, ex, ez, face = lay.x0, lay.z0, lay.ex, lay.ez, lay.face
    back, g = face + math.pi, lay.ground

    # every AI slot has a lineup: its first tank is on the field, the others wait (delayed) at its start spot
    n_line = max(1, int(cfg.get("lineup", 4)))
    units, areas = [], []
    slots_ = {1: [], 2: []}  # army -> [[unit names of one slot's lineup]]
    cls_of, respawn_at, spawn_of, where = {}, {}, {}, {}
    # lineups; with fair match on, the enemy's first slot mirrors your tank and every other enemy slot gets
    # a counterpart on your team, vehicle for vehicle (same role and kind of weapon, close BR)
    hy = era[4] if len(era) > 4 else None  # Historical: your tank's year
    lines = {2: [lineup(f, n_line, rnd, hy) for f in enemies]}
    fair = cfg.get("fair", True)
    if fair and me_id in TANKS and lines[2]:
        c = counterpart(me_id, theirs, rnd, hy)
        if c:
            lines[2][0] = lineup(c, n_line, rnd, hy)
    lines[1] = []
    for i, f in enumerate(allies):
        src = lines[2][i + 1] if fair and i + 1 < len(lines[2]) else None
        mirror = [counterpart(e, mine, rnd, hy) for e in src] if src else None
        lines[1].append(mirror if mirror and all(mirror) else lineup(f, n_line, rnd, hy))
    group_of = {}  # tank -> (army, its start group)

    plan = lay.spawn_plan(len(allies), len(enemies))  # 30 Dec: the same spots the preview shows
    for army, team_, (sx, sz, head) in ((1, allies, (x0, z0, face)), (2, enemies, (ex, ez, back))):
        side = "Blue" if army == 1 else "Red"
        for i, ((x, z, grp), first) in enumerate(zip(plan[army][0], team_)):
            slot = "%s_%02d" % (side, i + 1)
            names = []
            for k, cls in enumerate(lines[army][i]):
                names.append("%s_%d" % (slot, k + 1))
                group_of[names[-1]] = (army, grp)
                cls_of[names[-1]] = cls
                spawn_of[names[-1]] = (x, z)
                units.append(tank(names[-1], cls, army, x, g(x, z), z, head, skill, delayed=k > 0))
            slots_[army].append(names)
            areas.append(area("MW_Spawn_" + slot, x, g(x, z), z, head))
            where["MW_Spawn_" + slot] = (x, z)
        # respawn spots: the k-th replacement of slot i uses spot (i + 7k) - spread out, different each time
        spots = plan[army][1]
        for j, (x, z) in enumerate(spots):
            areas.append(area("MW_Respawn_%s_%02d" % (side, j + 1), x, g(x, z), z, head))
            where["MW_Respawn_%s_%02d" % (side, j + 1)] = (x, z)
        for i, names in enumerate(slots_[army]):
            for k, n in enumerate(names):
                respawn_at[n] = ("MW_Respawn_%s_%02d" % (side, (i + 7 * k) % len(spots) + 1)) if spots \
                    else "MW_Spawn_%s_%02d" % (side, i + 1)
    blue = [n for sl in slots_[1] for n in sl]
    red = [n for sl in slots_[2] for n in sl]
    areas.append(area("MW_Blue_Base", x0, g(x0, z0), z0, face))
    areas.append(area("MW_Red_Base", ex, g(ex, ez), ez, back))
    spaa = {n for n in blue + red if anti_air(cls_of[n])}
    # 15 Dec (Dani: the EBRC Jaguar and Centauros "drive in circles most of the time"; his recording: wheeled
    # vehicles circled 23 % of their time, tracked ones under 1 %). A wheeled vehicle can't turn on the spot, so it
    # orbits a spot it has to reach within 10-15 m. From here on every drive order gives the wheeled ones at
    # least WHEEL_ARRIVE m to count as there.
    wheeled = {n for n in blue + red if TANKS.get(cls_of[n], {}).get("wheeled")}
    move_ = globals()["move"]
    # 15 Dec, later (Dani: "they still drive in circles ... They should use their mobility to their advantage, and
    # try to make their own routes for scouting, and weeding out easy targets"): his second recording showed the
    # circles at route waypoints, 23 m wide - a wheeled AI vehicle that has arrived never stands, it orbits. So the
    # wheeled ones that aren't SPAA are SCOUTS: no waiting (no holding or patrol
    # orders at a point, no deathmatch push steps); after their first route they drive from one far spot to the
    # next for the whole battle - the enemy's ways in, both flanks, the capture points (MW_ScoutGo_ below).
    scouts = {n for n in wheeled if n not in spaa} if cfg.get("scout_ai", True) else set()

    def move(objects, target, arrive=30, how="navmesh"):
        if how != "navmesh" or arrive >= WHEEL_ARRIVE or not any(o in wheeled for o in objects):
            return move_(objects, target, arrive, how)
        return move_([o for o in objects if o not in wheeled], target, arrive, how) + \
            move_([o for o in objects if o in wheeled], target, WHEEL_ARRIVE, how)
    zones, patrol = [], {}
    # 9 Dec, point-phase reactions (see MW_PtDodge_): a circle round each point (where its tanks are, holders and
    # goers), radius below half the closest two points' distance so a tank is in one circle only
    near_r = min([300.0] + [0.45 * math.hypot(a[0] - b[0], a[1] - b[1]) for i_, a in enumerate(pts) for b in pts[i_ + 1:]])
    fall_at = {}  # (army, zone) -> its fall-back spot: ~150 m from the point towards that side's base

    def fall_spot(x, z, bx, bz):
        d = math.hypot(bx - x, bz - z) or 1.0
        ux, uz = (bx - x) / d, (bz - z) / d
        for r_ in (150, 120, 180, 100, 210):
            for sd in (0, 30, -30, 60, -60):
                cx, cz = x + ux * r_ - uz * sd, z + uz * r_ + ux * sd
                if lay.ok(cx, cz) and lay.clear(cx, cz) and lay.parkable(cx, cz):
                    return cx, cz
        return None
    for i, (x, z) in enumerate(pts):
        zones.append("MW_Point_" + LETTERS[i])
        areas.append(area(zones[-1], x, g(x, z), z, face, "Cylinder", 50.0, 40.0))  # roomy: AI tanks stop near, not on, it
        where[zones[-1]] = (x, z)
        used = []
        for j in range(RING):  # holding spots ~25 m out: sent to the centre, tanks stacked on it (17 Nov recordings).
            # 26 Nov: a fixed ring put spots against buildings - tanks pushed in and got stuck inside, unkillable:
            # now each spot is searched (open, flat, dry, 10 m clear of buildings), near its direction
            ang = 2 * math.pi * j / RING
            rx, rz = lay.hold_spot(x, z, ang, used) or lay.hold_spot(x, z, ang) or (x + 8 * math.cos(ang), z + 8 * math.sin(ang))
            used.append((rx, rz))
            areas.append(area("%s_S%d" % (zones[-1], j), rx, g(rx, rz), rz, face))
            where["%s_S%d" % (zones[-1], j)] = (rx, rz)
        patrol[zones[-1]] = []
        for j, (px, pz) in enumerate(lay.patrol_spots(x, z, 6, rnd)):  # 8 Dec: round the point, see MW_Patrol_
            patrol[zones[-1]].append("%s_P%d" % (zones[-1], j))
            areas.append(area(patrol[zones[-1]][-1], px, g(px, pz), pz, face))
            where[patrol[zones[-1]][-1]] = (px, pz)
        if capture:
            areas.append(area("MW_Near_" + LETTERS[i], x, g(x, z), z, face, "Cylinder", near_r, 200.0))
            for army, (bx, bz) in ((1, (x0, z0)), (2, (ex, ez))):
                fs = fall_spot(x, z, bx, bz) or min((where[a_] for a_ in patrol[zones[-1]]), default=None,
                                                    key=lambda q: math.hypot(q[0] - bx, q[1] - bz))  # dense town: its patrol
                # spot nearest that side's base
                if fs:
                    fall_at[(army, zones[-1])] = "%s_F%d" % (zones[-1], army)
                    areas.append(area(fall_at[(army, zones[-1])], fs[0], g(*fs), fs[1], face))
                    where[fall_at[(army, zones[-1])]] = fs
    # deathmatch: fighting positions in lanes across the field - each side's own half first (42 % of the way),
    # then past the middle (60 %), then deep (78 %); see MW_Advance_ below
    # Every tank gets its own random spot per phase (anywhere across the front, the depth +-6 %), so routes and
    # positions differ every match and tanks don't bunch up on a few shared spots.
    pos = {}
    if not capture:
        for army, side in ((1, "Blue"), (2, "Red")):
            main_slots = [sl for sl in slots_[army] if sl[0] not in spaa]
            for phase, frac in (("Hold", 0.42), ("Push", 0.6), ("Deep", 0.78)):
                for i in range(len(main_slots)):
                    x, z = lay.battle_spot(army, frac + rnd.uniform(-0.06, 0.06), rnd.uniform(-0.5, 0.5))
                    pos[(army, phase, i)] = "MW_%s_%s_%02d" % (side, phase, i + 1)
                    areas.append(area(pos[(army, phase, i)], x, g(x, z), z, face if army == 1 else back))
                    where[pos[(army, phase, i)]] = (x, z)
    aa = {}  # SPAA: a few high, open spots near their own base, moving between them
    for army, name in ((1, "MW_Blue_AA"), (2, "MW_Red_AA")):
        aa[army] = []
        for i, (x, z) in enumerate(lay.aa_spots(army)):
            aa[army].append("%s_%d" % (name, i + 1))
            areas.append(area(aa[army][-1], x, g(x, z), z, face if army == 1 else back))
            where[aa[army][-1]] = (x, z)

    # where each tank goes once it is on the field: its Hold position (deathmatch) or its capture point
    groups, home = {}, {}  # (army, zone index) -> tanks; tank -> the area it drives to after spawning
    stays, spot_of = {}, {}  # spot_of: tank -> its holding spot number on every zone's ring (blue / red apart)
    rally = {}  # 9 Dec: army -> its rally spot, ~1/3 of the way from its base to the points' centre (hit far from
    # every point: fall back there; the push / patrol clocks send it on again within 30-75 s)
    if capture and pts:
        cx_, cz_ = sum(p_[0] for p_ in pts) / len(pts), sum(p_[1] for p_ in pts) / len(pts)
        for army, (bx, bz) in ((1, (x0, z0)), (2, (ex, ez))):
            for f_ in (0.33, 0.28, 0.38, 0.23, 0.43):
                rx_, rz_ = bx + (cx_ - bx) * f_, bz + (cz_ - bz) * f_
                ok_ = next(((rx_ + dx, rz_ + dz) for dx, dz in ((0, 0), (30, 0), (-30, 0), (0, 30), (0, -30))
                            if lay.ok(rx_ + dx, rz_ + dz) and lay.clear(rx_ + dx, rz_ + dz) and lay.parkable(rx_ + dx, rz_ + dz)), None)
                if ok_:
                    rally[army] = "MW_Rally_%d" % army
                    areas.append(area(rally[army], ok_[0], g(*ok_), ok_[1], face))
                    where[rally[army]] = ok_
                    break
    spot = lambda n, zone: "%s_S%d" % (zone, spot_of[n])
    spread = lambda names, zone: "".join(move([n_], spot(n_, zone), 10) for n_ in names)
    for army in (1, 2):
        lines = [sl for sl in slots_[army] if sl[0] not in spaa]
        for i, sl in enumerate(lines):
            for n in sl:
                if capture:
                    groups.setdefault((army, i % len(zones)), []).append(n)
                    stays[n] = (i // len(zones)) % 2 == 1  # every other slot of a point's group holds it
                    spot_of[n] = (i + (RING // 2) * (army - 1)) % RING
                    home[n] = spot(n, zones[i % len(zones)])
                else:
                    home[n] = pos[(army, "Hold", i)]
        for sl in slots_[army]:
            for n in sl:
                if n in spaa:
                    home[n] = aa[army][0]
    arrive = lambda n: 15 if n in spaa else (10 if capture else 30)

    # ---- the way there: AI tanks take the roads. Driving straight at the goal they dropped a road at its first
    # bend, because the game's navmesh only picks the streets right in front of them. Each slot's first tank now
    # follows a route over the map's roads and valleys, cut into up to two waypoints; a chain of triggers hands it
    # on from one waypoint to the next - one move order per tank at a time, as a shared order makes a group that
    # waits for its slowest member. Later orders (push, zone hopping) stop the chain, see road_off below.
    road_trig, road_go, road_on, slot_sq = [], [], {}, ""
    first_way = {}  # 16 Dec: slot's first tank -> (its first route's waypoint areas, their spots), see hop_go
    # the kick (tested 12 Nov: "teleport" moves a living AI tank): a tank that hasn't reached its next waypoint in
    # time is stuck - in a rock, behind a wreck, in a queue - and is put on that waypoint, from where it drives on.
    # One counter per route: +1 per waypoint reached, +100 when a later order takes the route over (no more kicks).
    leg_vars, road_vars, planned = [], {}, {}  # leg_vars: (name, start value)
    road_back = {}  # tank -> its routes' 'back on the road' triggers (see MW_Back below)
    grid_n = road_grid(dst, mw)
    wear = {1: noise_wear(rnd, grid_n), 2: noise_wear(rnd, grid_n)}  # per team: each tank takes its own branch; 8 Dec: on a random price
    fav = {1: rnd.choice((1, -1)), 2: rnd.choice((1, -1))}  # each team's favourite flank this battle
    tac = {}  # slot's first tank -> its fireteam's tactic
    for a_ in (1, 2):
        tac.update(team_plan(rnd, [sl[0] for sl in slots_[a_]], fav[a_]))
    routed = {1: 0, 2: 0}
    expo = {}  # 9 Dec: what each side's enemy sees (cover_wear) - for the adaptive AI's cover spots
    react_cov, react_fall, ai_vars = {}, {}, [("MW_Log_" + f[0], 0) for f in LOG_FAMILIES]  # 9 Dec: + breadcrumb vars
    react_push = {}  # 9 Dec: slot -> its point-phase push-on triggers (MW_PtPush_)
    any_fall, any_push = {}, {}  # 9 Dec: slot -> its far-from-every-point reactions (MW_AnyFall_ / MW_AnyPush_)
    approach = {}  # 9 Dec: army -> the middle waypoints of its first routes (where it comes through) - for the sweep  # slot -> its cover / fall-back triggers; adaptive AI's variables

    def side_spot(army, p, q, avoid):
        """A spot 45-85 m to the side of q (coming from p): drivable, clear, parkable, not over water, 90 m clear of
        'avoid' (the next waypoint: inside its 80 m circle the tank counts as there and drives on), the one the enemy
        sees least (ties random). None if there's none. 9 Dec: adaptive AI cover / swing round."""
        d_ = math.hypot(q[0] - p[0], q[1] - p[1]) or 1.0
        ux_, uz_ = (q[0] - p[0]) / d_, (q[1] - p[1]) / d_
        sight_, seen_ = expo.get("sight"), expo.get(army) or {}
        best = None
        for sd in (1, -1):
            for r_ in (45, 65, 85):
                for bk in (0, 25, 50):
                    cx, cz = q[0] - uz_ * sd * r_ - ux_ * bk, q[1] + ux_ * sd * r_ - uz_ * bk
                    if math.hypot(cx - avoid[0], cz - avoid[1]) < 90 or not (lay.ok(cx, cz) and lay.clear(cx, cz) and lay.parkable(cx, cz)) or lay.crosses_water(q, (cx, cz)):
                        continue
                    sc = (seen_.get(sight_.cell(cx, cz), 0) if sight_ else 0) + rnd.random() * 0.9
                    if best is None or sc < best[0]:
                        best = (sc, cx, cz)
        return best and best[1:]

    if cfg.get("cover", True):  # routes keep out of the enemy's sight where they can (AI plan phase 2, step 2)
        try:
            lead = {a_: [sl[0] for sl in slots_[a_] if sl[0] not in spaa and sl[0] in spawn_of] for a_ in (1, 2)}
            seen = {}
            for a_ in (1, 2):  # where each side will be: its start spots, its goals, the straight way between
                th = []
                for n in lead[a_]:
                    s_, e_ = spawn_of[n], where.get(home.get(n))
                    th.append(s_)
                    if e_:
                        k_ = max(1, int(math.hypot(e_[0] - s_[0], e_[1] - s_[1]) / 250))
                        th += [(s_[0] + (e_[0] - s_[0]) * q / k_, s_[1] + (e_[1] - s_[1]) * q / k_) for q in range(1, k_ + 1)]
                seen[3 - a_] = sorted({(round(x_ / 60) * 60.0, round(z_ / 60) * 60.0) for x_, z_ in th})
            cover_wear(dst, mw, lay, wear, seen, [p_ for v_ in seen.values() for p_ in v_], expo)
        except Exception:  # the analysis is an extra: a battle never fails over it
            pass

    def chain(army, names, who, a, goal, tag, radius, live):
        """A road route from a to the area 'goal' for these tanks (one on the field at a time), as up to four
        waypoints handed on by triggers watching 'who'. Returns the orders that start it, None = drive direct.
        live: its first trigger is on from the start; else the starting orders switch it on."""
        routed[army] += 1
        tc = tac.get(names[0]) or plan_tactic(rnd, fav[army])  # 8 Dec: the slot's tactic (style, detours, pauses)
        r = tactic_route(dst, mw, lay, a, where[goal], wear[army], tc)
        if r:
            planned.setdefault(army, []).append(r[0])  # for the sightline picture (cfg sight_png)
        # no road worth it / far round -> drive direct. 16 Dec: not when straight on is through water (a long way
        # round a river is still the way)
        if not r or (not r[4] and water_m(dst, mw, a, where[goal]) < 12 and ((r[1] < 0.15 and r[2] < 1.15) or r[2] > 2.5)):
            return None
        length = r[2] * math.hypot(where[goal][0] - a[0], where[goal][1] - a[1])
        wps = route_waypoints(r[0], keep=max(3, min(7, int(length / 200))), apart=90.0, road=r[3])  # short legs
        if not wps:
            return None
        wps, tight = dry_waypoints(dst, mw, r[0], wps)  # 15 Dec: no leg straight through a lake
        ways = ["MW_Way%s_%s_%d" % (tag, names[0], k + 1) for k in range(len(wps))]  # the areas to drive to
        trigs = ["MW_Road%s_%s_%d" % (tag, names[0], k + 1) for k in range(len(wps))]  # the triggers handing on
        for n in names:
            road_on.setdefault(n, []).extend(trigs)
        for nm, (wx, wz) in zip(ways, wps):
            # wide: next leg before it brakes (15 Dec: half as wide where the waypoint keeps the tank off water)
            areas.append(area(nm, wx, g(wx, wz), wz, face, "Cylinder", 40.0 if (wx, wz) in tight else 80.0, 60.0))
            where[nm] = (wx, wz)
        if not tag:
            first_way[names[0]] = (ways, wps)
        # 9 Dec (adaptive AI): a side spot per leg, out of the enemy's sight where possible - cover when shot
        # at by someone it can't see, and the way round when it's stuck on that leg
        covs = []
        for k, wp in enumerate(wps):
            fr = a if k == 0 else wps[k - 1]
            sp = side_spot(army, fr, ((fr[0] + wp[0]) / 2, (fr[1] + wp[1]) / 2), wp)  # beside the leg's middle
            covs.append(sp and "MW_Cov%s_%s_%d" % (tag, names[0], k + 1))
            if sp:
                areas.append(area(covs[-1], sp[0], g(*sp), sp[1], face, "Cylinder", 20.0, 60.0))
        if not tag:
            approach.setdefault(army, []).extend(ways[len(ways) // 3:max(len(ways) // 3 + 1, 2 * len(ways) // 3)])
        svar = "MW_S_" + names[0]  # stuck: 1 = back up and retry, 2 = swing round through the side spot
        var = "MW_Leg%s_%s" % (tag, names[0])
        leg_vars.append((var, 0 if live else -1))  # a later route counts from -1: its start makes it 0
        for n in names:
            road_vars.setdefault(n, []).append(var)
        arms = ["MW_KickIn%s_%s_%d" % (tag, names[0], k + 1) for k in range(len(wps))]  # start a leg's clock
        nudges = ["MW_Nudge%s_%s_%d" % (tag, names[0], k + 1) for k in range(len(wps))]  # time's up: back up, retry
        kicks = ["MW_Kick%s_%s_%d" % (tag, names[0], k + 1) for k in range(len(wps))]  # time's up: there yet?
        backs = ["MW_Back%s_%s_%d" % (tag, names[0], k + 1) for k in range(len(wps) + 1)]  # after a fight: drive on
        alive = killed(who).replace("isKilled", "isAlive")
        for k in range(len(wps)):  # 9 Dec: the reactions picked live by MW_Pick_ (see MW_Judge_)
            here = tickets_at(var, "equal", k) + alive
            if covs[k]:
                nm = "MW_Dodge%s_%s_%d" % (tag, names[0], k + 1)
                react_cov.setdefault(names[0], []).append(nm)
                road_trig.append(trigger(nm, every(1), here, "".join(move([n], covs[k], 12) for n in names) +
                                         wait(rnd.randint(12, 25)) + switch(True, [backs[k]]) + switch(False, [nm]),
                                         switch(False, [nm]), enabled=False))
            if k:
                nm = "MW_Fall%s_%s_%d" % (tag, names[0], k + 1)
                react_fall.setdefault(names[0], []).append(nm)
                road_trig.append(trigger(nm, every(1), here, "".join(move([n], ways[k - 1], 40) for n in names) +
                                         wait(rnd.randint(10, 20)) + switch(True, [backs[k]]) + switch(False, [nm]),
                                         switch(False, [nm]), enabled=False))
        for n in names:
            road_back.setdefault(n, []).extend(backs)
        on = lambda t_: f'      triggerEnable{{\n        target:t="{t_}"\n      }}\n'
        off = lambda t_: f'      triggerDisable{{\n        target:t="{t_}"\n      }}\n'
        if svar not in dict(ai_vars):
            ai_vars.append((svar, 1))
        # overwatch at 2 of its waypoints at most (9 Dec: every waypoint added up to 103 s of standing a route)
        stops = set(rnd.sample(range(len(wps) - 1), min(2, len(wps) - 1))) if tc.get("pause") else set()
        for k, nm in enumerate(trigs):
            last = k + 1 == len(trigs)
            hold = "" if last or k not in stops else var_add(var, 1) + wait(rnd.randint(*tc["pause"]))  # overwatch
            road_trig.append(trigger(nm, every(1), in_area(who, ways[k]), hold +
                                     "".join(move([n], goal if last else ways[k + 1], radius if last else 40) for n in names) +
                                     ("" if hold else var_add(var, 1)) + ("" if last else on(trigs[k + 1]) + on(arms[k + 1])) + off(nm),
                                     enabled=live and k == 0))
            frm = a if k == 0 else wps[k - 1]
            limit = max(60, int(math.hypot(wps[k][0] - frm[0], wps[k][1] - frm[1]) * 1.3 / 4.0) + 40)  # ~15 km/h + 40 s
            swing = covs[k] and "MW_Swing%s_%s_%d" % (tag, names[0], k + 1)
            road_trig.append(trigger(arms[k], every(1), "", wait(limit) + (roll(svar, 1, 2) + switch(True, [nudges[k], swing])
                                                                         if swing else on(nudges[k])), enabled=live and k == 0))
            if swing:  # 9 Dec: or round the side: through the side spot, then on to the waypoint
                road_trig.append(trigger(swing, every(1), tickets_at(var, "equal", k) + tickets_at(svar, "equal", 2) + alive,
                                         "".join(move([n], covs[k], 15) for n in names) + wait(15) +
                                         "".join(move([n], ways[k], 40) for n in names) + wait(45) + on(kicks[k]) + off(swing),
                                         off(swing), enabled=False))
            # not there in time: back up to the last waypoint and try again on a fresh path (out of a jam, off a
            # rock); only if that fails too, the kick below puts it on the waypoint (AI plan phase 1, 17 Nov)
            road_trig.append(trigger(nudges[k], every(1), tickets_at(var, "equal", k) + (tickets_at(svar, "notEqual", 2) if swing else "") + alive,
                                     ("".join(move([n], ways[k - 1], 40) for n in names) + wait(12) if k else "") +
                                     "".join(move([n], ways[k], 40) for n in names) + wait(45) + on(kicks[k]) + off(nudges[k]),
                                     off(nudges[k]), enabled=False))
            road_trig.append(trigger(kicks[k], every(1), tickets_at(var, "equal", k) + killed(who).replace("isKilled", "isAlive"),
                                     "".join(move([n], ways[k], 40, "teleport") for n in names) + off(kicks[k]),
                                     off(kicks[k]), enabled=False))
            # back on the road (18 Nov): a fight order cancels the drive order, and nothing gave it back - tanks
            # stood ~75 s mid-route until the nudge (recordings 22:47 and 21:57, same spots). Switched on when a
            # fight ends (MW_Calm_ / MW_Resume_): the leg it was on sends it to that leg's waypoint again.
            road_trig.append(trigger(backs[k], every(1), tickets_at(var, "equal", k) + killed(who).replace("isKilled", "isAlive"),
                                     "".join(move([n], ways[k], 40) for n in names) + off(backs[k]),
                                     off(backs[k]), enabled=False))
        # ...and past the last waypoint, the way to its goal
        road_trig.append(trigger(backs[-1], every(1), tickets_at(var, "equal", len(wps)) + killed(who).replace("isKilled", "isAlive"),
                                 "".join(move([n], goal, radius) for n in names) + off(backs[-1]), off(backs[-1]), enabled=False))
        return "".join(move([n], ways[0], 40) for n in names) + ("" if live else var_add(var, 1) + on(trigs[0]) + on(arms[0]))

    for names_ in groups.values():  # capture: scouts take no orders from their point's group
        names_[:] = [n for n in names_ if n not in scouts]
    for army in (1, 2):
        for sl in slots_[army]:
            n = sl[0]
            if n in spaa:
                continue
            # the slot's tanks as one name: the later routes' waypoint checks; 9 Dec capture too (point-phase reactions)
            slot_sq += squad("MW_Sl_" + n, sl, 0, 0, 0)
            if n not in spawn_of or home.get(n) not in where:
                continue
            go = chain(army, [n], n, spawn_of[n], home[n], "", arrive(n), True)
            road_go.append((go or move([n], home[n], arrive(n)), n))
    # 9 Dec (Dani: slow start): 4 s apart now - collisions are ignored for the first 90 s; the Aral Sea recording had
    # the last tank leave at 133 s. Before: each start group's tanks leave ~9 s apart (a 30 m gap at the AI's ~12 km/h), the groups at the
    # same time. Measured 17 Nov: AI tanks drive ~12 km/h alone but ~6 km/h with a teammate within 30 m - leaving
    # together they crawled and bunched into columns. A group of 5 is out in ~40 s.
    rnd.shuffle(road_go)
    lane_n, when = {}, []
    for go, n in road_go:
        lane = group_of.get(n, (0, 0))
        when.append((4.0 * lane_n.get(lane, 0) + rnd.uniform(0, 1.5) + tac.get(n, {}).get("delay", 0.0), go))  # + reserve
        lane_n[lane] = lane_n.get(lane, 0) + 1
    when.sort(key=lambda w: w[0])
    road_start, t_ = "", 0.0
    for t, go in when:
        road_start += wait(max(0.5, round(t - t_, 1))) + go
        t_ = t
    chained = set(road_on) | {n for _, n in road_go}  # these get their first order from road_start

    def road_off(names):
        """A later order (push, zone hopping) takes over: the waypoint chain stops."""
        return "".join(f'      triggerDisable{{\n        target:t="{r_}"\n      }}\n'
                       for n_ in names for r_ in road_on.get(n_, [])) + \
            "".join(var_add(v, 100) for v in dict.fromkeys(v for n_ in names for v in road_vars.get(n_, [])))

    # 16 Dec (Dani: "tanks still drive through water on poland"). His recording laid over the game's road mesh:
    # fans of dead-straight tracks from the base across the lake. Off the mesh (Poland's is the roads only) the
    # game drives a straight line, and only a slot's FIRST tank had a routed drive - every replacement, rescued and
    # unstuck tank got one order straight to its point, and so did every move between two points. Capture now:
    # - those tanks take the slot's first route too, waypoint by waypoint (MW_Hop_, started by hop_go);
    # - a group whose straight line to its next point crosses water goes there and back over waypoints (MW_Xing_);
    # - MW_Trip_<slot>: 0 = no trip; k = heading for waypoint k of its first route; 100 + k / 200 + k = of the way
    #   to the next point / back. MW_At_<slot>: 0 = belongs at its own point, 1 = at the next one. The point
    #   orders (MW_Push_ ... below) are per slot and leave a slot alone while it is on a trip or its first route.
    trip_var = lambda L_: "MW_Trip_" + L_
    xings = {}  # (army, zone index) -> the waypoint areas from its point to the next
    scout_pool = {}  # army -> its scouts' spots (filled with the rounds below)
    hop_backs = {}  # slot -> its MW_HopBack_ triggers

    def hops(L_, sl_, base, ways_, end):
        """The triggers handing a slot's tanks on along ways_ (trip values base + 1 ...); end: the last one's orders."""
        who_ = "MW_Sl_" + L_
        alive_ = killed(who_).replace("isKilled", "isAlive")
        for k_, w_ in enumerate(ways_):
            nxt_ = end if k_ + 1 == len(ways_) else \
                "".join(move([n_], ways_[k_ + 1], 30) for n_ in sl_) + var_set(trip_var(L_), base + k_ + 2)
            road_trig.append(trigger("MW_Hop_%s_%d" % (L_, base + k_ + 1), every(2),
                                     tickets_at(trip_var(L_), "equal", base + k_ + 1) + in_area(who_, w_), nxt_, repeat=True))
            nm_ = "MW_HopBack_%s_%d" % (L_, base + k_ + 1)  # after a fight: on to the waypoint it was heading for
            road_trig.append(trigger(nm_, every(1), tickets_at(trip_var(L_), "equal", base + k_ + 1) + alive_,
                                     "".join(move([n_], w_, 30) for n_ in sl_) + switch(False, [nm_]),
                                     switch(False, [nm_]), enabled=False))
            hop_backs.setdefault(L_, []).append(nm_)
            for n_ in sl_:
                road_back.setdefault(n_, []).append(nm_)

    def hop_go(n_, L_):
        """A replacement / rescued / unstuck tank's first order: onto its slot's first route, from the first
        waypoint it reaches from its respawn spot without crossing water."""
        a_ = where.get(respawn_at.get(n_))
        if n_ in scouts and a_ and water_m(dst, mw, a_, where[home[n_]]) >= 12:  # its rounds take over within a minute
            dry_ = [t_ for t_ in scout_pool.get(2 if n_ in red else 1, []) if water_m(dst, mw, a_, where[t_]) < 12]
            if dry_:
                return move([n_], min(dry_, key=lambda t_: math.hypot(where[t_][0] - a_[0], where[t_][1] - a_[1])), SCOUT_ARRIVE)
        if n_ in scouts or L_ not in first_way:
            return move([n_], home[n_], arrive(n_))
        ways_, wps_ = first_way[L_]
        k_ = next((j_ for j_, w_ in enumerate(wps_) if a_ and water_m(dst, mw, a_, w_) < 12), 0)
        return road_off([L_]) + var_set("MW_At_" + L_, 0) + move([n_], ways_[k_], 30) + var_set(trip_var(L_), k_ + 1)

    for army in (1, 2):  # (deathmatch too: its replacements, see MW_Hunt_ below)
        if True:
            for sl in slots_[army]:
                L = sl[0]
                if L in spaa:
                    continue
                ai_vars.extend([(trip_var(L), 0), ("MW_At_" + L, 0)])
                mem = [n for n in sl if n not in scouts]
                if L not in first_way and mem and L in spawn_of and home.get(L) in where and \
                        water_m(dst, mw, spawn_of[L], where[home[L]]) >= 12:
                    # no first route (no road worth it), but straight on is through water: plain waypoints round it
                    r = route(dst, mw, spawn_of[L], where[home[L]])
                    wps = r and dry_waypoints(dst, mw, r[0], [])[0]
                    if wps:
                        first_way[L] = (["MW_Way0_%s_%d" % (L, k + 1) for k in range(len(wps))], wps)
                        for nm, (wx, wz) in zip(first_way[L][0], wps):
                            areas.append(area(nm, wx, g(wx, wz), wz, face, "Cylinder", 50.0, 60.0))
                            where[nm] = (wx, wz)
                if L in first_way and mem:
                    hops(L, mem, 0, first_way[L][0],
                         "".join(move([n], home[n], arrive(n)) for n in mem) + var_set(trip_var(L), 0))
                    if not capture:  # on a trip: its current waypoint again every 45 s (capture: MW_Push_Again_)
                        road_trig.append(trigger("MW_HopAgain_" + L, every(45), tickets_at(trip_var(L), "notEqual", 0),
                                                 switch(True, hop_backs[L]), repeat=True))
    if capture:
        for (army, i), names in sorted(groups.items()):
            nxt = zones[(i + 1) % len(zones)]
            a, b = where[zones[i]], where[nxt]
            ai_vars.append(("MW_Want_%d_%s" % (army, LETTERS[i]), -1))
            r = route(dst, mw, a, b) if nxt != zones[i] and water_m(dst, mw, a, b) >= 12 else None
            wps = r and dry_waypoints(dst, mw, r[0], [])[0]
            if not wps:
                continue
            xings[(army, i)] = ["MW_Xing_%d_%s_%d" % (army, LETTERS[i], k + 1) for k in range(len(wps))]
            for nm, (wx, wz) in zip(xings[(army, i)], wps):
                areas.append(area(nm, wx, g(wx, wz), wz, face, "Cylinder", 50.0, 60.0))
                where[nm] = (wx, wz)
            for sl in slots_[army]:
                mem = [n for n in sl if n in names and not stays[n]]
                if mem:
                    L = sl[0]
                    hops(L, mem, 100, xings[(army, i)], spread(mem, nxt) + var_set("MW_At_" + L, 1) + var_set(trip_var(L), 0))
                    hops(L, mem, 200, xings[(army, i)][::-1],
                         spread(mem, zones[i]) + var_set("MW_At_" + L, 0) + var_set(trip_var(L), 0))

    late = []  # the advance's triggers; built here, as its routes add areas
    if not capture:  # the battle develops: from 1:30, every 75 s another third of each side pushes up, then all go deep
        for army in (1, 2):
            lines = [sl for sl in slots_[army] if sl[0] not in spaa]
            order = list(range(len(lines)))  # who pushes first: random each match
            rnd.shuffle(order)
            step = ""
            def onward(i, sl, frm, to):  # a slot's tanks move on: their own road branch if there is one
                who_, sl = "MW_Sl_" + sl[0], [n for n in sl if n not in scouts]  # (15 Dec: scouts go their own way)
                if not sl:
                    return ""
                stop = road_off(sl) + var_set(trip_var(who_[6:]), 0)  # (16 Dec: and off a replacement's trip) before the new route exists: its own counter must stay in range (18 Nov fix)
                go = chain(army, sl, who_, where[pos[(army, frm, i)]], pos[(army, to, i)], to[0], 30, False)
                return stop + (go or "".join(move([n], pos[(army, to, i)], 30) for n in sl))
            for third in range(3):
                step += wait(90 if third == 0 else 75) + "".join(
                    onward(i, sl, "Hold", "Push") for i, sl in enumerate(lines) if order[i] % 3 == third)
            step += wait(90) + "".join(onward(i, sl, "Push", "Deep") for i, sl in enumerate(lines))
            # then hunt: every 100 s each tank heads for one of the enemy's own positions (where they fight from),
            # so nobody waits at its deep spot for the rest of the match (2026-11-11 recording)
            other = [v for (a_, ph, _), v in pos.items() if a_ == 3 - army and ph in ("Hold", "Push")]
            # 16 Dec (water): one order every 100 s for the whole side were straight lines from wherever a tank
            # stood. Now 3 clocks per slot (250-350 s each, so again an order every ~100 s), each to one enemy
            # position; a slot's positions have dry straight lines to its own Hold and Deep spots and to each
            # other (none such -> 3 random ones, as before), and a replacement first finishes its trip (MW_Trip_).
            hunts, first_ = [], ""
            for i, sl in enumerate(lines):
                mem = [n for n in sl if n not in scouts]
                if not mem or not other:
                    continue
                mine_ = []
                for t_ in rnd.sample(other, len(other)):
                    if len(mine_) < 3 and all(water_m(dst, mw, where[t_], q_) < 12 for q_ in
                                              [where[pos[(army, "Hold", i)]], where[pos[(army, "Deep", i)]]] + [where[s_] for s_ in mine_]):
                        mine_.append(t_)
                mine_ = mine_ or rnd.sample(other, min(3, len(other)))
                first_ += road_off(mem) + "".join(move([n], mine_[0], 30) for n in mem)
                for k in range(3):
                    hunts.append("MW_Hunt_%s_%d" % (sl[0], k))
                    late.append(trigger(hunts[-1], every(rnd.randint(250, 350)), tickets_at(trip_var(sl[0]), "equal", 0),
                                        road_off(mem) + "".join(move([n], mine_[k % len(mine_)], 30) for n in mem),
                                        enabled=False, repeat=True))
            step += wait(100) + first_ + switch(True, hunts)  # the first round here: 100 s after the last push step
            late.append(trigger("MW_Advance_%d" % army, INIT, "", step))

    # 15 Dec: the scouts' rounds. From 2 min in, each drives to 4 far spots in turn, 40-60 s apart, again and again,
    # with a wide arrival circle (SCOUT_ARRIVE): the middle of the enemy's routes, five spots across both flanks
    # and the front, and in capture the points themselves. The first order takes it off its starting route.
    scout_n = 0
    for army in (1, 2):
        mine_ = [n for sl in slots_[army] for n in sl if n in scouts]
        if not mine_:
            continue
        pool = list(approach.get(3 - army, [])) + (list(zones) if capture else [])
        for k, (f_, ac_) in enumerate(((0.45, -0.5), (0.45, 0.5), (0.62, -0.45), (0.62, 0.45), (0.75, 0.0))):
            sx_, sz_ = lay.battle_spot(army, f_, ac_)
            pool.append("MW_Scout_%d_%d" % (army, k + 1))
            areas.append(area(pool[-1], sx_, g(sx_, sz_), sz_, face if army == 1 else back))
            where[pool[-1]] = (sx_, sz_)
        # 16 Dec: a round is timed, so a scout is anywhere on its last leg when the next order comes - and a
        # replacement starts at its base. The pool is cut down to spots with dry straight lines to the base and to
        # each other (the largest such set of 6 random tries; fewer than 3 spots -> the whole pool, as before).
        base_, best_ = (x0, z0) if army == 1 else (ex, ez), []
        for _ in range(6):
            set_ = []
            for t_ in rnd.sample(pool, len(pool)):
                if all(water_m(dst, mw, where[t_], q_) < 12 for q_ in [base_] + [where[s_] for s_ in set_]):
                    set_.append(t_)
            best_ = max(best_, set_, key=len)
        if len(best_) >= 3:
            pool = [t_ for t_ in pool if t_ in best_]
        scout_pool[army] = pool
        on_ = []
        for n in mine_:
            on_.append("MW_ScoutGo_" + n)
            # a round of 4: each next spot one the straight way to which stays dry, if there is one (the game
            # picks its own way between two spots - on Poland half the legs crossed the lake)
            rnd_ = [rnd.choice(pool)]
            while len(rnd_) < min(4, len(pool)):
                rest = [t_ for t_ in pool if t_ not in rnd_]
                dry = [t_ for t_ in rest if rnd_[-1] in where and t_ in where and water_m(dst, mw, where[rnd_[-1]], where[t_]) < 12]
                rnd_.append(rnd.choice(dry or rest))
            late.append(trigger(on_[-1], every(1), killed(n).replace("isKilled", "isAlive"), road_off([n]) + "".join(
                move_([n], t_, SCOUT_ARRIVE) + wait(rnd.randint(40, 60)) for t_ in rnd_),
                enabled=False, repeat=True))
        late.append(trigger("MW_Scout_On_%d" % army, INIT, "", wait(120) + switch(True, on_)))
        scout_n += len(mine_)
    try:
        import applog
        applog.log("Ground Battle scouts: %d wheeled vehicles on scouting rounds" % scout_n)
    except Exception:
        pass

    # aircraft: close air support (bombs / rockets on the other side's tanks, rearmed in the air every 2.5 min)
    # and interceptors (only against the other side's aircraft). CAS shoots only at the ground, so the air war
    # stays small unless interceptors are sent up. Back 90 s after being shot down.
    air_skill = air_battle.SKILLS[cfg["skill"]]
    air, air_cls = {1: [], 2: []}, {1: [], 2: []}  # army -> [(name, kind)], [(aircraft, kind)]
    picks = {}
    amb = AMBIENCE[min(2, max(0, int(cfg.get("ambience", 0))))][1:]  # (low passes, dogfighters) per side
    n_heli = rnd.randint(*HELIS) if cfg.get("amb_heli") else 0  # 19 Dec: patrol helicopters, as many a side
    want = {"CAS": "cas_", "Fighter": "interceptors_", "Flyby": amb[0], "Dogfight": amb[1], "Heli": n_heli}
    for army, nations, side in ((2, theirs, "red"), (1, mine, "blue")):  # enemy first: fair match mirrors it
        picks[army] = [(c, "CAS") for c in pick_cas(nations, cfg["cas_" + side], era, rnd)] + \
                      [(c, "Fighter") for c in pick_fighters(nations, cfg["interceptors_" + side], era, rnd)]
        # 30 Nov (Dani): ambience - planes that fly low over you and dogfight overhead, for the feel of a battle
        picks[army] += [(c, "Flyby") for c in pick_fighters(nations, amb[0], era, rnd)] + \
                       [(c, "Dogfight") for c in pick_fighters(nations, amb[1], era, rnd)] + \
                       [(c, "Heli") for c in pick_helis(nations, n_heli, era, rnd)]
    if fair:  # your aircraft mirror theirs one for one (as far as the counts go), else stay as picked
        for kind, key in want.items():
            # 30 Nov: a side that couldn't field all it asked for (no aircraft of its nations in service yet)
            # costs the other side as many - nobody gets air support the other side's era couldn't have
            short = {a: (cfg[key + s] if isinstance(key, str) else key) - sum(1 for _, k in picks[a] if k == kind)
                     for a, s in ((1, "blue"), (2, "red"))}
            for a in (1, 2):
                cut = short[3 - a] - short[a]
                while cut > 0 and any(k == kind for _, k in picks[a]):
                    picks[a].remove(next(p for p in reversed(picks[a]) if p[1] == kind))
                    cut -= 1
        for kind in want:
            if kind == "Heli":  # each side keeps its own helicopters (the counts are evened out above)
                continue
            red_k = [c for c, k in picks[2] if k == kind]
            blue_i = [i for i, (c, k) in enumerate(picks[1]) if k == kind]
            for i, rc in zip(blue_i, red_k):
                m = plane_counterpart(rc, mine, "CAS" if kind == "CAS" else "Fighter", rnd, hy)
                if m:
                    picks[1][i] = (m, kind)
    air_speed, heli_loops, heli_sams = {}, {}, None
    t = lay.t
    ex_mid = ((x0 + ex) / 2, (z0 + ez) / 2)  # the middle of the battle
    # highest ground of the battle area (both bases +-3 km): low passes fly 90-200 m over it
    gap_ = math.hypot(ex - x0, ez - z0) or 1.0
    ux_, uz_ = (ex - x0) / gap_, (ez - z0) / gap_
    # (95th percentile, nothing over 3 km: our height data has a few bad spikes - American Valley 5 km at one spot)
    tops = sorted(h_ for h_ in ((t.surface(x0 + ux_ * gap_ * f - uz_ * s_, z0 + uz_ * gap_ * f + ux_ * s_) or 0.0)
                                for f in [k / 10 for k in range(-5, 16)] for s_ in range(-3000, 3001, 250)) if h_ < 3000)
    air_top = tops[int(len(tops) * 0.95)] if tops else 0.0
    for army, (bx_, bz_, head), nations in ((1, (x0, z0, face), mine), (2, (ex, ez, back), theirs)):
        side = "Blue" if army == 1 else "Red"
        planes = picks[army]
        air_cls[army] = planes
        for i, (cls, kind) in enumerate(planes):
            v = PLANES[cls]
            heli = v["role"] == "heli"
            d = 600 if heli else (7000 if v["jet"] else 4000)
            if kind == "Fighter":  # interceptors start twice as far back: CAS gets its first runs in
                d *= 2
            if kind == "Flyby":  # low passes: start 6 km behind their side, high; the run-in trigger takes over
                d = 6000
            off = (i - (len(planes) - 1) / 2) * 300
            x = bx_ - math.cos(head) * d - math.sin(head) * off
            z = bz_ - math.sin(head) * d + math.cos(head) * off
            if heli:  # helicopters: over dry land just behind their base, where our height data is good
                # (2.5 km back they started over the sea at a guessed height and flew into the water)
                x, z = lay.near(x, z, 400) or (bx_, bz_)
            else:
                x, z = min(max(x, t.box[0] + 500), t.box[2] - 500), min(max(z, t.box[1] + 500), t.box[3] - 500)
            # (ground capped at the battle area's highest ground + 300 m: our height data has bad spikes off the
            # detailed map - a spawn 6 km out read 16 km)
            y = min(t.surface(x, z) or t.height(x, z) or 0.0, air_top + 300) + \
                (150 if heli else (1000 if kind in ("CAS", "Flyby") else 2000) * (1.5 if v["jet"] else 1))
            if kind == "Dogfight":  # dogfights: over the battle, 1.2 km towards their own side, facing the other
                # (19 Dec, Dani: they were miles away and hard to see - was 2 km out and 1.3-1.8 km up)
                dm = math.hypot(bx_ - ex_mid[0], bz_ - ex_mid[1]) or 1.0
                x, z = ex_mid[0] + (bx_ - ex_mid[0]) / dm * 1200, ex_mid[1] + (bz_ - ex_mid[1]) / dm * 1200
                x += math.sin(head) * off
                z -= math.cos(head) * off
                y = air_top + (900 if v["jet"] else 700) + 150 * (i % 3)
            n = "%s_%s_%02d" % (side, kind, sum(1 for _, k in air[army] if k == kind) + 1)
            if kind == "Heli":  # 150-220 m over the highest ground of its round and its start
                if heli_sams is None:  # where each side's SAM sites will stand (sam_sites.build asks the same below)
                    heli_sams = {1: [], 2: []}
                    try:
                        import sam_sites
                        for a_, key_ in ((1, "sam_blue"), (2, "sam_red")):
                            if cfg.get(key_):
                                heli_sams[a_] = [sp[:2] for sp in sam_sites.place(lay, a_, int(cfg[key_]))]
                    except Exception:
                        pass
                loop = heli_loop(lay, ex_mid, (bx_, bz_), rnd, pts, len(heli_loops), heli_sams[3 - army])
                # 19 Dec 11:24 (Dani: "Why do enemy helis spawn near OUR spawn?" - they came in on a corner of their
                # round, wherever that lay): it comes in over its OWN base, up to 250 m off, and flies to its round
                # from there; corner 1 is the corner nearest to that spot
                x, z = bx_ + rnd.uniform(-250, 250), bz_ + rnd.uniform(-250, 250)
                k0 = min(range(4), key=lambda q: math.hypot(loop[q][0] - x, loop[q][2] - z))
                loop = loop[k0:] + loop[:k0]
                hy_ = max([c[1] for c in loop] + [t.surface(x, z) or t.height(x, z) or 0.0]) + rnd.randint(150, 220)
                heli_loops[n] = loop
                for k_, c in enumerate(loop, 1):
                    areas.append(area("MW_Heli_%s_%d" % (n, k_), c[0], hy_, c[2], 0.0, r=250.0))
                y = hy_ + 200  # (12:45: comes in 200 m over its round's height - room for the dip some types take
                #               when the first order reaches them; the low crashes were 200 m drops in ~20 s)
            air[army].append((n, kind))
            air_speed[n] = 150 if heli else (750 if v["jet"] else 400)
            if kind == "Flyby":
                air_speed[n] = PASS_KMH if v["jet"] else PASS_PROP_KMH
            if kind == "Dogfight":
                air_speed[n] = 850 if v["jet"] else 480
            if kind == "Heli":
                # 19 Dec 04:05 recording: ordered to "150" they did 120 m/s (435 km/h) 14 s after coming in and flew
                # straight across the map - a unit's speed is in m/s, not km/h. 42 m/s
                # = 150 km/h. (Planes ask for more than they can do on purpose; their flight model caps it.)
                # 04:38 (Dani: "some helis moving at higher speeds ... Looks kinda cool"): 42-60 m/s, drawn per helicopter
                air_speed[n] = rnd.randint(42, 60)
            preset = rnd.choice(cas_presets(v)) if kind == "CAS" else \
                (v["presets"]["guns"] or "") if kind in ("Flyby", "Dogfight", "Heli") else (v["presets"]["all"] or v["presets"]["ir"] or "")
            # 19 Dec: dogfighters fly as aces (they only fight each other) and shoot only at the partner they are given
            block = armada(n, cls, preset, army, x, y, z, head, air_battle.SKILLS[-1] if kind == "Dogfight" else
                           air_battle.SKILLS[1] if kind == "Heli" else air_skill,  # (helicopters: Normal)
                           delayed=kind == "Heli").replace(
                'attack_type:t="fire_at_will"', 'attack_type:t="%s"' % ("fire_at_will_gnd" if kind == "CAS" else
                                                                      "dont_aim" if kind in ("Flyby", "Heli") else
                                                                      "attack_target" if kind == "Dogfight" else "fire_at_will_air"))
            if kind == "Heli":
                # 19 Dec 03:12 recording: 10 of 12 fell out of the sky in the first seconds (they came back flying after
                # the respawn) and some left their rounds for a target, one 4 km out. A helicopter needs a speed of its
                # own (m/s) and a low ceiling, and it keeps to its route. That alone did not help; helicopters that
                # flew well in a hand-made test mission also carried targetAir and aiEnabled and stood ~200 m up - added
                block = block.replace("      altLimit:r=12000\n", "      altLimit:r=%d\n      speed:r=%.1f\n      targetAir:b=yes\n      aiEnabled:b=yes\n" % (
                    max(550, math.ceil(y + 1000)), air_speed[n]), 1).replace(
                    "canLeaveRouteForAtack:b=yes", "canLeaveRouteForAtack:b=no", 1)
                assert "speed:r=" in block
            if kind in ("Flyby", "Dogfight"):  # flares all the time (Dani) - the game's own order from its PvE bombers
                block = block.replace('        task:t="FLY_WAYPOINT"\n', '        task:t="FLY_WAYPOINT"\n' + FLARES, 1)
            units.append(block)
            areas.append(area("MW_Spawn_" + n, x, y, z, head))
    cas = {a: [n for n, k in air[a] if k == "CAS"] for a in (1, 2)}
    fighters = {a: [n for n, k in air[a] if k == "Fighter"] for a in (1, 2)}
    flybys = {a: [n for n, k in air[a] if k == "Flyby"] for a in (1, 2)}
    dogfight = {a: [n for n, k in air[a] if k == "Dogfight"] for a in (1, 2)}
    if dogfight[1] and dogfight[2]:  # where the duels are kept: over the battle's middle
        areas.append(area("MW_Dogfight_Area", ex_mid[0], air_top + 800, ex_mid[1], 0.0))
    for a, (bx_, bz_) in ((1, (x0, z0)), (2, (ex, ez))):  # low passes leave 6 km behind the other side's base
        ox, oz = (ex, ez) if a == 1 else (x0, z0)
        dd = math.hypot(ox - bx_, oz - bz_) or 1.0
        for i, n in enumerate(flybys[a]):
            side_off = (i - (len(flybys[a]) - 1) / 2) * 1500
            areas.append(area("MW_Exit_" + n, ox + (ox - bx_) / dd * 6000 - (oz - bz_) / dd * side_off, air_top + 800,
                              oz + (oz - bz_) / dd * 6000 + (ox - bx_) / dd * side_off, 0.0))
    # 9 Dec (Dani: flybys flew straight into SAMs): a break point left and right of the battle's middle for each low
    # pass, 3.5 km off the base-to-base line - turning there is a beam turn (notch) and a dive to the deck behind terrain
    breaks = {}
    for a in (1, 2):
        for i, n in enumerate(flybys[a]):
            breaks[n] = []
            for sd in (1, -1):
                jit = (i - (len(flybys[a]) - 1) / 2) * 900 + (225 if a == 2 else -225)  # sides interleaved, >= 450 m apart
                bx2, bz2 = ex_mid[0] - uz_ * sd * 3500 + ux_ * jit, ex_mid[1] + ux_ * sd * 3500 + uz_ * jit
                bx2, bz2 = min(max(bx2, t.box[0] + 500), t.box[2] - 500), min(max(bz2, t.box[1] + 500), t.box[3] - 500)
                breaks[n].append("MW_Break_%s_%d" % (n, len(breaks[n]) + 1))
                areas.append(area(breaks[n][-1], bx2, air_top + 80, bz2, 0.0))
            ai_vars.append(("MW_Brk_" + n, 0))
    planes_of = {a: [n for n, _ in air[a]] for a in (1, 2)}

    # ---- assemble: Ask3lad's settings, his "You" tank and options; our teams and rules
    kept_units, kept_areas, keep = drop_unused(text, {"You"}, {"Zone_Player_Spawn"})
    if 'name:t="You"' not in kept_units or "Zone_Player_Spawn" not in kept_areas:
        raise RuntimeError("Ask3lad's Ground mission has no 'You' tank / 'Zone_Player_Spawn' - his app changed, please report it on the project's GitHub page (Issues)")
    you = re.sub(r"tm:m=\[\[.*?\]\]", "tm:m=" + tm(x0, g(x0, z0), z0, face), kept_units, count=1)
    kept_areas = re.sub(r"tm:m=\[\[.*?\]\]", lambda m: "tm:m=" + area_tm(x0, g(x0, z0), z0, face), kept_areas, count=1)
    respawn = cfg["respawn"]
    s, e = top_block(text, "units")
    squads_ = ["Blue_Armor", "Red_Armor"] + (["Blue_AA"] if any(n in spaa for n in blue) else []) + \
        (["Red_AA"] if any(n in spaa for n in red) else [])
    sq = slot_sq + squad("Blue_Armor", [n for n in blue if n not in spaa] or ["You"], x0, g(x0, z0), z0) + \
        squad("Red_Armor", [n for n in red if n not in spaa] or red or ["You"], ex, g(ex, ez), ez)
    if any(n in spaa for n in blue):
        sq += squad("Blue_AA", [n for n in blue if n in spaa], x0, g(x0, z0), z0)
    if any(n in spaa for n in red):
        sq += squad("Red_AA", [n for n in red if n in spaa], ex, g(ex, ez), ez)
    ahead = {}  # slot -> who it gives way to: the earlier slots' tanks (and you, for your team)
    for army, team in ((1, blue), (2, red)):
        for i, sl in enumerate(slots_[army]):
            m = [n for sl_ in slots_[army][:i] for n in sl_] + (["You"] if army == 1 else [])
            if m:
                ahead[sl[0]] = "MW_Ahead_" + sl[0]
                sq += squad(ahead[sl[0]], m, x0, g(x0, z0), z0)
    mates = {}  # slot -> its teammates (the other slots' tanks; blue's include you): for helping out
    for army, team in ((1, blue), (2, red)):
        for sl in slots_[army]:
            m = [n for n in team if n not in spaa and n not in sl] + (["You"] if army == 1 else [])
            if m and sl[0] not in spaa:
                mates[sl[0]] = "MW_Mates_" + sl[0]
                sq += squad(mates[sl[0]], m, x0, g(x0, z0), z0)
    try:  # linked SAM sites, era-matched and placed behind each base (sam_sites.py, 26 Nov)
        import sam_sites
        sam = sam_sites.build(lay, cfg, era, mine, theirs, TANKS, rnd, skill, capture, trigger, killed, tickets, squad,
                              INIT, wait)
    except ImportError:
        sam = {"units": [], "squads": "", "triggers": [], "note": ""}
    units += sam["units"]
    sq += sam["squads"]
    text = text[:s] + "units{\n" + you + "".join(units) + sq + "}\n" + text[e:]
    s, e = top_block(text, "areas")
    text = text[:s] + "areas{\n" + kept_areas + "".join(areas) + "}\n" + text[e:]
    s, e = top_block(text, "wayPoints")
    text = text[:s] + "wayPoints{}\n" + text[e:]
    # vehicles each side has left (lineups; you count only when you don't respawn), and tickets
    blue_left, red_left = len(blue) + (0 if respawn else 1), len(red)
    start = int(cfg["tickets"])
    ai_vars += [(v_ + sl[0], k_) for a_ in (1, 2) for sl in slots_[a_] if sl[0] not in spaa
                for v_, k_ in (("MW_R_", 0), ("MW_Last_", -1))]  # 9 Dec: the adaptive AI's roll and last move per slot
    var_text = "variables{\n  MW_Blue_Left:i=%d\n  MW_Red_Left:i=%d\n" % (blue_left, red_left) + \
        ("  MW_Blue_Tickets:i=%d\n  MW_Red_Tickets:i=%d\n" % (start, start) if capture else "") + \
        "".join("  %s:i=%d\n" % v for v in leg_vars + ai_vars) + "}\n"
    if re.search(r"(?m)^variables\{\n", text):
        s, e = top_block(text, "variables")
        text = text[:s] + var_text + text[e:]
    else:
        text = text.replace("variables{}\n", var_text, 1)
    if "MW_Blue_Left" not in text:
        raise RuntimeError("Ask3lad's Ground mission has no 'variables' section - his app changed, please report it on the project's GitHub page (Issues)")
    if capture:
        # capture zones only change hands with the game's capture rules on (gt_mp_capture). Its ticket rules
        # (gt_mp_tickets: the game's meter at the top) stay off: with both on you lost Ask3lad's aced crew and
        # modifications, and its meter never moves in this mission - tested 17 Nov with gameMPChangeScore in 1 %
        # steps, then with scoreLimit + deathPenaltyMul 0 like the game's Reichstag demo: still static. Dead end.
        text, n_ = re.subn(r"(?m)^  mission\{\n", "  mission{\n    gt_mp_capture:b=yes\n" + "    allowEmptyTeams:b=yes\n"
                           "    ctaCaptureZoneEqualPenaltyMul:r=0.0\n", text, count=1)
        if not n_:
            raise RuntimeError("Ask3lad's Ground mission has no 'mission' settings - his app changed, please report it on the project's GitHub page (Issues)")

    s, e = top_block(text, "triggers")
    kids = children(text[s:e])
    first = text[s:e].index(kids[0][1]) if kids else len("triggers{\n")
    head = text[s:e][len("triggers{\n"):first]
    kept = []
    for n, b in kids:
        if n not in keep:
            continue
        if n == "Opt_Infinite_Respawns":  # Ask3lad's own player respawn, at Zone_Player_Spawn (= your spot)
            b = re.sub(r"is_enabled:b=\w+", "is_enabled:b=" + ("yes" if respawn else "no"), b, count=1)
        kept.append(b)
    if respawn and "Opt_Infinite_Respawns" not in keep:
        raise RuntimeError("Ask3lad's Ground mission has no 'Opt_Infinite_Respawns' - his app changed, please report it on the project's GitHub page (Issues)")

    # ---- orders. Deathmatch: each team drives to the other's base and fights whatever it meets.
    # Capture: the tanks are split over the points; a group whose point is held moves on to the next one.
    def goal(n):
        return "MW_Red_Base" if n in blue else "MW_Blue_Base"
    orders = "".join(move([n for n in blue + red if n not in chained and home[n] == h and arrive(n) == d], h, d)
                     for h in sorted(set(home.values())) for d in (15, 20, 30))
    targets = {1: red, 2: blue + ["You"]}  # what each side's aircraft go for
    air_orders = "".join(attack(fighters[a], fighters[3 - a] or cas[3 - a]) for a in (1, 2))  # air cover first
    first = [sl[0] for a in (1, 2) for sl in slots_[a]]
    start_text = "Ground battle: %s - %d vs %d, %d vehicle%s each" % (
        label.replace('"', ""), len(slots_[1]) + 1, len(slots_[2]), n_line, "s" if n_line > 1 else "")
    if capture:
        start_text += " - capture the points! Each side has %d tickets" % start
    ours = [trigger("MW_Battle_Start", INIT, "",
                    tank_ai(first, skill, spaa) + collide(first, True) +
                    "".join(capture_zone(z, i) for i, z in enumerate(zones)) +
                    orders + "".join(set_speed([n], air_speed[n]) for n in air_speed) +
                    air_orders + hint(start_text, 8) + road_start),
            trigger("MW_Battle_Orders", every(30), "", air_orders, repeat=True)]
    ours += ambience_triggers(flybys, dogfight, air_top, 30 if amb[0] > 2 else 40, air_speed)
    heli_trg, heli_go = heli_triggers(heli_loops, air_speed)
    ours += heli_trg
    # 9 Dec: a low pass evades a missile shot: when an enemy SAM launcher, SPAA or you has a missile in the air and the
    # plane is within 12 km of it, it breaks hard left or right (drawn live) at full speed down to 40-150 m - against
    # SACLOS (FlaRakRad's VT1) flares do nothing, only the turn and terrain cutting the line of sight - then extends to
    # its exit; its next pass comes round as usual. The game's own air AI only drops countermeasures on a launch.
    fire_units = re.findall(r'name:t="(MW_SAM_\w+_(?:TEL|Launcher)\d+)"', "".join(sam["units"]))
    for a in (1, 2):
        foe = "Blue" if a == 2 else "Red"
        shooters = [n_ for n_ in (blue if a == 2 else red) if n_ in spaa] + \
            [u_ for u_ in fire_units if u_.startswith("MW_SAM_%s_" % foe)] + (["You"] if a == 2 else [])
        for n in flybys[a] if shooters else []:
            brk = ["MW_Brk_%s_%d" % (n, k) for k in (1, 2)]
            ours.append(trigger("MW_Evade_" + n, every(1), missiles_up(shooters) + enemy_within(n, shooters, 12000),
                                roll("MW_Brk_" + n, 1, 2) + switch(True, brk) + wait(15), repeat=True))
            for k, nm in enumerate(brk, 1):
                ours.append(trigger(nm, every(1), tickets_at("MW_Brk_" + n, "equal", k),
                                    fly_to(n, breaks[n][k - 1], False, (air_top + 40, air_top + 150), air_speed[n]) +
                                    wait(rnd.randint(6, 9)) +
                                    fly_to(n, "MW_Exit_" + n, False, (air_top + 300, air_top + 900), air_speed[n]) +
                                    switch(False, [nm]), switch(False, [nm]), enabled=False))
    ours += late
    ours += road_trig  # after the advance above, which adds its own routes
    ours += sam["triggers"]
    if cas[1] or cas[2]:
        ours.append(trigger("MW_CAS_Rearm", every(150), "", restore_ammo(cas[1] + cas[2]), repeat=True))
    for army, side in ((1, blue), (2, red)):  # SPAA reposition every 90 s, each to a different one of the spots
        units = [n for n in side if n in spaa]
        spots = aa[army]
        if units and len(spots) > 1:
            steps = "".join(wait(90) + "".join(move([u], spots[(step + i) % len(spots)], 15) for i, u in enumerate(units))
                            for step in range(1, len(spots) + 1))
            ours.append(trigger("MW_AA_Move_%d" % army, every(1), "", steps, repeat=True))
    if capture:
        # 9 Dec (log readout: after ~2:30 the routes are off and the hit reactions had nothing to act on): the same live
        # decision (MW_Pick_) also switches on these, one per slot and point; the one whose 'near' circle the slot's
        # tank is in acts, the others switch themselves off. Cover: that point's patrol spot the enemy sees least (2 best,
        # picked per slot); fall back: the spot ~150 m towards its own base; push on: into the point (its hold spot).
        # The patrol / push clocks then give it its next move (30-75 s).
        sight_ = expo.get("sight")
        for army in (1, 2):
            for sl in slots_[army]:
                L = sl[0]
                if L in spaa:
                    continue
                for i, z in enumerate(zones):
                    near = in_area("MW_Sl_" + L, "MW_Near_" + LETTERS[i])
                    ps = sorted(patrol.get(z) or [], key=lambda a_: (expo.get(army) or {}).get(sight_.cell(*where[a_]), 0)
                                if sight_ else 0)[:2]
                    for kind_, dest, reg in (("Dodge", ps and rnd.choice(ps), react_cov),
                                             ("Fall", fall_at.get((army, z)), react_fall), ("Push", z, react_push)):
                        if not dest:
                            continue
                        nm = "MW_Pt%s_%s_%s" % (kind_, L, LETTERS[i])
                        go_ = "".join(move([n], spot(n, z) if kind_ == "Push" else dest, 10 if kind_ == "Push" else 15) for n in sl)
                        ours.append(trigger(nm, every(1), near, go_ + switch(False, [nm]), switch(False, [nm]), enabled=False))
                        reg.setdefault(L, []).append(nm)
                # 9 Dec: hit far from every point after its route (18:15 log: 29 of red's 31 late decisions were): fall
                # back (cover too - no hiding spots out there) to its side's rally spot, push on to its own point. Any
                # near circle or still on its route -> the point / route reactions have it: just switch off.
                busy = "".join(in_area("MW_Sl_" + L, "MW_Near_" + LETTERS[i]) for i in range(len(zones))) + \
                    "".join(tickets_at(v_, "notMore", 99) for v_ in road_vars.get(L, [])[:1]) + \
                    tickets_at(trip_var(L), "notEqual", 0)  # 16 Dec: or on a trip
                for kind_, go_, reg in (("Fall", rally.get(army) and move(sl, rally[army], 20), any_fall),
                                        ("Push", "".join(move([n], home[n], 10) for n in sl if n in home), any_push)):
                    if not go_:
                        continue
                    nm = "MW_Any%s_%s" % (kind_, L)
                    ours.append(trigger(nm, every(1), busy, switch(False, [nm]), go_ + switch(False, [nm]),
                                        enabled=False).replace('conditionsType:t="ALL"', 'conditionsType:t="ANY"', 1))
                    reg[L] = [nm]
        gpat, gos = {1: [], 2: []}, {1: [], 2: []}  # 9 Dec: each side's goers and their patrol clocks (for the sweep)
        for (army, i), names in sorted(groups.items()):
            nxt = zones[(i + 1) % len(zones)]
            # their point is held: half of them move on to the next one, the rest stay on it; lost again: all
            # come back. Switched on only 2.5 min in (MW_Push_On) - from the start, its "go to your point" order
            # replaced every tank's road route after 20 s, so they drove straight there after all, and with the
            # whole group leaving a held point they went back and forth (2026-11-12 recording)
            # 8 Dec (Dani: tanks sat on a point doing nothing): held -> the stayers patrol round it, the others patrol
            # round the next point and push into it while the enemy has it; lost -> all back in, as before
            # 16 Dec (water, see MW_Trip_ above): the group's trigger only keeps MW_Want_ (1 = its point is held);
            # the orders are one set per slot, given only to a slot that is where the order starts from and not on
            # a trip or still on its first route (which is no longer cut off at 2.5 min).
            L = "%d_%s" % (army, LETTERS[i])
            want = "MW_Want_" + L
            ours.append(trigger("MW_Push_" + L, every(30), zone_held(zones[i], army), var_set(want, 1), var_set(want, 0),
                                enabled=False, repeat=True))
            gos[army] += [n for n in names if not stays[n]]
            held, lost, xn = tickets_at(want, "equal", 1), tickets_at(want, "equal", 0), xings.get((army, i))
            for sl in slots_[army]:
                mem = [n for n in sl if n in names]
                if not mem:
                    continue
                S = sl[0]
                trip, at = trip_var(S), "MW_At_" + S
                idle = tickets_at(trip, "equal", 0)
                here, there = idle + tickets_at(at, "equal", 0), idle + tickets_at(at, "equal", 1)
                if S in first_way and road_vars.get(S):  # its first route is done (or a replacement took over)
                    here += tickets_at(road_vars[S][0], "notLess", len(first_way[S][0]))
                    # ...and then it is retired like any taken-over route (+100): its "back on the road" order
                    # would send the tank to its first goal after every later fight
                    ours.append(trigger("MW_Push_End_" + S, every(5), tickets_at(road_vars[S][0], "notLess", len(first_way[S][0])),
                                        road_off([S]), enabled=False))
                clock = lambda nm_, sec, cond, acts: ours.append(trigger(nm_, every(sec), cond, acts, enabled=False, repeat=True))
                clock("MW_Push_" + S, 30, lost + here, spread(mem, zones[i]))
                if hop_backs.get(S):  # on a trip: its current waypoint again every 45 s (an order lost in a fight)
                    clock("MW_Push_Again_" + S, 45, tickets_at(trip, "notEqual", 0), switch(True, hop_backs[S]))
                goer = nxt != zones[i] and not stays[S]
                if goer:
                    clock("MW_Take_Go_" + S, 30, held + here, "".join(move([n], xn[0], 30) for n in mem) + var_set(trip, 101)
                          if xn else spread(mem, nxt) + var_set(at, 1))
                    clock("MW_Take_Back_" + S, 30, lost + there, "".join(move([n], xn[-1], 30) for n in mem) + var_set(trip, 201)
                          if xn else spread(mem, zones[i]) + var_set(at, 0))
                    clock("MW_Take_" + S, 30, held + there + zone_held(nxt, 3 - army), spread(mem, nxt))
                spots_ = patrol.get(nxt if goer else zones[i]) or []
                for k in range(3 if spots_ else 0):  # 3 clocks of different periods: irregular moves
                    if goer:
                        gpat[army].append("MW_Patrol_%s_%d" % (S, k))
                    clock("MW_Patrol_%s_%d" % (S, k), rnd.randint(35, 75), held + (there if goer else here),
                          "".join(move([n], rnd.choice(spots_), 12) for n in mem))
        # 9 Dec (Dani: the side holding every point camped on them): the sweep - while a side holds all points, its
        # goers leave their patrol (clocks off: one owner of their moves) for spots on the enemy's way in (the middle of
        # the enemy's routes), 3 clocks with their own random picks; the enemy taking any point switches the goers'
        # patrol back on, and the push / retake orders above take over again. The stayers keep patrolling throughout.
        # 16 Dec (water): per slot now, like the point orders - only a slot at the next point and not on a trip, and
        # only to spots with a dry straight line from that point and from each other (none -> it keeps patrolling).
        for army in (1, 2):
            spots_ = approach.get(3 - army, [])
            if not (spots_ and gos[army]):
                continue
            all_held = "".join(zone_held(z, army) for z in zones)
            for (a_, i), names in sorted(groups.items()):
                for sl in slots_[army] if a_ == army else ():
                    mem = [n for n in sl if n in names and not stays[n]]
                    at_ = where[zones[(i + 1) % len(zones)]]
                    mine_ = []
                    for t_ in rnd.sample(spots_, len(spots_)) if mem else ():
                        if all(water_m(dst, mw, where[t_], q_) < 12 for q_ in [at_] + [where[s_] for s_ in mine_]):
                            mine_.append(t_)
                    for k in range(3 if mine_ else 0):
                        S = sl[0]
                        ours.append(trigger("MW_Sweep_%d_%d_%s" % (army, k, S), every(rnd.randint(40, 75)),
                                            all_held + tickets_at(trip_var(S), "equal", 0) + tickets_at("MW_At_" + S, "equal", 1),
                                            switch(False, [p_ for p_ in gpat[army] if p_.startswith("MW_Patrol_%s_" % S)]) +
                                            "".join(move([n], rnd.choice(mine_), 30) for n in mem), enabled=False, repeat=True))
            for i, z in enumerate(zones):
                ours.append(trigger("MW_SweepEnd_%d_%s" % (army, LETTERS[i]), every(10), zone_held(z, 3 - army),
                                    switch(True, gpat[army]), enabled=False, repeat=True))
        ours.append(trigger("MW_Push_On", INIT, "", wait(150) + "".join(
            f'      triggerEnable{{\n        target:t="{t_}"\n      }}\n' for t_ in
            re.findall(r'\n  (MW_(?:Push|Take|Patrol|Sweep|SweepEnd)_\w+)\{', "".join(ours)))))
        for i, z in enumerate(zones):  # a held point repairs and rearms its side's tanks once per visit
            for n in blue + ["You"] + red:
                army = 2 if n in red else 1
                rep, rearm = "MW_Repair_%s_%s" % (n, LETTERS[i]), "MW_Rearm_%s_%s" % (n, LETTERS[i])
                # repeating it while you stood there kept you locked in repair: once, then again only after leaving
                ours.append(trigger(rep, every(5), in_area(n, z) + zone_held(z, army),
                                    f'      unitRestore{{\n        target_marking:i=0\n        ressurectIfDead:b=no\n'
                                    f'        fullRestore:b=yes\n        target:t="{n}"\n        ammoRestore:b=yes\n      }}\n'
                                    f'      triggerEnable{{\n        target:t="{rearm}"\n      }}\n'))
                ours.append(trigger(rearm, every(5), in_area(n, z), "",  # left the point: the next visit repairs again
                                    f'      triggerEnable{{\n        target:t="{rep}"\n      }}\n'
                                    f'      triggerDisable{{\n        target:t="{rearm}"\n      }}\n', enabled=False, repeat=True))
        for i, z in enumerate(zones):  # 9 Dec, flight recorder: each change of owner (one watcher per side, the
            # one that fired switches the other side's on, itself off - last)
            for army in (1, 2):
                ours.append(trigger("MW_PtHeld_%d_%s" % (army, LETTERS[i]), every(2), zone_held(z, army),
                                    switch(True, ["MW_PtHeld_%d_%s" % (3 - army, LETTERS[i])]) +
                                    switch(False, ["MW_PtHeld_%d_%s" % (army, LETTERS[i])])))
        for i, z in enumerate(zones):  # a held point drains the other side, 1 ticket every 4 s
            ours.append(trigger("MW_Bleed_Red_" + LETTERS[i], every(4), zone_held(z, 1), tickets("MW_Red_Tickets", 1), repeat=True))
            ours.append(trigger("MW_Bleed_Blue_" + LETTERS[i], every(4), zone_held(z, 2), tickets("MW_Blue_Tickets", 1), repeat=True))
        half, quarter = start // 2, start // 4
        for side, var in (("Enemy", "MW_Red_Tickets"), ("Your team", "MW_Blue_Tickets")):
            for n, word in ((half, "half"), (quarter, "a quarter")):
                ours.append(trigger("MW_Tickets_%s_%d" % (var[3:-8], n), every(2), tickets_at(var, "notMore", n),
                                    hint("%s is down to %s of its tickets." % (side, word), 6)))
        ours.append(trigger("MW_Battle_Victory_Tickets", every(2), tickets_at("MW_Red_Tickets", "notMore", 0),
                            hint("Victory! The enemy ran out of tickets.", 10) + wait(10) + "      missionCompleted{\n        timer:b=no\n      }\n"))
        ours.append(trigger("MW_Battle_Defeat_Tickets", every(2), tickets_at("MW_Blue_Tickets", "notMore", 0),
                            hint("Defeat - your team ran out of tickets.", 10) + wait(10) + "      missionFailed{}\n"))
    # out of vehicles = out of the battle
    if red_left:
        ours.append(trigger("MW_Battle_Victory", every(2), tickets_at("MW_Red_Left", "notMore", 0),
                            hint("Victory! The enemy has no vehicles left.", 10) + wait(10) +
                            "      missionCompleted{\n        timer:b=no\n      }\n"))
    if blue_left:
        ours.append(trigger("MW_Battle_Defeat", every(2), tickets_at("MW_Blue_Left", "notMore", 0),
                            hint("Defeat - your team has no vehicles left.", 10) + wait(10) + "      missionFailed{}\n"))
    # a lost tank: one vehicle less for its side (5 tickets in capture, none with the ticket bar - it can't see the
    # enemy's losses, see ticket_overlay.py); 20 s later the next one of its lineup
    # rolls out at the same start spot. Each tank's loss trigger is switched on only once it is on the field.
    yield_start = []  # first tanks' right-of-way watchers, switched on at 90 s
    if not capture:
        # 9 Dec (deathmatch hunt phase: every route is off, so cover / fall back / push on had nothing to act on):
        # the same MW_AnyFall_ / MW_AnyPush_ as capture. Any route still running -> just switch off; else fall back
        # (cover too) to its own Push spot and rejoin the hunt after 20-30 s, or push on at an enemy position now.
        for army in (1, 2):
            other = [v for (a_, ph, _), v in pos.items() if a_ == 3 - army and ph in ("Hold", "Push")]
            for i, sl in enumerate(sl_ for sl_ in slots_[army] if sl_[0] not in spaa):
                L = sl[0]
                busy = "".join(tickets_at(v_, "notMore", 99) for v_ in dict.fromkeys(v for n in sl for v in road_vars.get(n, [])))
                if not busy or not other:
                    continue
                busy += tickets_at(trip_var(L), "notEqual", 0)  # 16 Dec: or a replacement on its trip
                rejoin = "".join(move([n], rnd.choice(other), 30) for n in sl)
                for kind_, go_, reg in (("Fall", move(sl, pos[(army, "Push", i)], 20) + wait(rnd.randint(20, 30)) + rejoin, any_fall),
                                        ("Push", "".join(move([n], rnd.choice(other), 30) for n in sl), any_push)):
                    nm = "MW_Any%s_%s" % (kind_, L)
                    ours.append(trigger(nm, every(1), busy, switch(False, [nm]), go_ + switch(False, [nm]),
                                        enabled=False).replace('conditionsType:t="ALL"', 'conditionsType:t="ANY"', 1))
                    reg[L] = [nm]

    # 9 Dec, adaptive AI: a slot's tank shot at by someone it can't see rolls 1-10 live (MW_Judge_): 1-4 cover (its
    # waypoint's side spot), 5-6 fall back (the waypoint before), 7-8 push on (its waypoint, now), 9-10 hold (just
    # fight). The fireteam's tactic shifts the range: careful ones never push, bold ones never hide. The same move as
    # last time -> the next one instead (MW_Last_). Picks of a slot whose route has no such spot do nothing extra.
    react_range, picks = {}, {}
    BANDS = ((1, 4), (5, 6), (7, 8), (9, 10))
    for army in (1, 2):
        for sl in slots_[army]:
            L = sl[0]
            if L in spaa:
                continue
            acts = [switch(True, react_cov.get(L, []) + any_fall.get(L, [])), switch(True, react_fall.get(L, []) + any_fall.get(L, [])),
                    switch(True, road_back.get(L, []) + react_push.get(L, []) + any_push.get(L, [])), ""]
            have = [r for r in range(4) if acts[r] or r == 3]
            # hold: fight where it stands, then back on its route (9 Dec fix: the attack order had cancelled the drive
            # and nothing gave it back)
            acts[3] = wait(rnd.randint(12, 20)) + switch(True, road_back.get(L, []))
            kind = (tac.get(L) or {}).get("kind")
            react_range[L] = (1, 8) if kind in ("hook", "wide", "probe") else (3, 10) if kind in ("road", "straight", "cut") else (1, 10)
            if not (react_cov.get(L) or react_fall.get(L)):
                react_range[L] = (7, 10)
            picks[L] = []
            for r, (lo, hi) in enumerate(BANDS):
                if lo > react_range[L][1] or hi < react_range[L][0]:
                    continue
                band = tickets_at("MW_R_" + L, "notLess", lo) + tickets_at("MW_R_" + L, "notMore", hi)
                nxt = have[(have.index(r) + 1) % len(have)] if r in have else 3
                for tag_, same, do in (("", "notEqual", r if r in have else 3), ("Re", "equal", nxt)):
                    # 9 Dec fix: each pick also switches off its twin - the plain pick sets MW_Last_, which made the Re
                    # twin's condition true in the same second, so two moves fired (cover -> fall back, fall -> push)
                    nm = "MW_Pick%s_%s_%d" % (tag_, L, r + 1)
                    picks[L].append(nm)
                    ours.append(trigger(nm, every(1), band + tickets_at("MW_Last_" + L, same, r),
                                        acts[do] + var_set("MW_Last_" + L, do) +
                                        switch(False, ["MW_Pick_%s_%d" % (L, r + 1), "MW_PickRe_%s_%d" % (L, r + 1)]),
                                        switch(False, [nm]), enabled=False))
    # 9 Dec, adaptive AI stage 2/3: mate down (a fireteam mate's tank killed within 250 m -> the same live pick as a hit
    # by unseen), alone in contact (enemy within sight, no teammate within 250 m -> fall back; the game has no "count
    # enemies near" condition, so this stands in for outnumbered), smoke (hit by unseen and the roll is cover / fall back)
    team_of = lambda L_: [M for M in tac if M != L_ and tac[M] is tac.get(L_) and picks.get(M)]
    alone_ok = {L_ for L_ in picks if L_ in mates and (react_fall.get(L_) or any_fall.get(L_))}
    smoke_ok = {L_ for L_ in picks if react_range[L_][0] <= 6}
    for army in (1, 2):
        var = "MW_Blue_" if army == 1 else "MW_Red_"
        for sl in slots_[army]:
            for k, n in enumerate(sl):
                act = switch(True, ["MW_Down_%s_%s" % (M, n) for M in team_of(sl[0])] if sl[0] in picks else []) + count_down(var + "Left") + (tickets(var + "Tickets", 5) if capture and not cfg.get("ticket_bar") else "") + \
                    (f'      triggerDisable{{\n        target:t="MW_AirTgt_{n}"\n      }}\n' if cas[3 - army] else "") + \
                    (f'      triggerDisable{{\n        target:t="MW_Look_{n}"\n      }}\n' if n not in spaa else "") + \
                    "".join(f'      triggerDisable{{\n        target:t="{t_}_{n}"\n      }}\n'
                            for t_ in ("MW_Hit", "MW_Help", "MW_Judge") if n not in spaa and (t_ != "MW_Help" or sl[0] in mates)) + \
                    switch(False, ["MW_Alone_" + n, "MW_AloneRe_" + n] if sl[0] in alone_ok else []) + \
                    (f'      triggerDisable{{\n        target:t="MW_Yield_{n}"\n      }}\n' if sl[0] in ahead else "") + \
                    f'      triggerDisable{{\n        target:t="MW_Rescue_{n}"\n      }}\n' + \
                    "".join(f'      triggerDisable{{\n        target:t="{t_}_{n}"\n      }}\n' for t_ in ("MW_Unstick", "MW_Unstick2"))
                # rescue: once its side is down to its last 3 vehicles (a quarter of it, if smaller), a tank is put back at its start spot every
                # 4 min - one stuck inside a rock (can't be killed there) comes back into the fight
                few = min(3, sum(len(s_) for s_ in slots_[army]) // 4)  # small teams: later, or (under 4) never
                ours.append(trigger("MW_Rescue_" + n, every(240), tickets_at(var + "Left", "notMore", few if few else -1),
                                    f'      unitRespawn{{\n        delay:r=1\n        offset:p3=0, 0, 0\n'
                                    f'        object:t="{n}"\n        target:t="{respawn_at.get(n, "MW_Spawn_" + sl[0])}"\n      }}\n' +
                                    wait(2) + tank_ai([n], skill, spaa) + hop_go(n, sl[0]),
                                    enabled=k == 0, repeat=True))
                if k + 1 < len(sl):
                    nx = sl[k + 1]
                    act += wait(20) + f'      unitRespawn{{\n        delay:r=1\n        offset:p3=0, 0, 0\n' \
                        f'        object:t="{nx}"\n        target:t="{respawn_at[nx]}"\n      }}\n' + \
                        wait(2) + tank_ai([nx], skill, spaa) + hop_go(nx, sl[0]) + \
                        f'      triggerEnable{{\n        target:t="MW_Lost_{nx}"\n      }}\n' + \
                        f'      triggerEnable{{\n        target:t="MW_Rescue_{nx}"\n      }}\n' + \
                        f'      triggerEnable{{\n        target:t="MW_Unstick_{nx}"\n      }}\n' + \
                        (f'      triggerEnable{{\n        target:t="MW_AirTgt_{nx}"\n      }}\n' if cas[3 - army] else "") + \
                        (f'      triggerEnable{{\n        target:t="MW_Look_{nx}"\n      }}\n' if nx not in spaa else "") + \
                        switch(True, ["MW_Alone_" + nx] if sl[0] in alone_ok else []) + \
                        "".join(f'      triggerEnable{{\n        target:t="{t_}_{nx}"\n      }}\n'
                                for t_ in ("MW_Hit", "MW_Help") if nx not in spaa and (t_ == "MW_Hit" or sl[0] in mates)) + \
                        (f'      triggerEnable{{\n        target:t="MW_Yield_{nx}"\n      }}\n' if sl[0] in ahead else "")
                # right of way: practically touching (6 m) a teammate that goes first (earlier slot, or you) -> stop
                # 3 s and let it pass; only one of the two yields, so they can't deadlock. Only from 90 s on (switched
                # on by MW_Yield_Start; replacements at once): at 9 m from the start it stalled the whole crowd
                # (17 Nov, 2nd recording)
                if sl[0] in ahead:
                    ours.append(trigger("MW_Yield_" + n, every(2), enemy_within(n, [ahead[sl[0]]], 6),
                                        set_speed([n], 0) + wait(3) + set_speed([n], 100) + wait(4),
                                        enabled=False, repeat=True))
                    if k == 0:
                        yield_start.append(n)
                # the wreck goes ~25 s after the loss: AI tanks got stuck in wrecks (AI plan phase 1, 17 Nov)
                act += wait(5 if k + 1 < len(sl) else 25) + sleep(n)
                ours.append(trigger("MW_Lost_" + n, every(2), killed(n), act, enabled=k == 0))
                # stuck watchdog (26 Nov): the game's own "useless" state (its tank tutorials restart you on it) -
                # still useless 40 s later = stuck, not just tracked: back to its respawn spot. Two stages, so a tank
                # that's only immobilised for a moment (it repairs) isn't moved.
                pull = f'      unitRespawn{{\n        delay:r=1\n        offset:p3=0, 0, 0\n        object:t="{n}"\n' \
                    f'        target:t="{respawn_at.get(n, "MW_Spawn_" + sl[0])}"\n      }}\n' + wait(2) + \
                    tank_ai([n], skill, spaa) + hop_go(n, sl[0])  # quietly (Dani: no hint)
                again = f'      triggerEnable{{\n        target:t="MW_Unstick_{n}"\n      }}\n'
                ours.append(trigger("MW_Unstick_" + n, every(20), useless(n),  # then 40 s, then look again
                                    wait(40) + f'      triggerEnable{{\n        target:t="MW_Unstick2_{n}"\n      }}\n',
                                    enabled=k == 0))
                ours.append(trigger("MW_Unstick2_" + n, every(2), useless(n), pull + again, again, enabled=False))
                # looking around: every 5 s, if an enemy is within sight, fight it - you first (for the enemy),
                # then tanks and tank destroyers, then SPAA. Otherwise carry on: in deathmatch towards the enemy
                # base; in capture the point orders (MW_Push_) steer it. SPAA don't chase tanks.
                if n not in spaa:
                    foe = ["Red_Armor", "Red_AA"] if army == 1 else ["You", "Blue_Armor", "Blue_AA"]
                    foe = [f for f in foe if f == "You" or f in squads_]
                    # the attack order goes out once per contact: re-sending it every 5 s (as before) likely
                    # restarted their aiming - in the log, AI tanks 12-65 m apart hardly killed each other.
                    # MW_Calm_ re-arms the look once no enemy is in range any more.
                    near = enemy_within(n, foe, skill["sight"])
                    on_ = lambda t_: f'      triggerEnable{{\n        target:t="{t_}"\n      }}\n'
                    off_ = lambda t_: f'      triggerDisable{{\n        target:t="{t_}"\n      }}\n'
                    back = "".join(on_(b_) for b_ in road_back.get(n, []))  # its route's current leg again
                    resume = on_("MW_Resume_" + n) if back else ""
                    ours.append(trigger("MW_Look_" + n, every(5), near, engage(n, foe, army == 2) + on_("MW_Calm_" + n),
                                        enabled=k == 0))
                    ours.append(trigger("MW_Calm_" + n, every(5), near, "", on_("MW_Look_" + n) + back + off_("MW_Calm_" + n),
                                        enabled=False, repeat=True))
                    if back:  # a long-range or hit fight ends once no enemy is within sight (checked every 15 s)
                        ours.append(trigger("MW_Resume_" + n, every(15), near, "", back + off_("MW_Resume_" + n),
                                            enabled=False, repeat=True))
                    # hit: judge it (at most every 15 s - re-sent orders restart the aim). 9 Dec, adaptive AI: the shooter
                    # in sight -> fight back (as before); not in sight -> fight back and pick a move live (MW_Pick_)
                    L = sl[0]
                    ours.append(trigger("MW_Hit_" + n, every(1), was_hit(n), on_("MW_Judge_" + n) + wait(15),
                                        enabled=k == 0, repeat=True))
                    ours.append(trigger("MW_Judge_" + n, every(1), near + in_sight(n, foe),
                                        engage(n, foe, army == 2) + resume + off_("MW_Judge_" + n),
                                        engage(n, foe, army == 2) + roll("MW_R_" + L, *react_range[L]) +
                                        switch(True, picks[L] + (["MW_Smoke_" + n] if L in smoke_ok else [])) +
                                        off_("MW_Judge_" + n), enabled=False))
                    if L in smoke_ok:  # at most one smoke a minute per tank
                        ours.append(trigger("MW_Smoke_" + n, every(1), tickets_at("MW_R_" + L, "notMore", 6),
                                            smoke(n) + wait(60) + off_("MW_Smoke_" + n), off_("MW_Smoke_" + n), enabled=False))
                    for M in team_of(L):  # switched on by MW_Lost_<n>: a fireteam mate near the wreck picks a move
                        nm = "MW_Down_%s_%s" % (M, n)
                        ours.append(trigger(nm, every(1), near_wreck("MW_Sl_" + M, n, 250),
                                            roll("MW_R_" + M, *react_range[M]) + switch(True, picks[M]) + off_(nm),
                                            off_(nm), enabled=False))
                    if L in alone_ok:  # once per contact: enemy within sight -> teammate within 250 m? no -> fall back
                        ours.append(trigger("MW_Alone_" + n, every(5), near, on_("MW_Alone2_" + n) + off_("MW_Alone_" + n),
                                            enabled=k == 0))
                        ours.append(trigger("MW_Alone2_" + n, every(1), enemy_within(n, [mates[L]], 250),
                                            on_("MW_AloneRe_" + n) + off_("MW_Alone2_" + n),
                                            switch(True, react_fall.get(L, []) + any_fall.get(L, []) + ["MW_AloneRe_" + n]) +
                                            off_("MW_Alone2_" + n), enabled=False))
                        ours.append(trigger("MW_AloneRe_" + n, every(5), near, "", on_("MW_Alone_" + n) + off_("MW_AloneRe_" + n),
                                            enabled=False, repeat=True))
                    # helping out: a teammate within 250 m and an enemy up to 300 m past its own sight -> join in
                    # (once per contact, like the look: MW_Calm2_ re-arms it when no enemy is that close any more)
                    if sl[0] in mates:
                        far = enemy_within(n, foe, skill["sight"] + 300)
                        ours.append(trigger("MW_Help_" + n, every(5), far + enemy_within(n, [mates[sl[0]]], 250),
                                            engage(n, foe, army == 2) + resume +
                                            f'      triggerEnable{{\n        target:t="MW_Calm2_{n}"\n      }}\n',
                                            enabled=k == 0))
                        ours.append(trigger("MW_Calm2_" + n, every(5), far, "",
                                            f'      triggerEnable{{\n        target:t="MW_Help_{n}"\n      }}\n',
                                            enabled=False, repeat=True))
    # experiment (17 Nov): the starting tanks drive out without the collision caution (AI tanks ~12 km/h alone,
    # ~6 km/h near a teammate); it's back on after 90 s. Game missions use ignoreCollisions:b=yes too.
    # 9 Dec: tried 180 s - no change (the stall was the MW_Road_ self-disable bug), back to 90 s
    ours.append(trigger("MW_Collide_On", INIT, "", wait(90) + collide(first, False)))
    if yield_start:
        ours.append(trigger("MW_Yield_Start", INIT, "", wait(90) + "".join(
            f'      triggerEnable{{\n        target:t="MW_Yield_{n}"\n      }}\n' for n in yield_start)))
    key = int(cfg.get("repair_key", 8))
    if key:  # your repair button: a full repair on a radio-message key, then 60 s cooldown
        # 15 Dec (Dani): "realistic repair" - the repair only comes REPAIR_TIME seconds after the press
        ours += air_battle.repair_key(key, air_battle.REPAIR_TIME if cfg.get("repair_real") else 0)
    slow = int(cfg.get("slow_key", 7))
    if slow and slow != key:
        ours += slow_motion(slow)
    if not respawn:
        ours.append(trigger("MW_Lost_You", every(2), killed("You"), count_down("MW_Blue_Left")))
    for n in air_speed:
        # 27 Nov: the wreck goes 20 s after the loss - the game loops the crash sound on a burning plane wreck
        # (its own bug, also in normal matches); unitWakeUp before the respawn (game missions use it after a sleep)
        ours.append(trigger("MW_Respawn_" + n, every(2), killed(n),
                            wait(20) + sleep(n) + wait(160 if "_Fighter_" in n else 15 if ("_Flyby_" in n or "_Dogfight_" in n) else 70) +
                            f'      unitWakeUp{{\n        target:t="{n}"\n      }}\n' +
                            f'      unitRespawn{{\n        delay:r=1\n        offset:p3=0, 0, 0\n'
                            f'        object:t="{n}"\n        target:t="MW_Spawn_{n}"\n      }}\n' +
                            set_speed([n], air_speed[n]) + air_orders +
                            (wait(2) + heli_go[n] if n in heli_go else ""), repeat=True,  # (helicopter: off to its round)
                            enabled="_Heli_" not in n))  # patrol helicopters: on once they are in (MW_Heli_Start)
    # CAS targets: only tanks that are on the field. Each enemy slot is watched by one CAS plane (slot i ->
    # plane i mod n); a slot's trigger points its plane at the slot's current vehicle every 30 s and is switched
    # on / off with that vehicle (see MW_Lost_).
    # 27 Nov (Dani: killed by CAS alone again and again): red CAS no longer has you in every order with the game's
    # "player attracted" pull. You're one target among the rest: only the first red CAS plane is sent at you
    # (every 45 s; its slot order still turns it back to the AI in between), and not in the first 150 s of the
    # battle or for 150 s after you're killed (grace period). Planes may still go for you on their own if they
    # see you - that's the game's AI.
    for a in (1, 2):
        if not cas[a]:
            continue
        for s_i, sl in enumerate(slots_[3 - a]):
            plane = cas[a][s_i % len(cas[a])]
            for k, n in enumerate(sl):
                ours.append(trigger("MW_AirTgt_" + n, every(30), "", attack([plane], [n]), enabled=k == 0, repeat=True))
    if cas[2]:
        hunt = lambda on: f'      trigger{"Enable" if on else "Disable"}{{\n        target:t="MW_Hunt_You"\n      }}\n'
        ours.append(trigger("MW_Hunt_You", every(45), "", attack([cas[2][0]], ["You"]), enabled=False, repeat=True))
        ours.append(trigger("MW_Grace_Start", INIT, "", wait(150) + hunt(True)))
        ours.append(trigger("MW_Grace_You", every(2), killed("You"), hunt(False) + wait(150) + hunt(True), repeat=True))
    ours, logkey = crumbs(ours, LOG_FAMILIES)  # 9 Dec: flight recorder breadcrumbs
    text = text[:s] + "triggers{\n" + head + "".join(kept) + "".join(ours) + "}\n" + text[e:]

    # map, name, sky
    text = re.sub(r'level:t="levels/[^"]+\.bin"', 'level:t="levels/%s.bin"' % dst, text, count=1)
    text = re.sub(r'locName:t="[^"]*"', 'locName:t="Map Writer - Ground Battle (%s)"' % mw.MAPS[dst]["label"], text, count=1)
    text = mw.set_sky(text, cfg.get("env"), cfg.get("weather"))
    if text.count("{") != text.count("}"):
        raise RuntimeError("internal check failed: unbalanced braces - nothing written, please report it on the project's GitHub page (Issues)")
    if cfg.get("sight_png"):  # phase 2 step 1: the sightline analysis as a picture, for checking (no mission change)
        sight_picture(dst, mw, lay, cfg["sight_png"], spawn_of, planned, [where[z] for z in zones], blue, red, x0, z0, ex, ez)
    folder = os.path.join(wt, "UserMissions", mw.OUT_FOLDER)
    os.makedirs(folder, exist_ok=True)
    out = os.path.join(folder, "mw_groundbattle_%s.blk" % dst.lower())
    try:  # your camo / radar picks (works with an older EXE too)
        import skins
        text = skins.dress(wt, text, mw)
    except Exception:
        pass
    text = air_battle.no_avionics(wt, text, mw)  # 9 Dec: AI aircraft without avionics damage - always (Dani: "the
    # one thing that cannot be left unticked")
    mw.write_atomic(out, text)
    try:  # the flight recorder's key: breadcrumb numbers -> unit names (dev\tests\gamelog.py)
        mw.write_atomic(out[:-4] + ".logkey.json", json.dumps(dict(logkey, mission=os.path.basename(out)), indent=1))
    except Exception:
        pass

    def roster(names):  # [(label, unit id)] -> "label: a, b; label: c"
        groups_ = {}
        for lab, k in names:
            groups_.setdefault(lab, set()).add((TANKS.get(k) or PLANES[k])["name"])
        return "; ".join("%s: %s" % (g_, ", ".join(sorted(v))) for g_, v in groups_.items())
    tank_roles = {"light": "light tanks", "medium": "medium tanks", "heavy": "heavy tanks", "td": "tank destroyers",
                  "spaa": "SPAA"}
    nat = lambda ns: "/".join(NAME.get(n, n) for n in ns) if ns else "any nation"
    side = lambda tanks_, army, ns: (roster([(tank_roles[TANKS[k]["role"]], k) for k in tanks_] +
                                            [({"CAS": "CAS", "Fighter": "interceptors", "Flyby": "low passes", "Dogfight": "dogfights", "Heli": "patrol helicopters"}[kd], k)
                                             for k, kd in air_cls[army]])
                                     or "(just you)") + " (%s)" % nat(ns)
    mode = "%d capture point%s, %d tickets each" % (len(zones), "s" if len(zones) > 1 else "", int(cfg["tickets"])) \
        if capture else "team deathmatch"
    if sam["note"]:
        mode += "; " + sam["note"]
    return (out, "%s - %d vs %d, %d vehicle%s per AI, %.1f km apart, %s" % (
        label, len(slots_[1]) + 1, len(slots_[2]), n_line, "s" if n_line > 1 else "", lay.gap / 1000, mode),
            side([cls_of[n] for n in blue], 1, mine), side([cls_of[n] for n in red], 2, theirs))


# ---------------------------------------------------------------- battle recorder
TELEMETRY = "http://127.0.0.1:8111/"  # 27 Nov: not "localhost" - on Windows that tries IPv6 first and every request lost ~2 s (samples came every 5 s, not 1)


class Recorder:
    """Saves what the game's own read-only telemetry (localhost:8111, the browser map's data) says during a
    battle: kill / damage messages, every unit's position and type, mission status. One JSON line per sample,
    to check afterwards what the AI actually did. Reads only - nothing is sent to the game."""

    def __init__(self, folder):
        self.folder, self.on, self.lines, self.path, self.status = folder, False, 0, None, ""

    def get(self, what):
        import urllib.request
        with urllib.request.urlopen(TELEMETRY + what, timeout=2) as r:
            data = r.read().decode("utf-8", "replace")
        try:
            return json.loads(data)
        except ValueError:
            return data

    def run(self):
        import time
        os.makedirs(self.folder, exist_ok=True)
        self.path = os.path.join(self.folder, time.strftime("battle_%Y-%m-%d_%H-%M-%S.jsonl"))
        last_evt = last_dmg = 0
        n = good = blank = done = 0  # good: samples with unit positions; blank: samples in a row without
        with open(self.path, "w", encoding="utf-8") as f:
            while self.on:
                rec = {"t": round(time.time(), 2)}
                try:
                    hud = self.get("hudmsg?lastEvt=%d&lastDmg=%d" % (last_evt, last_dmg))
                    if isinstance(hud, dict):  # only the new messages next time
                        for key, attr in (("events", "last_evt"), ("damage", "last_dmg")):
                            ids = [m.get("id", 0) for m in hud.get(key, []) if isinstance(m, dict)]
                            if ids:
                                if attr == "last_evt":
                                    last_evt = max(ids)
                                else:
                                    last_dmg = max(ids)
                    rec["hud"] = hud
                    rec["objects"] = self.get("map_obj.json")
                    if n % 10 == 0:  # map size and mission status now and then
                        rec["map_info"] = self.get("map_info.json")
                        rec["mission"] = self.get("mission.json")
                    if isinstance(rec["objects"], list) and rec["objects"]:
                        good, blank = good + 1, 0
                    else:
                        blank += 1
                    self.status = "Recording - %d samples, %d with unit positions (%s)" % (
                        self.lines, good, os.path.basename(self.path))
                    if blank >= 10:
                        self.status = ("NO UNIT POSITIONS from the game for %d samples. If you're already in the battle, "
                                       "its data feed is stuck: restart War Thunder, or this recording stays empty." % blank)
                except Exception as ex:  # game not running / not in a mission yet: keep trying
                    rec["error"] = str(ex)[:120]
                    self.status = "Waiting for the game (start the mission)... %d samples so far" % self.lines
                n += 1
                if good:  # nothing is written before the battle's units show up: no empty lead-in
                    f.write(json.dumps(rec, separators=(",", ":")) + "\n")
                    f.flush()
                    self.lines += 1
                else:
                    self.status = "Waiting for the battle to start (no units on the map yet)..."
                mis = rec.get("mission")
                if good and isinstance(mis, dict) and mis.get("status") in ("success", "fail"):
                    done = done + 1 if done else 1
                    if done > 3:  # the mission is over: stop by itself (status is read every 10 s)
                        self.on = False
                time.sleep(1.0)
        if not good:  # no unit positions at all: don't leave an empty file behind
            try:
                os.remove(self.path)
            except OSError:
                pass
            self.status = "Nothing recorded: the game never sent unit positions. Restart War Thunder and try again."
            return
        self.status = "Saved %d samples (%d with unit positions%s): %s" % (
            self.lines, good, "" if good else " - EMPTY, the game's feed was stuck", self.path)

    def toggle(self):
        import threading
        if self.on:
            self.on = False
        else:
            self.on, self.lines = True, 0
            threading.Thread(target=self.run, daemon=True).start()
        return self.on


# ---------------------------------------------------------------- tab
SAVED_EXT = ".groundbattle.json"  # next to each battle: everything needed to load it back into the tab


def build_tab(parent, wt, get_map, get_sky, mw, select_map=None):
    """get_map() -> (map name or None, spot (x, z, angle) or None); get_sky() -> {"env":..., "weather":...}."""
    import tkinter as tk
    from tkinter import ttk
    from PIL import Image, ImageDraw, ImageTk

    st = mw.load_app_settings().get("ground_battle", {})
    v = lambda k, d: st.get(k, d)
    auto, custom = tk.BooleanVar(value=v("auto", True)), tk.BooleanVar(value=v("custom_nations", False))
    respawn = tk.BooleanVar(value=v("respawn", True))
    td, spaa = tk.BooleanVar(value=v("td", True)), tk.BooleanVar(value=v("spaa", True))
    fair_v = tk.BooleanVar(value=v("fair", True))
    scout_v = tk.BooleanVar(value=v("scout_ai", True))
    bar_v = tk.BooleanVar(value=v("ticket_bar", False))
    allies, enemies, line = tk.IntVar(value=v("allies", 8)), tk.IntVar(value=v("enemies", 8)), tk.IntVar(value=v("lineup", 4))
    distance, n_points, n_tickets = tk.IntVar(value=v("distance", 1200)), tk.IntVar(value=v("points", 3)), tk.IntVar(value=v("tickets", 300))
    cas_blue, cas_red = tk.IntVar(value=v("cas_blue", 3)), tk.IntVar(value=v("cas_red", 3))
    interceptors_blue, interceptors_red = tk.IntVar(value=v("interceptors_blue", 0)), tk.IntVar(value=v("interceptors_red", 0))
    mine_v = {n: tk.BooleanVar(value=n in v("my_nations", ["usa"])) for n, _ in NATIONS}
    theirs_v = {n: tk.BooleanVar(value=n in v("enemy_nations", ["germany"])) for n, _ in NATIONS}

    # 26 Nov: the page style (ui.py) - title line, step tabs of settings rows, preview / recorder / messages in the
    # side panel, Create / Load / Delete in the bottom bar. Same variables and logic as before.
    import ui
    me_txt = ui.page_title(parent, "Ground Battle")
    ui.hint(parent, "Uses the map and spawn spot picked on the Map Writer page (enemies come from the map's middle) and "
            "its Time / Weather. Your tank and loadout come from Ask3lad's app (Ground mission)."
            ).pack(anchor="w", padx=12, pady=(0, 6))
    gor = ui.bottom_bar(parent)
    left, side = ui.body(parent, 372)  # 13 Dec: 360 px preview (was 300)
    tabs = ui.steps(left, ["Teams", "Battle", "Aircraft & you"])
    chk = lambda p, var, cmd=None: ttk.Checkbutton(p, variable=var, style=ui.on_card("check"), command=cmd)

    p = tabs["Teams"]
    ui.section(p, "Who fights", first=True)
    auto_slot = ui.row(p, "Match my tank automatically", "Era and nation come from your tank")
    chk(auto_slot, auto, lambda: sync_state(auto)).pack()
    # 27 Nov (Dani): By BR = like the game; Historical = only what was in service by your tank's year
    match_slot = ui.row(p, "Matching", "Historical: only vehicles in service by your tank's year")
    match_cb = ttk.Combobox(match_slot, state="readonly", width=26, values=["By BR", "Historical (service years)"])
    match_cb.current(1 if v("match", 0) == 1 else 0)
    match_cb.pack()
    auto_row, match_row = auto_slot.master.master, match_slot.master.master
    # 20 Dec (Dani): the BR and the preset are two separate switches (5 Dec: they shared one row)
    use_br, use_preset = tk.BooleanVar(value=v("use_br", v("br", None) is not None)), tk.BooleanVar(value=v("use_preset", True))
    br_slot = ui.row(p, "Pick the BR myself", "1.0 below to 1.0 above it, like the game. Nations: your tank's or the preset's")
    br_chk = chk(br_slot, use_br, lambda: sync_state(use_br))
    br_chk.pack(side="left")
    br_cb = ttk.Combobox(br_slot, state="readonly", width=8, values=["BR %.1f" % b for b in BR_STEPS])
    br_cb.current(BR_STEPS.index(v("br", None)) if v("br", None) in BR_STEPS else len(BR_STEPS) // 2)
    br_cb.pack(side="left", padx=(6, 0))
    pr_slot = ui.row(p, "Use a preset", "Nations and BR range from history")
    pr_chk = chk(pr_slot, use_preset, lambda: sync_state(use_preset))
    pr_chk.pack(side="left")
    preset_cb = ttk.Combobox(pr_slot, state="readonly", width=50, values=[q[0] for q in PRESETS])
    preset_cb.current(min(v("preset", 6), len(PRESETS) - 1))
    preset_cb.pack(side="left", padx=(6, 0))
    chk(ui.row(p, "Choose the nations myself", "Overrides the preset"), custom, lambda: sync_state()).pack()
    nat_rows = []
    for label, vars_ in (("My team", mine_v), ("Enemies", theirs_v)):
        slot = ui.row(p, label)
        for i, (n, nm) in enumerate(NATIONS):
            cb = ttk.Checkbutton(slot, text=nm, variable=vars_[n], style=ui.on_card("check"))
            cb.grid(row=i // 5, column=i % 5, sticky="w", padx=(0, 8))
            nat_rows.append(cb)
    ui.section(p, "Team size")
    slot = ui.row(p, "Players per team", "Mine includes me")
    for lab, var in (("Mine", allies), ("Enemy", enemies)):
        ttk.Label(slot, text=lab, style=ui.on_card()).pack(side="left", padx=(8, 4))
        ttk.Spinbox(slot, from_=1, to=24, textvariable=var, width=5).pack(side="left")
        var.trace_add("write", lambda *a: parent.after_idle(lambda: spawn_changed()))  # 30 Dec: the spawn dots follow
    ui.section(p, "Vehicles")
    chk(ui.row(p, "Tank destroyers", "About 20% of each team"), td).pack()
    chk(ui.row(p, "SPAA", "Sometimes, when the era has them"), spaa).pack()
    chk(ui.row(p, "Fair match", "My team mirrors the enemy's vehicles"), fair_v).pack()

    p = tabs["Battle"]
    ui.section(p, "Battle", first=True)
    mode_cb = ttk.Combobox(ui.row(p, "Game mode"), state="readonly", width=20, values=MODES)
    mode_cb.current(v("mode", 0)); mode_cb.pack()
    mode_cb.bind("<<ComboboxSelected>>", lambda e: (sync_state(), preview(True)))
    ttk.Spinbox(ui.row(p, "Distance between teams", "Metres between the two bases"), from_=300, to=5000,
                increment=100, textvariable=distance, width=7, command=lambda: preview(True)).pack()
    ttk.Spinbox(ui.row(p, "AI lineup: vehicles each", "A lost AI comes back in its next one, same nation, up to 1.0 BR "
                       "lower, after 20 s.\nWhen its lineup is used up it's out - the side with no vehicles left loses."),
                from_=1, to=5, textvariable=line, width=4).pack()
    ttk.Label(ui.row(p, "AI skill", "Fixed"), text="Ace", style=ui.on_card()).pack()
    chk(ui.row(p, "Wheeled scouts", "Wheeled vehicles (not SPAA) keep moving: they scout the flanks and the enemy's ways "
               "in instead of holding a spot"), scout_v).pack()
    cap = ttk.Frame(p)  # point capture only (sync_state shows it)
    ui.section(cap, "Point capture")
    ttk.Spinbox(ui.row(cap, "Points"), from_=1, to=5, textvariable=n_points, width=4,
                command=lambda: preview(True)).pack()
    ttk.Spinbox(ui.row(cap, "Tickets per side", "A held point drains the other side 1 ticket / 4 s, a lost AI tank costs 5 "
                       "(not with the ticket bar);\nheld points repair and rearm."),
                from_=50, to=2000, increment=50, textvariable=n_tickets, width=6).pack()
    bar_note = tk.StringVar()
    try:  # our own ticket bar over the game (the game's meter never moves in this mission)
        import ticket_overlay
        barf, _bar = ticket_overlay.controls(ui.row(cap, "Ticket bar over the game", var=bar_note), wt, mw, bar_v,
                                             bar_note)
        barf.pack()
    except Exception as e:
        ttk.Label(cap, text="Ticket bar couldn't start: %s" % e, foreground="#ff6b6b").pack(anchor="w")

    p = tabs["Aircraft & you"]
    ui.section(p, "Aircraft", first=True)
    for title, help_, mine, theirs in (("Close air support", "Planes that attack ground targets", cas_blue, cas_red),
                                       ("Interceptors", "Fighters that go after the other side's aircraft",
                                        interceptors_blue, interceptors_red)):
        slot = ui.row(p, title, help_)
        for lab, var in (("Mine", mine), ("Enemy", theirs)):
            ttk.Label(slot, text=lab, style=ui.on_card()).pack(side="left", padx=(8, 4))
            ttk.Spinbox(slot, from_=0, to=8, textvariable=var, width=3).pack(side="left")
    amb_cb = ttk.Combobox(ui.row(p, "Ambience", "Low passes over you and duels over the battle, both sides (they don't "
                                 "attack the ground or your support aircraft)"),
                          state="readonly", width=10, values=[a[0] for a in AMBIENCE])
    amb_cb.current(min(2, max(0, int(v("ambience", 0)))))
    amb_cb.pack()
    amb_heli = tk.BooleanVar(value=v("amb_heli", False))
    chk(ui.row(p, "Patrol helicopters", "4 to 16 helicopters circle the battle, both sides. They don't attack; guns and "
                                        "aircraft can shoot them down, SAM sites should not see them"), amb_heli).pack()
    ui.section(p, "Air defence")
    sam_red, sam_blue = tk.IntVar(value=v("sam_red", 0)), tk.IntVar(value=v("sam_blue", 0))
    for title, help_, var in (("Enemy SAM sites", "Radar + 2 launchers behind their base, matched to the era (none below "
                               "BR 8.0; from 12.0 a player TADS)", sam_red),
                              ("My team's SAM sites", "The same, behind your base - against the enemy's aircraft", sam_blue)):
        ttk.Spinbox(ui.row(p, title, help_), from_=0, to=2, textvariable=var, width=3).pack()
    ui.section(p, "You")
    chk(ui.row(p, "I respawn when destroyed"), respawn).pack()
    repair_key = tk.IntVar(value=v("repair_key", 8))
    slow_key = tk.IntVar(value=v("slow_key", 7))
    repair_real = tk.BooleanVar(value=v("repair_real", False))
    for title, help_, var in (("Repair key", "Full repair and rearm, then 60 s cooldown. 0 = off", repair_key),
                              ("Slow motion key", "Press again for normal speed. 0 = off", slow_key)):
        slot = ui.row(p, title, help_)
        ttk.Label(slot, text="Radio message", style=ui.on_card()).pack(side="left", padx=(0, 4))
        ttk.Spinbox(slot, from_=0, to=8, textvariable=var, width=3).pack(side="left")
    chk(ui.row(p, "Realistic repair", "The repair takes %d s after you press the key (\"Repairing...\")" % air_battle.REPAIR_TIME),
        repair_real).pack()

    # preview: both bases and the capture points (drag them; Reset puts them back)
    ui.section(side, "Preview", first=True)
    pv = ttk.Frame(side); pv.pack(fill="x")
    SIZE = 360  # 13 Dec (Dani): bigger, with zoom and a pop-out window for fine placing
    cv = tk.Canvas(pv, width=SIZE, height=SIZE, bg="#10141a", highlightthickness=0)
    cv.pack(anchor="w")
    pv_txt = tk.StringVar(value="")
    ttk.Label(pv, textvariable=pv_txt, foreground="#8d9099", wraplength=SIZE).pack(anchor="w")
    pv_btns = ttk.Frame(pv); pv_btns.pack(anchor="w", pady=(2, 0))
    ttk.Button(pv_btns, text="Reset", width=6, command=lambda: preview(True, reset=True)).pack(side="left")
    ttk.Button(pv_btns, text="Fit", width=4, command=lambda: fit_views()).pack(side="left", padx=(4, 0))
    ttk.Button(pv_btns, text="Pop out", width=8, command=lambda: pop_out()).pack(side="left", padx=(4, 0))
    show_nav = tk.BooleanVar(value=v("show_nav", True))
    ttk.Checkbutton(pv_btns, text="Drivable", variable=show_nav, style=ui.on_card("check"),
                    command=lambda: (mw.save_app_settings(ground_battle=dict(mw.load_app_settings().get("ground_battle", {}),
                                                                             show_nav=show_nav.get())),
                                     redraw_all(bg=True))).pack(side="left", padx=(8, 0))
    show_choke = tk.BooleanVar(value=v("show_choke", True))
    pv_checks = ttk.Frame(pv); pv_checks.pack(anchor="w", pady=(2, 0))
    ttk.Checkbutton(pv_checks, text="Chokepoints", variable=show_choke,
                    style=ui.on_card("check"),
                    command=lambda: (mw.save_app_settings(ground_battle=dict(mw.load_app_settings().get("ground_battle", {}),
                                                                             show_choke=show_choke.get())),
                                     redraw_all(bg=False))).pack(side="left")
    show_spawn = tk.BooleanVar(value=v("show_spawn", True))  # 30 Dec (Dani: "see where the AI spawns")
    ttk.Checkbutton(pv_checks, text="Spawn spots", variable=show_spawn,
                    style=ui.on_card("check"),
                    command=lambda: (mw.save_app_settings(ground_battle=dict(mw.load_app_settings().get("ground_battle", {}),
                                                                             show_spawn=show_spawn.get())),
                                     spawn_changed())).pack(side="left", padx=(8, 0))
    # bases / points moved here are kept per map (until Reset) and win over the Map Writer spot
    P = {"key": None, "lay": None, "pts": [], "bases": None, "pic": None, "drag": None, "pan": None, "routes": [],
         "box": None, "fitkey": None}
    # each preview canvas (the side one, the pop-out window) has its own zoom and centre over the same layout
    VIEWS = [{"cv": cv, "w": SIZE, "h": SIZE, "zoom": 1.0, "c": None, "photo": None, "bgkey": None}]

    go = ttk.Button(gor, text="Create ground battle")
    go.pack(side="left")
    saved_cb = ttk.Combobox(gor, state="readonly", width=46)
    saved_cb.set("Load a ground battle I made…")
    saved_cb.pack(side="left", padx=(8, 0))
    del_btn = ttk.Button(gor, text="Delete all mine")
    del_btn.pack(side="left", padx=(6, 0))
    ui.section(side, "Battle recorder")
    recf = ttk.Frame(side); recf.pack(fill="x")
    rec = Recorder(os.path.join(getattr(mw, "HERE", "."), "Battle logs"))
    rec_txt = tk.StringVar(value="Saves the game's own telemetry during a battle, to check afterwards what happened.")
    rec_btn = ttk.Button(recf, text="Start recording")

    def rec_toggle():
        rec_btn.configure(text="Stop recording" if rec.toggle() else "Start recording")
        rec_tick()

    def rec_tick():
        if rec.status:
            rec_txt.set(rec.status)
            rec_lbl.configure(foreground="#ff6b6b" if "NO UNIT" in rec.status or "EMPTY" in rec.status else "#8d9099")
        if not rec.on:
            rec_btn.configure(text="Start recording")  # also after it stopped by itself at the mission's end
        if rec.on or not rec.status.startswith(("Saved", "Nothing")):  # keep going until the file is closed
            parent.after(1000, rec_tick)
    rec_btn.configure(command=rec_toggle)
    rec_btn.pack(anchor="w")
    rec_lbl = ttk.Label(recf, textvariable=rec_txt, foreground="#8d9099", wraplength=SIZE, justify="left")
    rec_lbl.pack(anchor="w", pady=(2, 0))
    ui.section(side, "Messages")
    log = tk.Text(side, height=7, width=38, wrap="word", state="disabled", font=("Segoe UI", 9))
    log.pack(fill="both", expand=True, pady=(0, 2))

    def sync_state(changed=None):
        # one of the three is always on: without matching, a BR or a preset has to say who fights
        if not auto.get() and not use_br.get() and not use_preset.get():
            (use_preset if changed is auto else auto).set(True)
        for c in (br_chk, pr_chk):
            c.configure(state="disabled" if auto.get() else "normal")
        preset_cb.configure(state="readonly" if use_preset.get() and not auto.get() else "disabled")
        br_cb.configure(state="readonly" if use_br.get() and not auto.get() else "disabled")
        if auto.get():  # the Matching choice only shows with "Match my tank"
            match_row.pack(fill="x", pady=1, after=auto_row)
        else:
            match_row.pack_forget()
        for cb in nat_rows:
            cb.configure(state="normal" if custom.get() else "disabled")
        if mode_cb.current() == 1:
            cap.pack(fill="x")
        else:
            cap.pack_forget()
    sync_state()

    def say(msg):
        log.configure(state="normal"); log.delete("1.0", "end"); log.insert("end", msg); log.configure(state="disabled")

    def view_box(V):
        """The world box a preview canvas shows: P["box"] (the square round both bases and the points) at its zoom,
        round its centre, stretched to the canvas' shape."""
        b = P["box"]
        cx, cz = V["c"] or ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        m = (b[2] - b[0]) / V["zoom"] / min(V["w"], V["h"])  # metres a pixel
        return cx - V["w"] / 2 * m, cz - V["h"] / 2 * m, cx + V["w"] / 2 * m, cz + V["h"] / 2 * m

    def w2c(V, x, z):
        b = view_box(V)
        return (x - b[0]) / (b[2] - b[0]) * V["w"], (b[3] - z) / (b[3] - b[1]) * V["h"]

    def c2w(V, px, py):
        b = view_box(V)
        return b[0] + px / V["w"] * (b[2] - b[0]), b[3] - py / V["h"] * (b[3] - b[1])

    def saved_layout(dst):  # 2 Dec: was saved(), shadowed by the saved = [] list below (preview crashed)
        return mw.load_app_settings().get("ground_layout", {}).get(dst, {})

    def save(dst):
        all_ = mw.load_app_settings().get("ground_layout", {})
        all_[dst] = {"bases": P["bases"], "pts": [list(p) for p in P["pts"]]}
        mw.save_app_settings(ground_layout=all_)

    def picture(dst):
        """The map's pictures, sharpest first: [(box, PIL image)] (read once per map)."""
        if not P["pic"] or P["pic"][0] != dst:
            views = sorted(mw.MAPS[dst].get("views", []), key=lambda v_: (v_["box"][2] - v_["box"][0]))
            P["pic"] = (dst, [(v_["box"], Image.open(io.BytesIO(mw.read_pack(v_["img"]))).convert("RGB")) for v_ in views])
        return P["pic"][1]

    def draw_bg(V):
        """The map under the canvas: cut from the sharpest picture that covers its middle (sub-pixel exact, so a
        zoomed-in view lines up), with the game's navmesh drawn over it in green (where AI tanks can drive)."""
        dst = P["key"][0]
        vb = view_box(V)
        key = (dst, tuple(round(q, 2) for q in vb), V["w"], V["h"], show_nav.get())
        if key != V["bgkey"]:
            mx, mz = (vb[0] + vb[2]) / 2, (vb[1] + vb[3]) / 2
            pics = picture(dst)
            box, img = next(((b_, i_) for b_, i_ in pics if b_[0] <= mx <= b_[2] and b_[1] <= mz <= b_[3]), pics[-1])
            W, H = img.size
            ext = ((vb[0] - box[0]) / (box[2] - box[0]) * W, (box[3] - vb[3]) / (box[3] - box[1]) * H,
                   (vb[2] - box[0]) / (box[2] - box[0]) * W, (box[3] - vb[1]) / (box[3] - box[1]) * H)
            out = img.transform((V["w"], V["h"]), Image.EXTENT, ext, Image.BILINEAR)
            nav = nav_mask(dst, mw, vb, V["w"], V["h"]) if show_nav.get() else None
            if nav:
                tint = Image.new("RGB", out.size, (70, 230, 110))
                out = Image.composite(tint, out, nav.point(lambda q: 70 if q else 0))
            # 29 Dec (Dani: "see the map's limits"): where tanks may go (Layout.box) - darker outside, a white line on it
            lim = P["lay"].box
            (lx0, ly1), (lx1, ly0) = w2c(V, lim[0], lim[1]), w2c(V, lim[2], lim[3])
            inside = Image.new("L", out.size, 0)
            ImageDraw.Draw(inside).rectangle([lx0, ly0, lx1, ly1], fill=255)
            out = Image.composite(out, out.point(lambda q: q * 2 // 5), inside)
            ImageDraw.Draw(out).rectangle([lx0, ly0, lx1, ly1], outline=(255, 255, 255), width=2)
            V["photo"], V["bgkey"] = ImageTk.PhotoImage(out), key
        V["cv"].delete("bg")
        V["cv"].create_image(0, 0, anchor="nw", image=V["photo"], tags="bg")
        V["cv"].tag_lower("bg")

    def draw_route(V, r_):
        crossed, pts = r_[0], r_[1]
        c_ = V["cv"]
        c_.create_line(*[q for p in pts for q in w2c(V, *p)], fill="#ff9f40" if crossed else "#8ecbff", width=2, tags="route")
        c_.tag_raise("mark")

    def draw_marks(V):
        """Bases, capture points and the straight lines between them (the direct order a tank is given)."""
        lay, c_ = P["lay"], V["cv"]
        c_.delete("mark")
        bases = P["bases"] or [(lay.x0, lay.z0), (lay.ex, lay.ez)]
        for b_, goal_ in P["jobs"]:
            w = P["wet_line"].get((b_, goal_), False)
            c_.create_line(*w2c(V, *b_), *w2c(V, *goal_), fill="#ff9f40" if w else "#cfd8e3", dash=(4, 3),
                           width=2 if w else 1, tags="mark")
        for (x, z), col, lab in zip(bases, ("#4da6ff", "#ff5050"), ("You", "Enemy")):
            cx, cy = w2c(V, x, z)
            bad = not P["good"].get((x, z), True)  # 29 Dec: was a red fill - no different from the enemy's own red
            c_.create_oval(cx - 7, cy - 7, cx + 7, cy + 7, fill=col, outline="#ffe14d" if bad else "black",
                           width=3 if bad else 1, tags="mark")
            if bad:
                c_.create_line(cx - 6, cy - 6, cx + 6, cy + 6, fill="black", width=3, tags="mark")
                c_.create_line(cx - 6, cy + 6, cx + 6, cy - 6, fill="black", width=3, tags="mark")
            c_.create_text(cx, cy - 11, text=lab + (" - can't go here" if bad else ""),
                           anchor="se" if cx > V["w"] - 70 else "sw" if cx < 70 else "s",
                           fill="#ffe14d" if bad else col, font=("Segoe UI", 9, "bold"), tags="mark")
        for i, (x, z) in enumerate(P["pts"]):
            cx, cy = w2c(V, x, z)
            col = "#ffe14d" if P["good"].get((x, z), True) else "#ff2d2d"
            c_.create_oval(cx - 9, cy - 9, cx + 9, cy + 9, outline=col, width=2, tags="mark")
            c_.create_text(cx, cy, text=LETTERS[i], fill=col, font=("Segoe UI", 9, "bold"), tags="mark")

    def spawn_plan():
        """The layout's start and respawn spots for the team sizes set now (None while a size box is empty or
        the teams don't fit), and how many of them are by a wall."""
        try:
            plan = P["lay"].spawn_plan(max(1, int(allies.get())) - 1, max(1, int(enemies.get())))
        except (RuntimeError, ValueError, tk.TclError):
            return None, 0
        return plan, len(P["lay"].loose)

    def loose_note():
        n = spawn_plan()[1] if P["lay"] and show_spawn.get() else 0
        return " %d spawn spot%s by a wall (yellow) - move that base if tanks get stuck." % (n, " is" if n == 1 else "s are") if n else ""

    def spawn_changed():
        """A team size changed: the dots and the 'by a wall' count follow."""
        redraw_all(bg=False)
        pv_txt.set(re.sub(r" \d+ spawn spots? (is|are) by a wall \(yellow\)[^.]*\.", "", pv_txt.get()) + loose_note())

    def draw_spawns(V):
        """30 Dec: where every AI tank starts (dot, with its slot number once zoomed in) and respawns (ring), in
        its team's colour; yellow outline = by a wall (nothing clear was near)."""
        c_ = V["cv"]
        c_.delete("spawn")
        plan = spawn_plan()[0] if show_spawn.get() else None
        if not plan:
            return
        loose = set(P["lay"].loose)
        zoomed = abs(w2c(V, 100, 0)[0] - w2c(V, 0, 0)[0]) >= 60  # 20 m between tanks = 12 px and more
        for army, col in ((1, "#8ecbff"), (2, "#ff9a9a")):
            starts, re_ = plan[army]
            for x, z in re_:
                cx, cy = w2c(V, x, z)
                c_.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, outline="#ffe14d" if (x, z) in loose else col,
                               width=2 if (x, z) in loose else 1, tags="spawn")
            for i, (x, z, grp_) in enumerate(starts):
                cx, cy = w2c(V, x, z)
                c_.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill=col, outline="#ffe14d" if (x, z) in loose else "black",
                               width=2 if (x, z) in loose else 1, tags="spawn")
                if zoomed:
                    c_.create_text(cx, cy - 9, text=str(i + 1), fill=col, font=("Segoe UI", 8, "bold"), tags="spawn")
        c_.tag_raise("mark")

    def redraw(V, bg=True):
        if not P["lay"] or not P["box"]:
            return
        if bg:
            draw_bg(V)
        V["cv"].delete("route")
        for r_ in P["routes"]:
            draw_route(V, r_)
        draw_chokes(V)
        draw_spawns(V)
        draw_marks(V)

    def draw_chokes(V):
        """13 Dec: each side's chokepoints (diamonds in its colour), worked out once its routes are all in."""
        c_ = V["cv"]
        c_.delete("choke")
        if not show_choke.get():
            return
        for side, (sc, x, z, w) in P.get("chokes", []):
            cx, cy = w2c(V, x, z)
            col = "#4da6ff" if side == 0 else "#ff5050"
            c_.create_polygon(cx, cy - 8, cx + 8, cy, cx, cy + 8, cx - 8, cy, fill="", outline=col, width=2, tags="choke")
        c_.tag_raise("mark")

    def redraw_all(bg=True):
        for V in VIEWS:
            redraw(V, bg)

    def check_marks():
        """Which bases / points stand on good ground (red when not) - worked out once per move, not per redraw."""
        lay = P["lay"]
        bases = P["bases"] or [(lay.x0, lay.z0), (lay.ex, lay.ez)]
        P["good"] = {b_: lay.near(b_[0], b_[1], 60) is not None for b_ in bases}
        P["good"].update({p: lay.point_ok(*p) for p in P["pts"]})

    def fit_views():
        for V in VIEWS:
            V.update(zoom=1.0, c=None)
        redraw_all()

    def preview(changed=False, reset=False):
        dst, spot = get_map()
        note = ""
        for V in VIEWS:
            V["cv"].delete("all")
        if not dst:
            pv_txt.set("Pick a map on the Map Writer tab."); return
        try:
            n = max(1, min(5, int(n_points.get()))) if mode_cb.current() == 1 else 0
            key = (dst, spot, int(distance.get()), n)
            if reset:
                P.update(bases=None, pts=[])
                save(dst)
            elif P["key"] is None or key[0] != P["key"][0]:  # another map: what was set up for it last time
                sv = saved_layout(dst)
                P.update(bases=sv.get("bases"), pts=[tuple(p) for p in sv.get("pts", [])])
            if P["bases"]:  # tuples (saved settings give lists): they are looked up by value
                P["bases"] = [tuple(b_) for b_ in P["bases"]]
            if key != P["key"] or reset or changed or P["lay"] is None:
                try:
                    lay = Layout(dst, spot, key[2], n, mw, P["bases"])
                except RuntimeError:
                    if not P["bases"]:
                        raise
                    # 29 Dec: bases saved earlier that can't stand there (any more) - not an empty preview
                    P["bases"] = None
                    lay = Layout(dst, spot, key[2], n, mw, None)
                    note = " The saved base positions don't fit this map any more: back to the automatic ones."
                P.update(key=key, lay=lay, pts=(list(P["pts"]) + (lay.points[len(P["pts"]):] if len(P["pts"]) < n else []))[:n])
                if note:
                    save(dst)
        except (RuntimeError, ValueError, tk.TclError) as ex:
            P.update(key=None, lay=None); pv_txt.set(str(ex)); return
        lay = P["lay"]
        if not mw.MAPS[dst].get("views"):
            pv_txt.set("No map picture for this map."); return
        bases = P["bases"] or [(lay.x0, lay.z0), (lay.ex, lay.ez)]
        if reset or P["fitkey"] != P["key"]:
            # a square around both bases and the points; zoom and pan start over
            xs = [b[0] for b in bases] + [p[0] for p in P["pts"]]
            zs = [b[1] for b in bases] + [p[1] for p in P["pts"]]
            half = max(max(xs) - min(xs), max(zs) - min(zs)) / 2 + max(300.0, lay.gap * 0.3)
            mx, mz = (max(xs) + min(xs)) / 2, (max(zs) + min(zs)) / 2
            P.update(box=[mx - half, mz - half, mx + half, mz + half], fitkey=P["key"])
            for V in VIEWS:
                V.update(zoom=1.0, c=None)
        # the AI's way there: over the game's navmesh (the straight line stays as the direct order the tank would
        # take); orange = that route runs through water, which AI tanks still cross
        P["jobs"] = [(b_, goal_) for b_ in bases for goal_ in (P["pts"] or [bases[1] if b_ is bases[0] else bases[0]])]
        P["wet_line"] = {j: lay.crosses_water(*j) for j in P["jobs"]}
        wet = sum(P["wet_line"].values())
        check_marks()
        P["gen"], P["wet"], P["routes"], P["chokes"] = P.get("gen", 0) + 1, wet, [], []
        redraw_all()
        todo = [(b_, goal_, k, w_) for b_, goal_ in P["jobs"] for w_ in [bytearray(road_grid(dst, mw) ** 2)] for k in range(3)]
        gen = P["gen"]

        def draw_routes():  # one route per go, so the window stays usable while the router catches up
            if gen != P["gen"] or not todo:
                return
            if P.get("busy"):  # 15 Dec: a battle is being created in the background - the router is taken
                parent.after(200, draw_routes); return
            b_, goal_, k, w_ = todo.pop(0)  # three branches per way: the team spreads over them
            r = None if P["drag"] else pick_route(dst, mw, b_, goal_, w_, k, branch=k)  # not while a base is dragged
            if r and gen == P["gen"]:
                crossed = any(lay.wet(x, z) for x, z in r[0][::8])
                P["wet"] = P.get("wet", 0) or crossed
                P["routes"].append((crossed, r[0], 0 if b_ == bases[0] else 1, goal_))
                for V in VIEWS:
                    draw_route(V, P["routes"][-1])
            if not todo and gen == P["gen"]:  # all in: each side's chokepoints, from its routes to each goal
                P["chokes"] = []
                for side in (0, 1):
                    goals = {}
                    for r_ in P["routes"]:
                        if r_[2] == side:
                            goals.setdefault(r_[3], []).append(r_[1])
                    P["chokes"] += [(side, c) for c in chokepoints(dst, mw, list(goals.values()), bases + list(P["pts"]))]
                for V in VIEWS:
                    draw_chokes(V)
            if not todo and P.get("wet") and "Orange" not in pv_txt.get():
                pv_txt.set(pv_txt.get() + " Orange = that route runs through water (AI tanks drive across it).")
            if todo and gen == P["gen"]:
                parent.after(1, draw_routes)
        if P["jobs"]:
            parent.after(1, draw_routes)
        gap = math.hypot(bases[1][0] - bases[0][0], bases[1][1] - bases[0][1])
        pv_txt.set("%.1f km apart. Drag the bases%s (crossed out or red = can't go there). White line = the edge of the "
                   "battle area. Wheel = zoom, drag the map = move it. "
                   "Diamonds = chokepoints (a team's routes squeeze through), in its colour. "
                   "Dots = where the AI tanks start, rings = where they respawn.%s%s%s%s" %
                   (gap / 1000, " and points" if P["pts"] else "", " Moved bases win over the spot until Reset." if P["bases"] else "",
                    " Orange = the route runs through water (AI tanks drive across it)." if wet else "",
                    loose_note(), note))

    def handles(V):  # what can be dragged: ("base", 0/1) and ("pt", i), with their canvas positions
        lay = P["lay"]
        bases = P["bases"] or [(lay.x0, lay.z0), (lay.ex, lay.ez)]
        return [(("base", i), w2c(V, *b)) for i, b in enumerate(bases)] + [(("pt", i), w2c(V, *p)) for i, p in enumerate(P["pts"])]

    def press(V, e):
        P["drag"] = P["pan"] = None
        if P["lay"] and P["box"] and not P.get("busy"):  # (no dragging while a battle is being created)
            P["drag"] = next((h for h, (cx, cy) in handles(V) if math.hypot(cx - e.x, cy - e.y) < 12), None)
            P["was"] = list(P["bases"]) if P["bases"] else None  # where the bases were, for a drop on bad ground
            if P["drag"] and P["drag"][0] == "base" and not P["bases"]:
                P["bases"] = [(P["lay"].x0, P["lay"].z0), (P["lay"].ex, P["lay"].ez)]
            if P["drag"]:  # the routes are out of date from here: gone until the drop
                P["gen"], P["routes"], P["chokes"] = P.get("gen", 0) + 1, [], []
                for V_ in VIEWS:
                    V_["cv"].delete("route")
                    V_["cv"].delete("choke")
            else:  # not on a base or point: move the map
                P["pan"] = (V, e.x, e.y, e.x, e.y)

    def motion(V, e):
        if P["drag"]:
            kind, i = P["drag"]
            p = c2w(V, min(max(e.x, 0), V["w"]), min(max(e.y, 0), V["h"]))
            if kind == "base":
                old = P["bases"][i]
                P["bases"][i] = p
                P["jobs"] = [(p if b_ == old else b_, g_) for b_, g_ in P["jobs"]]
            else:
                old = P["pts"][i]
                P["pts"][i] = p
                P["jobs"] = [(b_, p if g_ == old else g_) for b_, g_ in P["jobs"]]
            P["good"][p] = P["lay"].near(p[0], p[1], 60) is not None if kind == "base" else P["lay"].point_ok(*p)
            for V_ in VIEWS:
                draw_marks(V_)
        elif P["pan"] and P["pan"][0] is V:  # slide what's drawn; the map is cut again on release
            _, x0, y0, lx, ly = P["pan"]
            V["cv"].move("all", e.x - lx, e.y - ly)
            P["pan"] = (V, x0, y0, e.x, e.y)

    def release(V, e):
        if P["drag"]:
            moved_base, i = P["drag"][0] == "base", P["drag"][1]
            P["drag"] = None
            if moved_base and P["lay"].near(P["bases"][i][0], P["bases"][i][1], 60) is None:
                # 29 Dec: a base dropped on bad ground left the preview empty, and the spot stayed saved. Back it goes.
                P["bases"] = P.get("was")
                preview()
                pv_txt.set("%s base can't go there (water, a slope, a building, or outside the white line) - it is "
                           "back where it was. %s" % (("Your", "The enemy")[i], pv_txt.get()))
                return
            if moved_base:  # new base position: snap it to good ground through a new layout
                preview(True)
                if P["lay"]:
                    P["bases"] = [(P["lay"].x0, P["lay"].z0), (P["lay"].ex, P["lay"].ez)]
            save(P["key"][0] if P["key"] else get_map()[0])
            preview()
        elif P["pan"] and P["pan"][0] is V:
            _, x0, y0, _, _ = P["pan"]
            P["pan"] = None
            if (x0, y0) != (e.x, e.y):
                b = view_box(V)
                m = (b[2] - b[0]) / V["w"]
                cx, cz = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
                V["c"] = (cx - (e.x - x0) * m, cz + (e.y - y0) * m)
                redraw(V)

    def wheel(V, e, up=None):
        """Zoom in / out by a quarter, keeping the ground under the mouse where it is (up to 0.25 m a pixel)."""
        if not P["lay"] or not P["box"] or P["drag"]:
            return
        up = (e.delta > 0) if up is None else up
        b = P["box"]
        lim = P["lay"].box  # 29 Dec: out as far as the whole battle area (was: never wider than the first view)
        out = min(1.0, (b[2] - b[0]) / (1.15 * max(lim[2] - lim[0], lim[3] - lim[1])))
        z = max(out, min(V["zoom"] * (1.25 if up else 0.8), (b[2] - b[0]) / min(V["w"], V["h"]) / 0.25))
        wx, wz = c2w(V, e.x, e.y)
        V["zoom"] = z
        nb = view_box(V)  # same centre, new zoom: shift so (wx, wz) is back under the mouse
        m = (nb[2] - nb[0]) / V["w"]
        V["c"] = (wx - (e.x - V["w"] / 2) * m, wz + (e.y - V["h"] / 2) * m)
        if z == 1.0:
            V["c"] = None
        redraw(V)

    def bind_view(V):
        c_ = V["cv"]
        c_.bind("<ButtonPress-1>", lambda e: press(V, e))
        c_.bind("<B1-Motion>", lambda e: motion(V, e))
        c_.bind("<ButtonRelease-1>", lambda e: release(V, e))
        c_.bind("<MouseWheel>", lambda e: wheel(V, e))  # Windows / macOS
        c_.bind("<Button-4>", lambda e: wheel(V, e, True))  # Linux
        c_.bind("<Button-5>", lambda e: wheel(V, e, False))
    bind_view(VIEWS[0])

    def pop_out():
        """The preview in its own window - as big as you make it, with its own zoom - for placing things exactly."""
        if len(VIEWS) > 1:
            VIEWS[1]["top"].lift()
            return
        top = tk.Toplevel(parent)
        top.title("Ground Battle preview")
        top.geometry("820x820")
        top.configure(bg="#10141a")
        c_ = tk.Canvas(top, width=820, height=820, bg="#10141a", highlightthickness=0)
        c_.pack(fill="both", expand=True)
        V = {"cv": c_, "w": 820, "h": 820, "zoom": 1.0, "c": None, "photo": None, "bgkey": None, "top": top}
        VIEWS.append(V)
        bind_view(V)

        def resized(e):
            if (e.width, e.height) != (V["w"], V["h"]) and e.width > 50 and e.height > 50:
                V.update(w=e.width, h=e.height)
                if V.get("after"):
                    top.after_cancel(V["after"])
                V["after"] = top.after(120, lambda: redraw(V))
        c_.bind("<Configure>", resized)

        def closed():
            if V in VIEWS:
                VIEWS.remove(V)
            top.destroy()
        top.protocol("WM_DELETE_WINDOW", closed)
        redraw(V)

    def show_me():
        try:
            k = mw.player_vehicle(wt.get(), "ask3lad_ground_player")
            p = TANKS.get(k)
            me_txt.set("Your tank: %s" % ("%s (%s, BR %.1f)" % (p["name"], NAME.get(p["nation"], p["nation"]), p["br"]) if p else k))
        except Exception:
            me_txt.set("Your tank: unknown (Apply in Ask3lad's app first)")
        preview()
    show_me()
    parent.bind("<Visibility>", lambda e: show_me())

    def create():
        dst, spot = get_map()
        if not dst:
            say("Pick a map on the Map Writer tab first (and optionally click your spawn spot)."); return
        try:
            cfg = {"auto": auto.get(), "match": match_cb.current(), "preset": preset_cb.current(),
                   "br": BR_STEPS[br_cb.current()], "use_br": use_br.get(), "use_preset": use_preset.get(), "allies": max(1, int(allies.get())),
                   "enemies": max(1, int(enemies.get())), "skill": ACE, "respawn": respawn.get(),
                   "lineup": max(1, min(5, int(line.get()))), "td": td.get(), "spaa": spaa.get(), "fair": fair_v.get(),
                   "scout_ai": bool(scout_v.get()),
                   "repair_key": max(0, min(8, int(repair_key.get()))), "slow_key": max(0, min(8, int(slow_key.get()))),
                   "repair_real": bool(repair_real.get()),
                   "sam_red": max(0, min(2, int(sam_red.get()))), "sam_blue": max(0, min(2, int(sam_blue.get()))),
                   "distance": min(5000, max(300, int(distance.get()))), "mode": mode_cb.current(),
                   "points": max(1, min(5, int(n_points.get()))), "tickets": max(10, int(n_tickets.get())), "ticket_bar": bar_v.get(),
                   "cas_blue": max(0, min(8, int(cas_blue.get()))), "cas_red": max(0, min(8, int(cas_red.get()))),
                   "interceptors_blue": max(0, min(8, int(interceptors_blue.get()))),
                   "interceptors_red": max(0, min(8, int(interceptors_red.get()))), "ambience": amb_cb.current(),
                   "amb_heli": bool(amb_heli.get())}
        except (ValueError, tk.TclError):
            say("Team sizes, aircraft, lineup, distance, points and tickets must be numbers."); return
        if cfg["slow_key"] and cfg["slow_key"] == cfg["repair_key"]:
            say("The repair key and the slow motion key need different radio messages (or 0 for one of them)."); return
        my_n = [n for n, _ in NATIONS if mine_v[n].get()]
        en_n = [n for n, _ in NATIONS if theirs_v[n].get()]
        if custom.get():
            if not my_n or not en_n:
                say("Tick at least one nation for each team (or untick 'Choose the nations myself')."); return
            cfg.update(my_nations=my_n, enemy_nations=en_n)
        mw.save_app_settings(ground_battle=dict(cfg, custom_nations=custom.get(), my_nations=my_n, enemy_nations=en_n))
        cfg.update(get_sky())
        preview()
        pts, bases = (P["pts"], P["bases"]) if P["key"] and P["key"][0] == dst else (None, None)
        # 15 Dec (Dani: "I don't want them thinking that the app froze"): the battle is built in the background,
        # with a turning circle on the preview(s) meanwhile (ui.busy_run). One build at a time; the preview takes
        # no dragging and plans no routes meanwhile (P["busy"]), so the two don't share the router.
        import applog, time
        t0, folder = time.time(), wt.get()
        saved_cfg = dict(cfg, custom_nations=custom.get(), my_nations=my_n, enemy_nations=en_n)
        applog.log("Ground Battle build: map %s, spot %s, bases %s, points %s, settings %s" % (dst, spot, bases, pts, json.dumps(cfg, default=str)))
        P["busy"] = True
        go.configure(state="disabled")
        say("Creating the battle...")
        try:
            out, label, a, e = ui.busy_run(parent, [V["cv"] for V in VIEWS],
                                           lambda: build_battle(folder, dst, spot, cfg, mw, pts or None, bases))
        except tk.TclError:
            return  # the program was closed meanwhile
        except Exception as ex:
            applog.error("Ground Battle build (%s)" % dst)
            say("Nothing written: %s" % ex); return
        finally:
            P["busy"] = False
            try:
                go.configure(state="normal")
            except tk.TclError:
                pass
        applog.log("Ground Battle build: done in %.1f s -> %s" % (time.time() - t0, out))
        try:  # how it was made, for "Load a ground battle I made"
            with open(out[:-4] + SAVED_EXT, "w", encoding="utf-8") as fh:
                json.dump({"map": dst, "spot": spot, "bases": P["bases"], "pts": P["pts"], "cfg": saved_cfg}, fh)
        except OSError:
            pass
        list_saved()
        say("Saved: %s\n%s\n\nYour team: %s\n\nEnemies: %s\n\n"
            'In game: Single missions > User missions > "Map Writer - Ground Battle (%s)"\n'
            "Each Create picks a new random mix of tanks and aircraft." % (out, label, a, e, mw.MAPS[dst]["label"]))
    go.configure(command=create)

    saved = []

    def list_saved():
        """Your ground battles (newest first), from the settings saved next to each one."""
        p = os.path.join(wt.get(), "UserMissions", mw.OUT_FOLDER)
        saved.clear()
        names = []
        files = [os.path.join(p, f) for f in os.listdir(p) if f.endswith(SAVED_EXT)] if os.path.isdir(p) else []
        import time
        for f in sorted(files, key=os.path.getmtime, reverse=True):
            try:
                with open(f, encoding="utf-8") as fh:
                    st_ = json.load(fh)
            except (OSError, ValueError):
                continue
            if st_.get("map") in mw.MAPS:
                saved.append(st_)
                c = st_.get("cfg", {})
                names.append("%s - %s  (%s)" % (MODES[c.get("mode", 0)], mw.MAPS[st_["map"]]["label"],
                                                time.strftime("%d %b %H:%M", time.localtime(os.path.getmtime(f)))))
        saved_cb.configure(values=names or ["(no ground battles yet)"])

    def load_saved(_=None):
        """Put a ground battle you made back in the tab (and its map, spot and sky on the Map Writer tab).
        "Create ground battle" then overwrites it."""
        i = saved_cb.current()
        saved_cb.set("Load a ground battle I made…")
        if i < 0 or i >= len(saved):
            return
        st_, c = saved[i], saved[i].get("cfg", {})
        match_cb.current(1 if c.get("match") == 1 else 0)
        for var, key in ((auto, "auto"), (custom, "custom_nations"), (respawn, "respawn"), (td, "td"), (spaa, "spaa"),
                         (fair_v, "fair"), (bar_v, "ticket_bar"), (scout_v, "scout_ai"),
                         (allies, "allies"), (enemies, "enemies"), (line, "lineup"), (distance, "distance"),
                         (n_points, "points"), (n_tickets, "tickets"), (cas_blue, "cas_blue"), (cas_red, "cas_red"),
                         (interceptors_blue, "interceptors_blue"), (interceptors_red, "interceptors_red"),
                         (repair_key, "repair_key"), (slow_key, "slow_key"), (repair_real, "repair_real"), (amb_heli, "amb_heli"),
                         (sam_red, "sam_red"), (sam_blue, "sam_blue")):
            if key in c:
                var.set(c[key])
        for cb, key in ((preset_cb, "preset"), (mode_cb, "mode"), (amb_cb, "ambience")):
            if key in c:
                cb.current(c[key])
        if c.get("br") in BR_STEPS:
            br_cb.current(BR_STEPS.index(c["br"]))
        use_br.set(c.get("use_br", c.get("br") is not None)); use_preset.set(c.get("use_preset", True))
        for n, _ in NATIONS:
            mine_v[n].set(n in c.get("my_nations", [])); theirs_v[n].set(n in c.get("enemy_nations", []))
        sync_state()
        if select_map:
            select_map(st_["map"], st_.get("spot"), c.get("env"), c.get("weather"))
        P.update(key=None, bases=[tuple(b) for b in st_["bases"]] if st_.get("bases") else None,
                 pts=[tuple(p) for p in st_.get("pts") or []])
        all_ = mw.load_app_settings().get("ground_layout", {})  # so the preview keeps them
        all_[st_["map"]] = {"bases": P["bases"], "pts": [list(p) for p in P["pts"]]}
        mw.save_app_settings(ground_layout=all_)
        P["key"] = (st_["map"], None, None, None)  # same map: preview keeps the loaded bases / points
        preview(True)
        say("Loaded the %s on %s. Change anything and press Create ground battle to update it."
            % (MODES[c.get("mode", 0)].lower(), mw.MAPS[st_["map"]]["label"]))
    saved_cb.bind("<<ComboboxSelected>>", load_saved)

    def delete_all():
        """Delete every ground battle you made (mission + its saved settings). Other Map Writer missions stay."""
        from tkinter import messagebox
        p = os.path.join(wt.get(), "UserMissions", mw.OUT_FOLDER)
        files = [f for f in os.listdir(p) if f.startswith("mw_groundbattle_")
                 and (f.endswith(".blk") or f.endswith(SAVED_EXT))] if os.path.isdir(p) else []
        n = sum(f.endswith(".blk") for f in files)
        if not files:
            messagebox.showinfo("Ground Battle", "No ground battles to delete.")
        elif messagebox.askyesno("Ground Battle", "Delete %d ground battle(s)? This can't be undone." % n):
            for f in files:
                try:
                    os.remove(os.path.join(p, f))
                except OSError:
                    pass
            list_saved()
    del_btn.configure(command=delete_all)
    saved_cb.bind("<Button-1>", lambda e: list_saved(), add="+")
    list_saved()
