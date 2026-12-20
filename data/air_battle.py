"""Air Battle tab for the Ask3lad Map Writer: you plus AI allies against an AI enemy team.

Builds a mission from Ask3lad's Air Duel mission (his app rewrites it on every Apply, so your aircraft and
loadout are always current), on the map and spot picked in the Map Writer tab. The AI aircraft, their
nations, battle ratings, jet/prop and loadouts come from battle.json, made from the game files.
"""
import io, json, math, os, random, re, sys

HERE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
DUEL = "ask3lad_testdrive_air_duel.blk"
NATIONS = [("usa", "USA"), ("germany", "Germany"), ("ussr", "USSR/Russia"), ("britain", "Britain"),
           ("japan", "Japan"), ("china", "China"), ("italy", "Italy"), ("france", "France"),
           ("sweden", "Sweden"), ("israel", "Israel")]
NAME = dict(NATIONS)
NATO = ["usa", "britain", "germany", "france", "italy"]

# Eras: which aircraft fit. "props" = no jets, "jets" = only jets, "late_ww2" = props plus the jets that flew
# in WW2 (Germany, Britain, Japan), "mixed" = both (Korea).
# jets that flew in WW2 (by name, so post-war Sabres etc. in the same trees stay out); they may sit up to
# 1.0 BR above the era's props
WW2_JETS = ("Me 262", "Me 163", "He 162", "Ar 234", "Ho 229", "Meteor F Mk 3", "Kikka")


def ww2_jet(v):
    return v["name"].startswith(WW2_JETS)
# label, your nations, enemy nations, BR range, era rule, preferred theater tag. No helicopters (6 Dec, Dani: AI
# helicopters don't last - Ground Battle saw them go down within ~30 s of every spawn, 12 Nov)
PRESETS = [
    ("Early war 1936-40, biplanes and first monoplanes (any nations)", None, None, (1.0, 2.0), "props", None),
    ("Battle of Britain 1940: Britain vs Germany", ["britain"], ["germany"], (1.7, 3.7), "props", "britain"),
    ("Mediterranean 1940-43: Britain/USA vs Italy/Germany", ["britain", "usa"], ["italy", "germany"], (2.0, 4.7), "props", "mediterranean"),
    ("Eastern Front 1941-45: USSR vs Germany", ["ussr"], ["germany"], (2.0, 5.7), "props", "eastern_front"),
    ("Pacific 1941-45: USA/Britain vs Japan", ["usa", "britain"], ["japan"], (2.0, 5.7), "props", "pacific"),
    ("Western Front 1944-45: USA/Britain vs Germany", ["usa", "britain"], ["germany"], (4.3, 6.7), "late_ww2", "western_front"),
    ("Korea 1950-53: USA/Britain vs USSR/China", ["usa", "britain"], ["ussr", "china"], (6.0, 8.7), "mixed", None),
    ("Vietnam 1965-73: USA vs USSR/China", ["usa"], ["ussr", "china"], (9.0, 10.7), "jets", None),
    ("Cold War 1970s-80s: NATO vs USSR", NATO, ["ussr"], (10.7, 12.7), "jets", None),
    ("Gulf War 1991: USA/Britain/France vs Iraq (Soviet jets)", ["usa", "britain", "france"], ["ussr"], (11.0, 13.3), "jets", None),
    ("Modern: NATO vs Russia/China", NATO, ["ussr", "china"], (13.0, 15.0), "jets", None),
]
# usual opponents, for "match my aircraft": WW2 sides, then post-war blocs
WW2_SIDES = {"usa": (["usa", "britain"], ["germany", "japan", "italy"]),
             "britain": (["britain", "usa"], ["germany", "italy", "japan"]),
             "ussr": (["ussr"], ["germany"]), "germany": (["germany", "italy"], ["britain", "usa", "ussr"]),
             "japan": (["japan"], ["usa", "britain"]), "italy": (["italy", "germany"], ["britain", "usa"]),
             "france": (["france", "britain"], ["germany", "italy"]), "china": (["china", "usa"], ["japan"]),
             "sweden": (["sweden"], ["ussr"]), "israel": (["israel"], ["italy", "germany"])}
POSTWAR_SIDES = {n: ([n] + [m for m in NATO if m != n][:2], ["ussr", "china"]) for n in NATO + ["japan", "sweden", "israel"]}
POSTWAR_SIDES.update({"ussr": (["ussr"], ["usa", "britain", "germany", "france"]),
                      "china": (["china"], ["usa", "britain", "japan"])})
MATCHING = ["By BR", "Historical"]  # 6 Dec: like Ground Battle (Historical = aircraft in service by your aircraft's year)
SKILLS = [("Rookie", "ROOKIE", 2), ("Normal", "NORMAL", 4), ("Veteran", "VETERAN", 4), ("Ace", "ACE", 5)]
MISSILES = [("All missiles", "all"), ("IR missiles only", "ir"), ("Guns only", "guns")]


def load_data():
    p = next((q for q in (os.path.join(HERE, "battle.json"), os.path.join(HERE, "data", "battle.json"))
              if os.path.isfile(q)), "battle.json")
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"aircraft": {}}


DATA = load_data()


def ai_planes(aircraft):
    """The aircraft the AI may get. Not the 'nt_' ones: the game's nuclear event copies (B-52H and Tu-95M with an
    atom bomb as their only load, F-4E / A-7E with B61, MiG-23MLD / Su-24M with RN-28 / RN-40) - a B-52 wiped a whole
    Ground Battle (Poland, 21 Nov). Their normal versions stay in."""
    return {k: v for k, v in aircraft.items() if not k.startswith("nt_")}


AI_PLANES = ai_planes(DATA["aircraft"])
# 6 Dec: the BRs to pick from (the game's steps, x.0 / x.3 / x.7) up to the top the AI aircraft reach (as in Ground Battle)
BR_STEPS = [b for b in (round(i + f, 1) for i in range(1, 16) for f in (0.0, 0.3, 0.7))
            if b <= max((v["br"] for v in AI_PLANES.values()), default=14.0)]


def rule_for_br(b):
    """A chosen BR's era rule: props below 5.0, then props + WW2 jets, then Korea-style mixed, then jets."""
    return "props" if b < 5.0 else "late_ww2" if b < 7.0 else "mixed" if b < 8.7 else "jets"


def gb():
    """Ground Battle's shared pickers (Historical, Fair match, recorder). Imported when needed: it imports this file."""
    import ground_battle
    return ground_battle


# ---------------------------------------------------------------- who flies
def era_for(cfg, me, me_id=None):
    """(label, my nations, enemy nations, (lo, hi), era rule, theater[, year]) from the preset or my aircraft.
    6 Dec: a BR of my choosing with a preset (its nations, +-1.0 like the game); Historical matching adds your
    aircraft's service year as the 7th item - the teams are then picked by year (pick_team)."""
    # 20 Dec (Dani): "Pick the BR myself" and "Use a preset" are two switches, as in Ground Battle. Settings from
    # before that have neither key: a preset, with a BR of its own when one was set.
    b = cfg.get("br") if cfg.get("use_br", cfg.get("br") is not None) else None
    if not cfg["auto"] and cfg.get("use_preset", True):
        label, mine, theirs, rng, rule, theater = PRESETS[cfg["preset"]]
        if b:
            return ("BR %.1f (%.1f-%.1f), nations of: %s" % (b, b - 1.0, b + 1.0, label.split(":")[0]), mine, theirs,
                    (round(b - 1.0, 1), round(b + 1.0, 1)), rule_for_br(b), None)
        return label, mine, theirs, rng, rule, theater
    if not me:
        raise RuntimeError("Your aircraft isn't in battle.json - %s" % ("untick 'Match my aircraft' and use a preset" if cfg["auto"]
                           else "tick 'Use a preset' (its nations are needed)"))
    if not cfg["auto"] and b:  # a BR of my choosing, the nations still from my aircraft
        mine, theirs = (WW2_SIDES if b < 7.7 else POSTWAR_SIDES).get(me["nation"], ([me["nation"]], None))
        label = "BR %.1f (%.1f-%.1f), %s vs %s" % (b, b - 1.0, b + 1.0, "/".join(NAME.get(n, n) for n in mine),
                                                   "/".join(NAME.get(n, n) for n in theirs or ["anyone"]))
        return label, mine, theirs, (round(b - 1.0, 1), round(b + 1.0, 1)), rule_for_br(b), None
    if me["role"] == "heli":
        raise RuntimeError("Air Battle has no helicopters (AI helicopters don't last) - pick an aircraft in Ask3lad's app")
    br = me["br"]
    year = gb().PLANE_YEARS.get(me_id) if cfg["auto"] and cfg.get("match") == 1 and me_id else None
    if year:
        sides = WW2_SIDES if year <= 1945 else POSTWAR_SIDES
        mine, theirs = sides.get(me["nation"], ([me["nation"]], None))
        label = "Historical: %s (%d), %s vs %s" % (me["name"], year, "/".join(NAME.get(n, n) for n in mine),
                                                  "/".join(NAME.get(n, n) for n in theirs or ["anyone"]))
        return label, mine, theirs, (br - 1.0, br + 1.0), "mixed", None, year
    if me["jet"]:
        rule = "jets" if br >= 7.0 else "late_ww2"
    else:  # post-war propeller aircraft (Tu-4, Tu-95...) meet the jets of their day
        rule = "mixed" if br >= 7.7 else "late_ww2" if br >= 5.0 else "props"
    sides = WW2_SIDES if br < 7.7 else POSTWAR_SIDES
    mine, theirs = sides.get(me["nation"], ([me["nation"]], None))
    label = "Auto: around BR %.1f, %s vs %s" % (br, "/".join(NAME.get(n, n) for n in mine),
                                                 "/".join(NAME.get(n, n) for n in theirs or ["anyone"]))
    return label, mine, theirs, (br - 1.0, br + 1.0), rule, None


def fits_era(v, rule):
    if rule == "props":
        return not v["jet"]
    if rule == "jets":
        return v["jet"]
    if rule == "late_ww2":
        return not v["jet"] or ww2_jet(v)
    return True


def pick_team(nations, n, mix, era, rnd, exclude=(), ww2=False):
    """n aircraft for one side: fighters, plus attackers / bombers if ticked. Historical (7th era item = year):
    picked by service year with Ground Battle's pick_hist_air (5/10/15/25 years back, no wartime Axis after 1945)."""
    _, _, _, (lo, hi), rule, theater = era[:6]
    planes = AI_PLANES
    if len(era) > 6:
        year, hist = era[6], gb().pick_hist_air
        nb = round(n * 0.25) if mix["bombers"] and n >= 3 else 0
        na = round(n * 0.2) if mix["attackers"] and n >= 3 else 0
        extra = hist(("bomber",), nations, year, nb, rnd) + hist(("strike",), nations, year, na, rnd)
        team = hist(("fighter", "jet"), nations, year, n - len(extra), rnd) + extra
        if len(team) < n:
            raise RuntimeError("Not enough aircraft for %s in service by %d - pick other nations or use By BR"
                               % ("/".join(NAME.get(x, x) for x in nations or ["any"]), year))
        return team

    def pool(roles, widen=0.0):
        top = lambda v: hi + widen + (1.0 if rule == "late_ww2" and v["jet"] else 0.0)
        out = [k for k, v in planes.items() if v["role"] in roles and lo - widen <= v["br"] <= top(v)
               and fits_era(v, rule) and (nations is None or v["nation"] in nations)
               and not (v.get("foreign") and nations is not None) and k not in exclude
               and not (ww2 and (gb().PLANE_YEARS.get(k) or 0) > 1945)]
        if theater:  # prefer aircraft the game tags for this theater, if there are enough
            tagged = [k for k in out if theater in planes[k]["theaters"]]
            out = tagged if len(tagged) >= 3 else out
        return out

    def get(roles, count, widen_ok=True):
        if count <= 0:
            return []
        cands = pool(roles)
        for widen in (0.7, 1.5, 3.0) if widen_ok else ():  # none at all: widen a little (few types simply repeat)
            if cands:
                break
            cands = pool(roles, widen)
        rnd.shuffle(cands)
        return [cands[i % len(cands)] for i in range(count)] if cands else []

    nb = round(n * 0.25) if mix["bombers"] and n >= 3 else 0
    na = round(n * 0.2) if mix["attackers"] and n >= 3 else 0
    # no bombers / attackers in this era for these nations: those slots become fighters
    bombers, attackers = get(("bomber",), nb, False), get(("strike",), na, False)
    team = get(("fighter", "jet"), n - len(bombers) - len(attackers)) + attackers + bombers
    if len(team) < n:
        raise RuntimeError("Not enough aircraft for %s in this era - pick other nations or another preset"
                           % "/".join(NAME.get(x, x) for x in nations or ["any"]))
    return team


def lineup(first, n, rnd, year=None, fits=lambda k: True):
    """6 Dec: like a player's lineup (as in Ground Battle): the first aircraft plus n-1 others of its nation and
    kind (fighters stay fighters, bombers bombers; jet or prop as the first), up to 1.0
    BR below it. Historical: only aircraft in service then - 15 years back, 25 when that leaves too few (6 Dec
    recording: Historical F-15EX battle, 15 years gave lineups like A-10C x4 and F-16C Block 52 x3)."""
    v = AI_PLANES[first]
    kinds = {"fighter": ("fighter", "jet"), "jet": ("fighter", "jet")}.get(v["role"], (v["role"],))
    years = gb().PLANE_YEARS
    cands = []
    for back in ((15, 25) if year is not None else (0,)):
        dated = lambda k: year is None or (years.get(k) is not None and year - back <= years[k] <= year + 1)
        cands = [k for k, w in AI_PLANES.items() if w["nation"] == v["nation"] and w["role"] in kinds and w["jet"] == v["jet"]
                 and not w.get("foreign") and v["br"] - 1.0 <= w["br"] <= v["br"] and k != first and dated(k) and fits(k)]
        if len(cands) >= n - 1:
            break
    rnd.shuffle(cands)
    rest = cands[:n - 1]
    return [first] + [rest[i % len(rest)] if rest else first for i in range(n - 1)]


# ---------------------------------------------------------------- mission text helpers
def top_block(text, name):
    """(start, end) of a top-level 'name{ ... }' block."""
    m = re.search(r"(?m)^%s\{\n" % re.escape(name), text)
    if not m:
        raise RuntimeError("Ask3lad's duel mission has no '%s' section - his app changed its layout, please report it on the project's GitHub page (Issues)" % name)
    end = text.index("\n}\n", m.end()) + 3
    return m.start(), end


def children(body, indent="  "):
    """[(name, text)] of the blocks directly inside a top-level block body."""
    return [(m.group(1).strip('"'), m.group(0))
            for m in re.finditer(r"(?m)^%s(\"?[\w ]+\"?)\{\n.*?^%s\}\n" % (indent, indent), body, re.S)]


def tm(x, y, z, heading):
    """Unit matrix facing 'heading' (radians, 0 = +x)."""
    c, s = math.cos(heading), math.sin(heading)
    return "[[%.6g, 0, %.6g] [0, 1, 0] [%.6g, 0, %.6g] [%.2f, %.2f, %.2f]]" % (c, s, -s, c, x, y, z)


def armada(name, cls, preset, army, x, y, z, heading, skill, delayed=False):
    """delayed: waits off the field until a unitRespawn brings it in (lineups; the game's own missions do the same,
    e.g. poland_pe_2_chronicle's enemy_fighters_03)."""
    _, ai, sk = skill
    return f'''  armada{{
    name:t="{name}"
    tm:m={tm(x, y, z, heading)}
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
    crewSkillK:r=0
    applyAllMods:b=no

    props{{
      army:i={army}
      count:i=1
      free_distance:r=70
      floating_distance:r=50
      minimum_distance_to_earth:r=20
      altLimit:r=12000
      attack_type:t="fire_at_will"
      skill:i={sk}
      use_search_radar:b=yes
      canLeaveRouteForAtack:b=yes
      allowAntimissile:b=yes
{"      isDelayed:b=yes" + chr(10) if delayed else ""}
      plane{{
        wing_formation:t="Diamond"
        row_distances:r=3
        col_distances:r=3
        super_formation:t="Diamond"
        super_row_distances:r=1.5
        super_col_distances:r=1.5
        ai_skill:t="{ai}"
        task:t="FLY_WAYPOINT"
      }}
    }}

    way{{}}
  }}

'''


AI_WRAPPER = ('// NDX Map Writer: AI aircraft "%s" without avionics damage. Written when a mission is built; safe to delete.\r\n'
              'include ":/gameData/flightModels/%s.blk"\r\n'
              '"@delete-all:damagePartsToAvionicsPartsMapBlk":t=""\r\n'
              '"@delete-all:damagePartsToAvionicsPartsMap"{}\r\n')
# 11 Dec: an aircraft file with no fmFile line makes the game load fm/<unit class>.blk - for a wrapper that is
# fm/<wrapper name>.blk, which doesn't exist: FATAL ERROR "BLK not found: gamedata/flightModels/fm/bf 109 z-1.blk"
# (Dani, Tunisia ground battle). 154 aircraft files are like that (battle.json "fm_default", a list of every such
# file - also ones outside the AI pool, which Ask3lad's app can place): their wrapper names the file. The game reads
# fmFile from the top level with "fm/<class>" as its default (aces.exe 0x15A59F6), so where the line sits doesn't matter.
AI_WRAPPER_FM = 'fmFile:t="fm/%s.blk"\r\n'
FM_DEFAULT = set(DATA.get("fm_default", ()))


def _plain(name):
    """A display name as a file name the game takes: ASCII, lower case (the game lower-cases unit classes anyway),
    none of the characters Windows forbids."""
    import unicodedata
    n = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    n = re.sub(r'[\\/:*?"<>|\']', "", n)
    return re.sub(r"\s+", " ", n).strip(" .").lower()


def ai_names(planes, taken=()):
    """class -> the wrapper's file name = what the kill feed shows for it (9 Dec: a new unit has no name in the game's
    texts, so the feed prints its file name: "f-15e" instead of "ndx_ai_f_15e"). The same for every build: one
    class per name (a nation's copy of an aircraft gets its nation, then its class, added), never a name the game
    already uses for a file of its own (pkg_local can't replace those - the wrapper would be ignored)."""
    used, out = set(planes) | set(taken), {}
    for cls in sorted(planes, key=lambda c: (bool(planes[c].get("foreign")), c)):
        base = _plain(planes[cls].get("name") or "") or cls.replace("_", " ")
        for n in (base, "%s (%s)" % (base, planes[cls].get("nation", "ai")), "%s (%s)" % (base, cls), base + " ai",
                  "ndx_ai_" + cls):
            if n not in used:
                break
        used.add(n)
        out[cls] = n
    return out


def no_avionics(wt, text, mw):
    """9 Dec: the game shows ANY aircraft's avionics damage on the player's HUD ("Radar damaged", ...) and drops the
    player's targeting camera with it (aces.exe 0xFCEE70: no check whose aircraft it is) - with AI aircraft fighting
    in the battle, constantly. So every AI aircraft flies as a 3-line wrapper of its class: the game's own file
    included, the avionics damage map deleted (tested in game 9 Dec: include ":/..." and "@delete-all:" both work).
    The mission's armada classes are renamed and the wrappers written; on any error the mission stays as it was."""
    try:
        import loadout_fixer
        files = loadout_fixer.game_files(wt)[1]
        taken = {os.path.basename(f)[:-4] for f in files if f.endswith(".blk")}
        # 11 Dec: the game also looks up flightModels/performance/<unit class>.blk by name (speed and climb per
        # altitude, ~600 aircraft, mostly props) - a wrapper gets one that includes the game's. A missing or
        # unreadable one is just skipped by the game (aces.exe 0xDAE1AE), so this can't break a mission.
        perf = {os.path.basename(f)[:-4] for f in files if "/flightmodels/performance/" in f}
    except Exception:
        taken = perf = set()  # no list of the game's files: the names in battle.json still can't collide
    names, used = ai_names(DATA["aircraft"], taken), {}

    def swap(m):
        cls = m.group(2)
        if cls.startswith(("ask3lad_", "ndx_")) or " " in cls:  # the player's aircraft; a wrapper already
            return m.group(0)
        n = names.get(cls) or cls.replace("_", " ")
        if n == cls or (n in taken and cls not in names):
            n = "ndx_ai_" + cls
        used[cls] = n
        return m.group(1) + n + '"'
    new = re.sub(r'(  armada\{\n    name:t="[^"]*"\n    tm:m=[^\n]*\n    unit_class:t=")([^"]+)"', swap, text)
    try:
        d = os.path.join(wt, "content", "pkg_local", "gameData", "flightModels")
        os.makedirs(d, exist_ok=True)
        for cls, n in sorted(used.items()):
            with open(os.path.join(d, n + ".blk"), "w", encoding="utf-8", newline="") as f:
                f.write(AI_WRAPPER % (cls, cls) + (AI_WRAPPER_FM % cls if cls.lower() in FM_DEFAULT else ""))
            if cls.lower() in perf:
                os.makedirs(os.path.join(d, "performance"), exist_ok=True)
                with open(os.path.join(d, "performance", n + ".blk"), "w", encoding="utf-8", newline="") as f:
                    f.write('include ":/gameData/flightModels/performance/%s.blk"\r\n' % cls)
    except OSError:
        return text
    return new


def ground_group(name, block, cls, army, count, x, y, z, heading):
    """A stationary group of ground units (bomber targets). They hold fire, so they don't shoot at aircraft."""
    return f'''  {block}{{
    name:t="{name}"
    tm:m={tm(x, y, z, heading)}
    unit_class:t="{cls}"
    objLayer:i=1
    closed_waypoints:b=no
    isShipSpline:b=no
    shipTurnRadius:r=100
    weapons:t=""
    bullets0:t=""
    bullets1:t=""
    bullets2:t=""
    bullets3:t=""
    bulletsCount0:i=0
    bulletsCount1:i=0
    bulletsCount2:i=0
    bulletsCount3:i=0
    crewSkillK:r=0
    applyAllMods:b=no
    props{{
      army:i={army}
      count:i={count}
      formation_type:t="rows"
      formation_div:i=3
      formation_step:p2=12, 12
      formation_noise:p2=1, 1
      uniqueName:t=""
      attack_type:t="hold_fire"
    }}
    way{{}}
  }}

'''


def squad(name, members, x, y, z):
    rows = "".join(f'      squad_members:t="{m}"\n' for m in members)
    return f'''  squad{{
    name:t="{name}"
    tm:m=[[1, 0, 0] [0, 1, 0] [0, 0, 1] [{x:.2f}, {y:.2f}, {z:.2f}]]
    props{{
{rows}    }}
  }}

'''


# 9 Dec, the flight recorder (Ground and Air Battle): the game's own log (.game_logs, see the handoff) prints
# "[MISSION][RANDOM] var = n" for every varSetRandomInt and nothing for other trigger actions. So key triggers make one
# dummy roll from n to n ("breadcrumb") into MW_Log_<family>; dev\tests\gamelog.py translates them with the key file
# written next to the mission (<mission>.logkey.json). A family: (name, trigger name regex, meaning, where, kind) -
# where: "start" (first action), "after_wait" (after the trigger's first wait), "each_release" (after every runway
# release in it); kind: "unit" (n = unit index x 100), "leg" (route tag, unit, number: index x 100 + route x 10 +
# number), "code" (two groups: first x 10 + second, a letter counts A=0...).
LETTER = "ABCDEFGHIJ"


def log_roll(family, n):
    return '      varSetRandomInt{\n        var:t="MW_Log_%s"\n        from:i=%d\n        to_not_including:i=%d\n      }\n' \
        % (family, n, n + 1)


def crumbs(ours, families):
    """The triggers with their breadcrumbs put in, and the key for the log reader. The rolls go in front of the
    trigger's own actions, so a trigger that switches itself off still does that last."""
    units, routes, out = {}, {"": 0}, []
    uid = lambda n: units.setdefault(n, len(units) + 1)
    for t in ours:
        name = t[2:t.index("{")]
        done = False
        for fam, rx, _, where, kind in families:
            if done and where != "else":  # one action crumb per trigger; "else" families may add an else crumb too
                continue
            m = re.fullmatch(rx, name)
            if not m:
                continue
            g = m.groups()
            if where == "else":  # 9 Dec: a crumb in the else branch (the trigger was checked and its condition failed)
                val = uid(g[0]) * 100 + (LETTER.index(g[1]) + 1 if len(g) > 1 else 0)
                head_, body = t.split("    else_actions{\n", 1)
                t = head_ + "    else_actions{\n" + log_roll(fam, val) + body
                continue
            if kind == "code":
                val = int(g[0]) * 10 + (int(g[1]) if g[1].isdigit() else LETTER.index(g[1]))
            elif kind == "leg":
                val = uid(g[1]) * 100 + routes.setdefault(g[0], len(routes)) * 10 + int(g[2])
            else:
                val = uid(g[0]) * 100 if g else 0
            head_, body = t.split("    actions{\n", 1)
            if where == "each_release":  # after each unitSetProperties that lets an aircraft take off (collisions off)
                body = re.sub(r'(      unitSetProperties\{\n        object:t="([^"]+)"\n(?:(?!      \}\n).)*?takeoffPermission:b=yes'
                              r'\n        ignoreCollisions:b=yes\n      \}\n)', lambda m_: m_.group(1) + log_roll(fam, uid(m_.group(2)) * 100),
                              body, flags=re.S)
            elif where == "after_wait" and body.startswith("      wait{\n"):
                k = body.index("      }\n") + len("      }\n")
                body = body[:k] + log_roll(fam, val) + body[k:]
            else:
                body = log_roll(fam, val) + body
            t = head_ + "    actions{\n" + body
            done = True
        out.append(t)
    key = {"units": {str(i): n for n, i in units.items()}, "routes": {str(i): r or "first" for r, i in routes.items()},
           "families": {f[0]: f[2] for f in families}}
    return out, key


AIR_LOG = (("Takeoff", r"MW_Takeoff_(?:Blue|Red)", "took off from its runway (released)", "each_release", "unit"),
           ("Lost", r"MW_(?:Respawn|Lost)_((?:Blue|Red)_\d+(?:_\d+)?)", "aircraft lost", "start", "unit"),
           ("LastWave", r"MW_Battle_LastWave", "reinforcements over", "start", "unit"))


def trigger(name, events, conditions, actions, enabled=True, repeat=False):
    return f'''  {name}{{
    is_enabled:b={"yes" if enabled else "no"}
    comments:t=""
    props{{
      actionsType:t="PERFORM_ONE_BY_ONE"
      conditionsType:t="ALL"
      enableAfterComplete:b={"yes" if repeat else "no"}
    }}
    events{{
{events}    }}
    conditions{{
{conditions}    }}
    actions{{
{actions}    }}
    else_actions{{}}
  }}
'''


def hint(text, time_=6):
    return f'''      playHint{{
        hintType:t="standard"
        name:t="{text}"
        action:t="show"
        shouldFadeOut:b=yes
        isOverFade:b=no
        time:r={time_}
        priority:i=0
        target_marking:i=0
        object_var_name:t=""
        object_var_comp_op:t="equal"
        object_var_value:i=0
        shouldBlink:b=no
      }}
'''


def slow_motion(key, speed=0.3):
    """Slow motion on/off on a radio-message key (test pack, confirmed in game 25 Nov; Ground and Air Battle). Each half runs once and then
    switches the other half on - both repeating (24 Nov) fired together on the 2nd press and it stayed slow. The
    0.4 s wait lets go of the key first."""
    ctl = "ID_VOICE_MESSAGE_%d" % key
    press = f'      playerShortcutPressed{{\n        control:t="{ctl}"\n      }}\n'
    pace = lambda s: f'      missionSetTimeSpeed{{\n        speed:r={s}\n        realtimeTriggers:b=yes\n      }}\n'
    then = lambda n: f'      triggerEnable{{\n        target:t="{n}"\n      }}\n'
    return [trigger("MW_Slow_Key_On", INIT, "",
                    f'      playerControls{{\n        setStatus:t="enable"\n        control:t="{ctl}"\n      }}\n'),
            trigger("MW_Slow_On", every(0.01), press,
                    pace(speed) + hint("Slow motion (press again for normal speed)", 2) + wait(0.4) + then("MW_Slow_Off")),
            trigger("MW_Slow_Off", every(0.01), press,
                    pace(1) + hint("Normal speed", 2) + wait(0.4) + then("MW_Slow_On"), enabled=False)]


REPAIR_TIME = 7  # seconds a "realistic" repair takes


def repair_key(key, delay=0):
    """Your repair button (Ground Battle since Nov; 15 Dec: here, for Air Battle too): a full repair and rearm on a
    radio-message key, then 60 s cooldown - the trigger can't fire again while its own waits run. delay: the repair
    only happens that many seconds after the press ("Repairing..." meanwhile) - Ground Battle's realistic repair."""
    ctl = "ID_VOICE_MESSAGE_%d" % key
    fix = ('      unitRestore{\n        target_marking:i=0\n        ressurectIfDead:b=no\n'
           '        fullRestore:b=yes\n        target:t="You"\n        ammoRestore:b=yes\n      }\n')
    return [trigger("MW_Repair_Key_On", INIT, "",
                    f'      playerControls{{\n        setStatus:t="enable"\n        control:t="{ctl}"\n      }}\n'),
            trigger("MW_Repair_Key", every(0.1), f'      playerShortcutPressed{{\n        control:t="{ctl}"\n      }}\n',
                    (hint("Repairing... (%d s)" % delay, delay) + wait(delay) if delay else "") + fix +
                    hint("Repaired - next repair in 60 s", 3) + wait(60) + hint("Repair ready", 3), repeat=True)]


def attack(objects, targets, player=False):
    """Order: these units attack those (the game's own pattern: object(s) + several targets, random pick)."""
    if not objects or not targets:
        return ""
    obj = "".join(f'        object:t="{o}"\n' for o in objects)
    tgt = "".join(f'        target:t="{t}"\n' for t in targets)
    pa = "        playerAttracted:b=yes\n        playerAttractedCount:i=2\n" if player else "        playerAttracted:b=no\n"
    return f"      unitAttackTarget{{\n{pa}{obj}{tgt}        fireRandom:b=yes\n      }}\n"


def count_less(obj, n=1):
    return f'''      unitWhenCountMatches{{
        object_type:t="isActive"
        object_marking:i=0
        func:t="less"
        value:i={n}
        object_var_name:t=""
        object_var_comp_op:t="equal"
        object:t="{obj}"
      }}
'''


def killed(obj):
    return f'''      unitWhenStatus{{
        object_type:t="isKilled"
        check_objects:t="any"
        object_marking:i=0
        object_var_name:t=""
        object_var_comp_op:t="equal"
        object_var_value:i=0
        target_type:t="isAlive"
        check_period:r=1
        object:t="{obj}"
      }}
'''


def count_down(var):
    return f'      varModify{{\n        operator:t="add"\n        value:r=-1\n        var:t="{var}"\n      }}\n'


def tickets_at(var, func, n):
    return (f'      varCompareInt{{\n        var_value:t="{var}"\n        value:i={n}\n'
            f'        comparasion_func:t="{func}"\n      }}\n')


def every(sec):
    return f"      periodicEvent{{\n        time:r={sec}\n      }}\n"


def wait(sec):
    return f"      wait{{\n        time:r={sec}\n      }}\n"


INIT = "      initMission{}\n"
# bomber targets per side: (tanks, trucks), WW2-era classes the game's own missions use
GROUND = {"germany": ("germ_pzIVh", "germ_sdKfz_251"), "italy": ("germ_pzIVh", "germ_sdKfz_251"),
          "ussr": ("ussr_t34_85", "ussr_zis5_cargo"), "china": ("ussr_t34_85", "ussr_zis5_cargo")}
GROUND_DEFAULT = ("us_m4a2_76w", "us_cargo_truck")


# ---------------------------------------------------------------- build
def spawns(t, spot, jets):
    """(x0, z0, ex, ez, face, altitude): your team at the spot, the enemy towards the map's middle (the battle and
    the tab's preview use the same)."""
    x0, z0, ang = spot if spot else ((t.box[0] + t.box[2]) / 2, (t.box[1] + t.box[3]) / 2, 0.0)
    cx, cz = (t.box[0] + t.box[2]) / 2, (t.box[1] + t.box[3]) / 2
    if math.hypot(cx - x0, cz - z0) > 3000:
        ang = math.atan2(cz - z0, cx - x0)
    dist = 22000 if jets else 10000
    alt = 4500 if jets else 2500
    ex, ez = x0 + math.cos(ang) * dist, z0 + math.sin(ang) * dist
    ex, ez = min(max(ex, t.box[0] + 2000), t.box[2] - 2000), min(max(ez, t.box[1] + 2000), t.box[3] - 2000)
    return x0, z0, ex, ez, math.atan2(ez - z0, ex - x0), alt


RUNWAY_CLASS = "dynaf_pg_1line_3000_universal"  # 8 Dec: a placeable 3 km airfield (as in Ask3lad's runway start)


def runway_strip(t, dst, mw, x0, z0, face, L=3000, avoid=(), reach=25000, flat=4.0):
    """Where the runway start goes: (x, z, heading) of a flat (within 4 m), dry, open 3 km strip within 10 km of your
    spot (reach: up to 25 km; flat: metres up/down allowed), or None. Flattest first, then along the way to the enemy, then close. Tested 8 Dec on City and Tunisia."""
    try:
        wm = gb().water_mask(dst, mw)
    except Exception:
        wm = None

    def open_(x, z):  # no water or buildings on the map picture (off the picture: unknown, allowed)
        if not wm:
            return True
        b, (w, h) = wm[2], wm[0].size
        i, j = int((x - b[0]) / (b[2] - b[0]) * w), int((b[3] - z) / (b[3] - b[1]) * h)
        return not (0 <= i < w and 0 <= j < h) or not (wm[0].getpixel((i, j)) or wm[1].getpixel((i, j)))
    best = None
    for r in range(0, int(reach) + 1, 500):
        n = max(1, r // 500 * 4)
        for k in range(n):
            x, z = x0 + r * math.cos(2 * math.pi * k / n), z0 + r * math.sin(2 * math.pi * k / n)
            for hd in range(0, 180, 15):
                h = math.radians(hd)
                h = h if math.cos(h - face) >= 0 else h + math.pi  # take off towards the enemy
                ux, uz = math.cos(h), math.sin(h)
                pts = [(x + ux * s - uz * o, z + uz * s + ux * o) for s in range(-L // 2 - 150, L // 2 + 151, 150)
                       for o in (-40, 0, 40)]
                hs = [t.height(px, pz) for px, pz in pts]
                if None in hs or min(hs) <= t.water + 1 or max(hs) - min(hs) > flat:
                    continue
                if any(math.hypot(x - a[0], z - a[1]) < (a[2] if len(a) > 2 else 700) for a in avoid):  # (x, z[, metres])
                    continue
                if not all(open_(px, pz) for px, pz in pts):
                    continue
                score = max(hs) - min(hs) + 3 * (1 - math.cos(h - face)) + r / 2500.0
                if best is None or score < best[0]:
                    best = (score, x, z, h)
        if best and best[0] < 2 + r / 2500.0:  # a good one on this ring: no need to look further out
            break
    return best and best[1:]


def damage_keys(wt, mw):
    """Radio messages the Damage page uses for your current aircraft (they're in every air battle too)."""
    try:
        import damage
        vid = damage.my_parts(wt)[0]
        return {i + 1 for i, s in enumerate(mw.load_app_settings().get("damage", {}).get(vid or "", [])) if s}
    except Exception:
        return set()


def build_battle(wt, dst, spot, cfg, mw):
    """Write the battle mission. mw = the map_writer module (terrain, map list, helpers)."""
    src = os.path.join(wt, "UserMissions", "Ask3lad", DUEL)
    if not os.path.isfile(src):
        raise RuntimeError("Can't find %s.\nIn Ask3lad Test Drive, Apply the Air mission once (it writes the duel too)." % DUEL)
    text = open(src, encoding="utf-8", errors="replace").read()
    rnd = random.Random()
    me_id = mw.player_vehicle(wt, "ask3lad_air_player")
    me = DATA["aircraft"].get(me_id)
    era = era_for(cfg, me, me_id)
    label, mine, theirs = era[0], era[1], era[2]
    year = era[6] if len(era) > 6 else None
    if cfg.get("my_nations"):
        mine = cfg["my_nations"]
    if cfg.get("enemy_nations"):
        theirs = cfg["enemy_nations"]
    mix = {"bombers": cfg["bombers"], "attackers": cfg["attackers"]}
    # 6 Dec: a WW2 battle has only aircraft of the war (as Ground Battle since 30 Nov) - a Western Front 1944-45 at
    # BR 5.7 had Wyvern S.4s (1953) and Sea Furies. Not when you fly a post-war aircraft yourself (its BR peers).
    my_year = gb().PLANE_YEARS.get(me_id) if cfg["auto"] else None
    ww2 = era[4] in ("props", "late_ww2") and len(era) <= 6 and not (my_year and my_year > 1945)
    allies = pick_team(mine, cfg["allies"] - 1, mix, era, rnd, ww2=ww2)
    enemies = pick_team(theirs, cfg["enemies"], mix, era, rnd, ww2=ww2)
    (lo, hi), rule = era[3], era[4]

    def fits(k):  # mirrors and lineups keep to the era too (6 Dec test: post-war Attackers / F-84s mirrored a
        # Western Front 1944-45 He 162). Historical: the year does that, any BR.
        v = AI_PLANES[k]
        top = hi + 0.7 + (1.0 if rule == "late_ww2" and v["jet"] else 0.0)
        return fits_era(v, rule) and (year is not None or lo - 0.7 <= v["br"] <= top) and \
            not (ww2 and (gb().PLANE_YEARS.get(k) or 0) > 1945)
    if cfg.get("fair"):  # 6 Dec, as in Ground Battle: the enemy leader mirrors your aircraft, each of your AI an enemy's
        pc = gb().plane_counterpart
        mirror = lambda cls, nations, keep: next((c for c in [pc(cls, nations, None, rnd, year, AI_PLANES)] if c and c in AI_PLANES and fits(c)), keep)
        if enemies and me_id in gb().PLANES:
            enemies[0] = mirror(me_id, theirs, enemies[0])
        for i in range(min(len(allies), len(enemies) - 1)):
            allies[i] = mirror(enemies[i + 1], mine, allies[i])
    n_line = max(1, min(5, int(cfg.get("lineup", 1))))
    lines = {side: [lineup(c, n_line, rnd, year, fits) for c in team] for side, team in (("Blue", allies), ("Red", enemies))}
    planes = AI_PLANES
    jets = any(planes[k]["jet"] for side in lines.values() for line in side for k in line)

    # geometry: your team at the spot, enemies ahead (towards the map's middle)
    t = mw.terrain(dst)
    x0, z0, ex, ez, face, alt = spawns(t, spot, jets)
    back = face + math.pi

    def height(x, z):
        return (t.surface(x, z) or 0.0) + alt

    def slots(cx_, cz_, n, heading):  # loose rows of 4, 250 m apart, behind the leader
        out = []
        for i in range(n):
            row, col = divmod(i + 1, 4)
            b, s = 250 * (row + 1), 250 * (col - 1.5)
            out.append((cx_ - math.cos(heading) * b - math.sin(heading) * s,
                        cz_ - math.sin(heading) * b + math.cos(heading) * s))
        return out

    weapons = lambda cls: planes[cls]["presets"]["bombs" if planes[cls]["role"] in ("bomber", "strike")
                                                  else cfg["missiles"]] or planes[cls]["presets"]["all"] or ""
    # every AI slot is a lineup: its first aircraft flies, the others wait (delayed) until it's lost
    units, cls_of, slots_ = [], {}, {"Blue": [], "Red": []}
    for side, army, spots, head in (("Blue", 1, slots(x0, z0, len(allies), face), face),
                                    ("Red", 2, [(ex, ez)] + slots(ex, ez, len(enemies) - 1, back), back)):
        for i, ((x, z), line) in enumerate(zip(spots, lines[side])):
            names = ["%s_%02d" % (side, i + 1)] + ["%s_%02d_%d" % (side, i + 1, k + 1) for k in range(1, len(line))]
            slots_[side].append(names)
            for k, (n, cls) in enumerate(zip(names, line)):
                cls_of[n] = cls
                units.append(armada(n, cls, weapons(cls), army, x, height(x, z), z, head, SKILLS[cfg["skill"]], delayed=k > 0))
    blue = [n for sl in slots_["Blue"] for n in sl]
    red = [n for sl in slots_["Red"] for n in sl]
    is_bomber = lambda n: planes[cls_of[n]]["role"] in ("bomber", "strike")
    blue_bombers = [n for n in blue if is_bomber(n)]
    red_bombers = [n for n in red if is_bomber(n)]

    # ground targets for bombers: on each side's own ground, between its spawn and the middle
    ground_note = ""
    blue_ground, red_ground = [], []
    if cfg["ground"] and (blue_bombers or red_bombers):
        def land(sx, sz, tx, tz):
            for f in [i / 20 for i in range(2, 19)]:
                x, z = sx + (tx - sx) * f, sz + (tz - sz) * f
                g = t.safe_ground(x, z)
                if g is not None and g > t.water + 1:
                    return x, g, z
            return None
        mx, mz = (x0 + ex) / 2, (z0 + ez) / 2
        for side, army, (sx, sz), nations, names in (("Blue", 1, (x0, z0), mine, blue_ground),
                                                      ("Red", 2, (ex, ez), theirs, red_ground)):
            spot_ = land(sx, sz, mx, mz)
            if spot_ is None:
                continue
            tank, truck = next((GROUND[n] for n in (nations or []) if n in GROUND), GROUND_DEFAULT)
            x, y, z = spot_
            names += [side + "_Ground_Tanks", side + "_Ground_Trucks"]
            units.append(ground_group(names[0], "tracked_vehicles", tank, army, 6, x, y, z, face))
            gy = t.safe_ground(x + 120, z + 120)
            units.append(ground_group(names[1], "wheeled_vehicles", truck, army, 6, x + 120, y if gy is None else gy,
                                      z + 120, face))
        if not (blue_ground and red_ground):
            ground_note = "\nNo land found for one side's ground targets on this map - its bombers join the air fight."

    # ---- assemble: Ask3lad's settings, his "You" unit and respawn; our teams and rules
    s, e = top_block(text, "units")
    you = next((b for n, b in children(text[s:e]) if 'name:t="You"' in b), None)
    if you is None:
        raise RuntimeError("Ask3lad's duel mission has no 'You' unit - please report it on the project's GitHub page (Issues)")
    you = re.sub(r"tm:m=\[\[.*?\]\]", "tm:m=" + tm(x0, height(x0, z0), z0, face), you, count=1)
    respawn = cfg["respawn"]
    team = (blue + ([] if respawn else ["You"])) or ["You"]
    strip = runway_strip(t, dst, mw, x0, z0, face) if cfg.get("runway") else None
    if cfg.get("runway") and not strip:
        raise RuntimeError("no flat 3 km strip for a runway within 25 km of your spot - click another spot, or untick "
                           "Runway start")
    fields = {}  # 8 Dec: Ask3lad's way - airfield objects, you and the AI put on them (MW_Runway_ triggers below)
    if strip:  # yours; your team's AI on a second one beside it, the enemy's near their spawn (Dani: AI take off too)
        fields["MW_Runway"] = (1, strip)
        sb = runway_strip(t, dst, mw, strip[0], strip[1], face, avoid=[strip[:2]], reach=6000, flat=6.0) if blue else None
        gap = math.hypot(ex - x0, ez - z0)  # the enemy's: on their side, half the gap from yours at least
        sr = runway_strip(t, dst, mw, ex, ez, back, avoid=[strip[:2] + (0.5 * gap,)] + ([sb[:2] + (0.5 * gap,)] if sb else []),
                          reach=0.6 * math.hypot(ex - x0, ez - z0), flat=6.0)  # their side
        if sb:
            fields["MW_Runway_Blue"] = (1, sb)
        if sr:
            fields["MW_Runway_Red"] = (2, sr)
        rx, rz, rh = strip
    for fname, (army_, (fx, fz, fh)) in fields.items():
        units.append('  objectGroups{\n    name:t="%s"\n    tm:m=%s\n    unit_class:t="%s"\n    objLayer:i=1\n\n'
                     '    props{\n      army:i=%d\n      active:b=yes\n    }\n  }\n\n'
                     % (fname, tm(fx, t.height(fx, fz) or 0.0, fz, fh), RUNWAY_CLASS, army_))
    unit_text = ("units{\n" + you + "\n" + "".join(units) + squad("Blue_Team", team, x0, height(x0, z0), z0) +
                 squad("Red_Team", red, ex, height(ex, ez), ez) + "}\n")
    text = text[:s] + unit_text + text[e:]

    s, e = top_block(text, "areas")  # your spawn and the enemy spawn (Ask3lad's respawn markers use these names)
    body = text[s:e]
    if '"Enemy Spawn"' not in body or '"Player Spawn"' not in body:
        raise RuntimeError("Ask3lad's duel mission has no 'Player Spawn' / 'Enemy Spawn' area - please report it on the project's GitHub page (Issues)")
    body = re.sub(r'("Player Spawn"\{\n.*?tm:m=)\[\[.*?\]\]', lambda m: m.group(1) + tm(x0, height(x0, z0), z0, face),
                  body, count=1, flags=re.S)
    body = re.sub(r'("Enemy Spawn"\{\n.*?tm:m=)\[\[.*?\]\]', lambda m: m.group(1) + tm(ex, height(ex, ez), ez, back),
                  body, count=1, flags=re.S)
    text = text[:s] + body + text[e:]

    # triggers: keep Ask3lad's own (respawn points, your respawn, infinite ammo...), drop his 1v1 enemy logic
    s, e = top_block(text, "triggers")
    kids = children(text[s:e])
    first = text[s:e].index(kids[0][1]) if kids else len("triggers{\n")
    head = text[s:e][len("triggers{\n"):first]
    keep = []
    for n, b in kids:
        if '"Enemy"' in b and n != "Respawn_Player":
            continue
        if n == "Respawn_Player":
            b = re.sub(r'\n\s*lookAtTargetUponRespawn:t="Enemy"', "", b)
            if not respawn:
                b = b.replace("is_enabled:b=yes", "is_enabled:b=no", 1)
            elif getattr(mw, "SPEED_MARK", "?") not in b:  # Ask3lad respawns you at 0 km/h: give flying speed
                kmh = 450 if planes.get(me_id, {}).get("jet") else 210
                b, n_ = re.subn(r"(\n(\s*)unitRespawn\{\n.*?\n\2\}\n)",
                                lambda m: m.group(1) + wait(1.2) + f'      unitSetProperties{{\n        object:t="You"\n'
                                f'        speed:r={kmh}\n      }}\n', b, count=1, flags=re.S)
                if not n_:
                    raise RuntimeError("Ask3lad's player respawn has no unitRespawn any more - please report it on the project's GitHub page (Issues)")
        keep.append(b)

    # who attacks whom: fighters go for enemy aircraft (and you); bombers go for ground targets if there are any
    blue_air = [n for n in blue if not (red_ground and n in blue_bombers)]
    red_air = [n for n in red if not (blue_ground and n in red_bombers)]
    orders = (attack(red_air, blue + ["You"], player=True) + attack(blue_air, red) +
              attack([n for n in blue_bombers if n not in blue_air], red_ground) +
              attack([n for n in red_bombers if n not in red_air], blue_ground))
    speed = 900 if jets else 450
    sets = "".join(f'      unitSetProperties{{\n        object:t="{u}"\n        speed:r={speed}\n      }}\n'
                   for u in ["You", "Blue_Team", "Red_Team"] if (u != "Blue_Team" or blue) and
                   {"You": "MW_Runway", "Blue_Team": "MW_Runway_Blue", "Red_Team": "MW_Runway_Red"}[u] not in fields)
    ours = [trigger("MW_Battle_Start", INIT, "", sets + orders +
                    hint("Air battle: %s - %d vs %d" % (label.replace('"', ""), len(allies) + 1, len(enemies)), 8)),
            trigger("MW_Battle_Orders", every(20), "", orders, repeat=True)]
    def halt(objs):  # halted, engines off (his Spawn_Runway; the game's poland_pe_2_chronicle does the same to AI)
        return "".join(f'      unitSetProperties{{\n        object:t="{o}"\n        move_type:t="HALT"\n        speed:r=0\n'
                       '        lockSpeed:b=yes\n        cannotMove:b=yes\n        aiEnabled:b=no\n'
                       '        enginesEnabled:b=no\n        takeoffPermission:b=no\n\n        controls{}\n'
                       '        plane{}\n      }\n' for o in objs)

    def on_field(fname, objs):
        return "".join(f'      spawnOnAirfield{{\n        runwayName:t="{fname}"\n        objects:t="{o}"\n      }}\n' for o in objs)

    def release(o, ignore):  # the AI flies again, allowed to take off; collisions off while it does (Dani)
        return (f'      unitSetProperties{{\n        object:t="{o}"\n        lockSpeed:b=no\n        cannotMove:b=no\n'
                f'        aiEnabled:b=yes\n        enginesEnabled:b=yes\n        takeoffPermission:b=yes\n'
                f'        ignoreCollisions:b={"yes" if ignore else "no"}\n      }}\n')
    if strip:
        start = halt(["You"]) + on_field("MW_Runway", ["You"])
        for fname, side in (("MW_Runway_Blue", "Blue"), ("MW_Runway_Red", "Red")):
            if fname in fields:  # the first of each lineup (the rest come in the air, as before), 8 s apart
                act = [sl[0] for sl in slots_[side]]
                start += halt(act) + on_field(fname, act)
                ours.append(trigger("MW_Takeoff_" + side, INIT, "", "".join(wait(2 + 6 * (i > 0)) + release(o, True)
                                                                         for i, o in enumerate(act)) + orders +
                                    wait(90) + "".join(release(o, False) for o in act)))
        ours.insert(0, trigger("MW_Runway_Start", INIT, "", start))
        ground_note += "\nYou start on a runway %.1f km from your spot%s%s." % (
            math.hypot(rx - x0, rz - z0) / 1000, "; your team's AI take off from one beside it" if "MW_Runway_Blue" in fields
            else (" (no room for your team's runway: they start in the air)" if blue else ""),
            "; the enemy from one near their spawn" if "MW_Runway_Red" in fields else " (the enemy starts in the air)")
        if respawn:
            ground_note += " Respawns and lineups come in the air, as before."
    end_after = cfg["waves"] and cfg["minutes"] > 0
    has_defeat = bool(blue) or not respawn
    win = hint("Victory! All enemy aircraft are down.", 10) + wait(10) + "      missionCompleted{\n        timer:b=no\n      }\n"
    lose = hint("Defeat - your team is down.", 10) + wait(10) + "      missionFailed{}\n"

    def bring(n, area):  # a lineup's next aircraft takes off from its team's spawn, at speed, with the orders
        return (f'      unitRespawn{{\n        delay:r=1\n        offset:p3=0, 0, 0\n        object:t="{n}"\n'
                f'        target:t="{area}"\n      }}\n      unitSetProperties{{\n        object:t="{n}"\n'
                f'        speed:r={speed}\n      }}\n' + orders)
    areas_ = {"Blue": "Player Spawn", "Red": "Enemy Spawn"}
    if cfg["waves"]:
        # reinforcements: a lost AI aircraft's slot sends the next of its lineup after 20 s (the first again after the
        # last). One-shot triggers, switched on when their aircraft is up - a repeating one fires again while its
        # aircraft stays dead and would pull the next one back to the spawn every 22 s. When they're over (minutes),
        # the last ones are fought to the end (the team counts: aircraft still waiting in a lineup aren't active).
        ours.append(trigger("MW_Battle_Victory", every(2), count_less("Red_Team"), win, enabled=False))
        if has_defeat:
            ours.append(trigger("MW_Battle_Defeat", every(2), count_less("Blue_Team"), lose, enabled=False))
        for side, sl_list in slots_.items():
            for sl in sl_list:
                for k, n in enumerate(sl):
                    nx = sl[(k + 1) % len(sl)]
                    ours.append(trigger("MW_Respawn_" + n, every(2), killed(n), wait(20) + bring(nx, areas_[side]) +
                                        f'      triggerEnable{{\n        target:t="MW_Respawn_{nx}"\n      }}\n',
                                        enabled=k == 0))
        if end_after:
            stop = "".join(f'      triggerDisable{{\n        target:t="MW_Respawn_{n}"\n      }}\n' for n in blue + red)
            stop += "".join(f'      triggerEnable{{\n        target:t="MW_Battle_{w}"\n      }}\n'
                            for w in (["Victory", "Defeat"] if has_defeat else ["Victory"]))
            ours.append(trigger("MW_Battle_LastWave", INIT, "", wait(cfg["minutes"] * 60) +
                                hint("Reinforcements are over - finish them!", 8) + stop))
    else:
        # fight to the end: counters of each side's aircraft left (all lineups; you too when you don't respawn) - the
        # team count can't be used, it hits 0 in the 20 s before a lineup's next aircraft comes in
        ours.append(trigger("MW_Battle_Victory", every(2), tickets_at("MW_Red_Left", "notMore", 0), win))
        if has_defeat:
            ours.append(trigger("MW_Battle_Defeat", every(2), tickets_at("MW_Blue_Left", "notMore", 0), lose))
        for side, var in (("Blue", "MW_Blue_Left"), ("Red", "MW_Red_Left")):
            for sl in slots_[side]:
                for k, n in enumerate(sl):
                    ours.append(trigger("MW_Lost_" + n, every(2), killed(n), count_down(var) +
                                        (wait(20) + bring(sl[k + 1], areas_[side]) if k + 1 < len(sl) else "")))
        if not respawn:
            ours.append(trigger("MW_Lost_You", every(2), killed("You"), count_down("MW_Blue_Left")))
    slow = int(cfg.get("slow_key", 7))
    if slow and slow not in damage_keys(wt, mw):  # a Damage key on the same radio message wins
        ours += slow_motion(slow)
    fix = int(cfg.get("repair_key", 0))  # 15 Dec: Ground Battle's repair key, here too (off unless picked)
    if fix and fix != slow and fix not in damage_keys(wt, mw):
        ours += repair_key(fix)
    ours, logkey = crumbs(ours, AIR_LOG)  # 9 Dec: flight recorder breadcrumbs
    text = text[:s] + "triggers{\n" + head + "".join(keep) + "".join(ours) + "}\n" + text[e:]
    # the counters for 'fight to the end'; always the flight recorder's variables (9 Dec)
    var_text = "variables{\n" + ("  MW_Blue_Left:i=%d\n  MW_Red_Left:i=%d\n" % (len(blue) + (0 if respawn else 1), len(red))
                                if not cfg["waves"] else "") + "".join("  MW_Log_%s:i=0\n" % f[0] for f in AIR_LOG) + "}\n"
    if re.search(r"(?m)^variables\{\n", text):  # a block with variables of his own: ours go first
        s = re.search(r"(?m)^variables\{\n", text).end()
        text = text[:s] + var_text[len("variables{\n"):-len("}\n")] + text[s:]
    else:
        text = text.replace("variables{}\n", var_text, 1)
    if "MW_Log_Takeoff:i=0" not in text:
        raise RuntimeError("Ask3lad's duel mission has no 'variables' section - his app changed, please report it on the project's GitHub page (Issues)")

    # map, name, sky
    text = re.sub(r'level:t="levels/[^"]+\.bin"', 'level:t="levels/%s.bin"' % dst, text, count=1)
    text = re.sub(r'locName:t="[^"]*"', 'locName:t="Map Writer - Air Battle (%s)"' % mw.MAPS[dst]["label"], text, count=1)
    text = mw.set_sky(text, cfg.get("env"), cfg.get("weather"))
    text = mw.apply_damage(text, wt) if hasattr(mw, "apply_damage") else text
    if text.count("{") != text.count("}"):
        raise RuntimeError("internal check failed: unbalanced braces - nothing written, please report it on the project's GitHub page (Issues)")
    folder = os.path.join(wt, "UserMissions", mw.OUT_FOLDER)
    os.makedirs(folder, exist_ok=True)
    out = os.path.join(folder, "mw_airbattle_%s.blk" % dst.lower())
    try:  # your camo / radar picks (works with an older EXE too)
        import skins
        text = skins.dress(wt, text, mw)
    except Exception:
        pass
    text = no_avionics(wt, text, mw)  # always: not an option (Dani, 9 Dec)
    mw.write_atomic(out, text)
    try:  # the flight recorder's key: breadcrumb numbers -> aircraft names (dev\tests\gamelog.py)
        mw.write_atomic(out[:-4] + ".logkey.json", json.dumps(dict(logkey, mission=os.path.basename(out)), indent=1))
    except Exception:
        pass

    def roster(team_):
        roles = {"fighter": "fighters", "jet": "fighters", "strike": "attackers", "bomber": "bombers"}
        groups = {}
        for k in team_:
            groups.setdefault(roles[planes[k]["role"]], set()).add(planes[k]["name"])
        return "; ".join("%s: %s" % (g, ", ".join(sorted(v))) for g, v in groups.items()) or "(just you)"
    nat = lambda ns: "/".join(NAME.get(n, n) for n in ns) if ns else "any nation"
    lineups = " (lineups of %d)" % n_line if n_line > 1 else ""
    return (out, "%s - %d vs %d%s" % (label, len(allies) + 1, len(enemies), lineups), "%s (%s)" % (roster(allies), nat(mine)),
            "%s (%s)" % (roster(enemies), nat(theirs)), ground_note)


# ---------------------------------------------------------------- tab
def build_tab(parent, wt, get_map, get_sky, mw):
    """get_map() -> (map name or None, spot (x, z, angle) or None); get_sky() -> {"env":..., "weather":...}."""
    import tkinter as tk
    from tkinter import ttk

    st = mw.load_app_settings().get("air_battle", {})
    v = lambda k, d: st.get(k, d)
    auto, custom = tk.BooleanVar(value=v("auto", True)), tk.BooleanVar(value=v("custom_nations", False))
    respawn, waves = tk.BooleanVar(value=v("respawn", True)), tk.BooleanVar(value=v("waves", False))
    attackers, bombers = tk.BooleanVar(value=v("attackers", False)), tk.BooleanVar(value=v("bombers", False))
    ground = tk.BooleanVar(value=v("ground", True))
    runway_v = tk.BooleanVar(value=v("runway", False))
    allies, enemies, minutes = tk.IntVar(value=v("allies", 15)), tk.IntVar(value=v("enemies", 15)), tk.IntVar(value=v("minutes", 10))
    mine_v = {n: tk.BooleanVar(value=n in v("my_nations", ["usa"])) for n, _ in NATIONS}
    theirs_v = {n: tk.BooleanVar(value=n in v("enemy_nations", ["germany"])) for n, _ in NATIONS}

    # 26 Nov: the page style (ui.py) - title line, step tabs of settings rows, messages in the side panel, Create in
    # the bottom bar. Same variables and logic as before.
    import ui
    me_txt = ui.page_title(parent, "Air Battle")
    ui.hint(parent, "Uses the map and spawn spot picked on the Map Writer page (enemies come from the map's middle) and "
            "its Time / Weather. Your aircraft and loadout come from Ask3lad's app (Air Duel mission)."
            ).pack(anchor="w", padx=12, pady=(0, 6))
    bar = ui.bottom_bar(parent)
    left, side = ui.body(parent, 312)
    tabs = ui.steps(left, ["Teams", "Battle"])
    chk = lambda p, var, cmd=None: ttk.Checkbutton(p, variable=var, style=ui.on_card("check"), command=cmd)

    p = tabs["Teams"]
    ui.section(p, "Who fights", first=True)
    auto_slot = ui.row(p, "Match my aircraft automatically", "Era, nation and type come from your aircraft")
    chk(auto_slot, auto, lambda: (sync_state(auto), preview())).pack()
    # 6 Dec (Dani: as polished as Ground Battle): its Matching choice and the BR next to the preset
    match_slot = ui.row(p, "Matching", "Historical: only aircraft in service by your aircraft's year")
    match_cb = ttk.Combobox(match_slot, state="readonly", width=26, values=["By BR", "Historical (service years)"])
    match_cb.current(1 if v("match", 0) == 1 else 0)
    match_cb.pack()
    auto_row, match_row = auto_slot.master.master, match_slot.master.master
    # 20 Dec (Dani): the BR and the preset are two separate switches, as in Ground Battle
    use_br, use_preset = tk.BooleanVar(value=v("use_br", v("br", None) is not None)), tk.BooleanVar(value=v("use_preset", True))
    br_slot = ui.row(p, "Pick the BR myself", "1.0 below to 1.0 above it, like the game. Nations: your aircraft's or the preset's")
    br_chk = chk(br_slot, use_br, lambda: (sync_state(use_br), preview()))
    br_chk.pack(side="left")
    br_cb = ttk.Combobox(br_slot, state="readonly", width=8, values=["BR %.1f" % b for b in BR_STEPS])
    br_cb.current(BR_STEPS.index(v("br", None)) if v("br", None) in BR_STEPS else len(BR_STEPS) // 2)
    br_cb.pack(side="left", padx=(6, 0))
    pr_slot = ui.row(p, "Use a preset", "Nations, BR range and aircraft types from history")
    pr_chk = chk(pr_slot, use_preset, lambda: (sync_state(use_preset), preview()))
    pr_chk.pack(side="left")
    preset_cb = ttk.Combobox(pr_slot, state="readonly", width=50, values=[q[0] for q in PRESETS])
    preset_cb.current(min(v("preset", 5), len(PRESETS) - 1))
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
    slot = ui.row(p, "Aircraft per team", "Mine includes me")
    for lab, var in (("Mine", allies), ("Enemy", enemies)):
        ttk.Label(slot, text=lab, style=ui.on_card()).pack(side="left", padx=(8, 4))
        ttk.Spinbox(slot, from_=1, to=32, textvariable=var, width=5).pack(side="left")
    line = tk.IntVar(value=v("lineup", 4))
    ttk.Spinbox(ui.row(p, "AI lineup: aircraft each", "Its next aircraft: same nation and kind, up to 1.0 BR lower, 20 s "
                       "after a loss"), from_=1, to=5, textvariable=line,
                width=3).pack()
    ui.section(p, "Aircraft")
    chk(ui.row(p, "Attack aircraft", "About 20% of each team"), attackers).pack()
    chk(ui.row(p, "Bombers", "About 25% of each team"), bombers).pack()
    chk(ui.row(p, "Ground targets", "Bombers and attackers hit ground targets"), ground).pack()
    fair_v = tk.BooleanVar(value=v("fair", True))
    chk(ui.row(p, "Fair match", "My team mirrors the enemy's aircraft (the enemy leader mirrors mine)"), fair_v).pack()

    p = tabs["Battle"]
    ui.section(p, "AI", first=True)
    skill_cb = ttk.Combobox(ui.row(p, "AI skill"), state="readonly", width=12, values=[s[0] for s in SKILLS])
    skill_cb.current(v("skill", 1)); skill_cb.pack()
    msl_cb = ttk.Combobox(ui.row(p, "Fighter weapons", "What the AI fighters carry"), state="readonly", width=16,
                          values=[m[0] for m in MISSILES])
    msl_cb.current(v("missiles", 0)); msl_cb.pack()
    ui.section(p, "How it ends")
    chk(ui.row(p, "I respawn when shot down"), respawn).pack()
    ui.section(p, "Start")
    chk(ui.row(p, "Runway start", "Start on a runway near your spot, engines off (a flat 3 km strip is found for it)"),
        runway_v).pack()
    ttk.Radiobutton(ui.row(p, "Fight until one side is wiped out"), variable=waves, value=False,
                    style=ui.on_card("radio")).pack()
    slot = ui.row(p, "Reinforcements", "Lineups start over (20 s after a loss) for this many minutes (0 = forever), "
                  "then fight to the end")
    ttk.Spinbox(slot, from_=0, to=120, textvariable=minutes, width=5).pack(side="left", padx=(0, 4))
    ttk.Label(slot, text="min", style=ui.on_card()).pack(side="left", padx=(0, 14))
    ttk.Radiobutton(slot, variable=waves, value=True, style=ui.on_card("radio")).pack(side="left")
    ui.section(p, "Keys")
    slow_key = tk.IntVar(value=v("slow_key", 7))
    slot = ui.row(p, "Slow motion key", "Press again for normal speed. 0 = off. Not one of your Damage keys")
    ttk.Label(slot, text="Radio message", style=ui.on_card()).pack(side="left", padx=(0, 4))
    ttk.Spinbox(slot, from_=0, to=8, textvariable=slow_key, width=3).pack(side="left")
    repair_key_v = tk.IntVar(value=v("repair_key", 0))
    slot = ui.row(p, "Repair key", "Full repair and rearm, then 60 s cooldown. 0 = off. Not one of your Damage keys")
    ttk.Label(slot, text="Radio message", style=ui.on_card()).pack(side="left", padx=(0, 4))
    ttk.Spinbox(slot, from_=0, to=8, textvariable=repair_key_v, width=3).pack(side="left")

    go = ttk.Button(bar, text="Create air battle")
    go.pack(side="left")
    # 6 Dec: the side panel like Ground Battle's - a preview of where both teams start, the battle recorder, messages
    from PIL import Image, ImageTk
    ui.section(side, "Preview", first=True)
    SIZE = 300
    cv = tk.Canvas(side, width=SIZE, height=SIZE, bg="#10141a", highlightthickness=0)
    cv.pack(anchor="w")
    pv_txt = tk.StringVar(value="")
    ttk.Label(side, textvariable=pv_txt, foreground="#8d9099", wraplength=SIZE, justify="left").pack(anchor="w")
    PV = {"img": None}
    ui.section(side, "Battle recorder")
    rec = gb().Recorder(os.path.join(getattr(mw, "HERE", "."), "Battle logs"))
    rec_txt = tk.StringVar(value="Saves the game's own telemetry during a battle, to check afterwards what happened.")
    rec_btn = ttk.Button(side, text="Start recording")

    def rec_toggle():
        rec_btn.configure(text="Stop recording" if rec.toggle() else "Start recording")
        rec_tick()

    def rec_tick():
        if rec.status:
            rec_txt.set(rec.status)
            rec_lbl.configure(foreground="#ff6b6b" if "NO UNIT" in rec.status or "EMPTY" in rec.status else "#8d9099")
        if not rec.on:
            rec_btn.configure(text="Start recording")
        if rec.on or not rec.status.startswith(("Saved", "Nothing")):
            parent.after(1000, rec_tick)
    rec_btn.configure(command=rec_toggle)
    rec_btn.pack(anchor="w")
    rec_lbl = ttk.Label(side, textvariable=rec_txt, foreground="#8d9099", wraplength=SIZE, justify="left")
    rec_lbl.pack(anchor="w", pady=(2, 0))
    ui.section(side, "Messages")
    log = tk.Text(side, height=7, width=38, wrap="word", state="disabled", font=("Segoe UI", 9))
    log.pack(fill="both", expand=True, pady=(0, 2))

    def preview(*_):
        """Where both teams start (the same geometry as the battle): you in blue, the enemy in red."""
        cv.delete("all")
        dst, spot = get_map()
        if not dst:
            pv_txt.set("Pick a map on the Map Writer tab."); return
        try:
            cfg = {"auto": auto.get(), "match": match_cb.current(), "preset": preset_cb.current(),
                   "br": BR_STEPS[br_cb.current()], "use_br": use_br.get(), "use_preset": use_preset.get()}
            me_id = mw.player_vehicle(wt.get(), "ask3lad_air_player")
            me = DATA["aircraft"].get(me_id)
            era = era_for(cfg, me, me_id)
            jets = (me or {}).get("jet", False) if cfg["auto"] else era[4] in ("jets", "mixed")
            x0, z0, ex, ez = spawns(mw.terrain(dst), spot, jets)[:4]
        except Exception as ex_:
            pv_txt.set(str(ex_)); return
        half = max(abs(ex - x0), abs(ez - z0)) / 2 + 2500
        mx, mz = (x0 + ex) / 2, (z0 + ez) / 2
        box = [mx - half, mz - half, mx + half, mz + half]
        views = sorted(mw.MAPS[dst].get("views", []), key=lambda v_: (v_["box"][2] - v_["box"][0]))
        view = next((v_ for v_ in views if v_["box"][0] <= box[0] and box[2] <= v_["box"][2] and
                     v_["box"][1] <= box[1] and box[3] <= v_["box"][3]), views[-1] if views else None)
        if view is None:
            pv_txt.set("No map picture for this map."); return
        try:
            img = Image.open(io.BytesIO(mw.read_pack(view["img"]))).convert("RGB")
        except (KeyError, OSError):
            pv_txt.set("This map's picture is missing from the map packs."); return
        vb, (W, H) = view["box"], img.size
        crop = (int((box[0] - vb[0]) / (vb[2] - vb[0]) * W), int((vb[3] - box[3]) / (vb[3] - vb[1]) * H),
                int((box[2] - vb[0]) / (vb[2] - vb[0]) * W), int((vb[3] - box[1]) / (vb[3] - vb[1]) * H))
        PV["img"] = ImageTk.PhotoImage(img.crop(crop).resize((SIZE, SIZE), Image.BILINEAR))
        cv.create_image(0, 0, anchor="nw", image=PV["img"])
        w2c = lambda x, z: ((x - box[0]) / (box[2] - box[0]) * SIZE, (box[3] - z) / (box[3] - box[1]) * SIZE)
        cv.create_line(*w2c(x0, z0), *w2c(ex, ez), fill="#cfd8e3", dash=(4, 3))
        for (x, z), col, lab in (((x0, z0), "#4da6ff", "You"), ((ex, ez), "#ff5050", "Enemy")):
            cx, cy = w2c(x, z)
            cv.create_oval(cx - 7, cy - 7, cx + 7, cy + 7, fill=col, outline="black")
            cv.create_text(cx, cy - 10, text=lab, anchor="s", fill=col, font=("Segoe UI", 9, "bold"))
        pv_txt.set("%.1f km apart, starting at about %d m. The enemy comes from the map's middle; the spot is "
                   "picked on the Map Writer page." % (math.hypot(ex - x0, ez - z0) / 1000, 4500 if jets else 2500))

    def sync_state(changed=None):
        # one of the three is always on: without matching, a BR or a preset has to say who flies
        if not auto.get() and not use_br.get() and not use_preset.get():
            (use_preset if changed is auto else auto).set(True)
        for c in (br_chk, pr_chk):
            c.configure(state="disabled" if auto.get() else "normal")
        preset_cb.configure(state="readonly" if use_preset.get() and not auto.get() else "disabled")
        br_cb.configure(state="readonly" if use_br.get() and not auto.get() else "disabled")
        if auto.get():  # the Matching choice only shows with "Match my aircraft"
            match_row.pack(fill="x", pady=1, after=auto_row)
        else:
            match_row.pack_forget()
        for cb in nat_rows:
            cb.configure(state="normal" if custom.get() else "disabled")
    sync_state()

    def say(msg):
        log.configure(state="normal"); log.delete("1.0", "end"); log.insert("end", msg); log.configure(state="disabled")

    def show_me():
        try:
            k = mw.player_vehicle(wt.get(), "ask3lad_air_player")
            p = DATA["aircraft"].get(k)
            me_txt.set("Your aircraft: %s" % ("%s (%s, BR %.1f, %s)" % (p["name"], NAME.get(p["nation"], p["nation"]), p["br"],
                       "helicopter" if p["role"] == "heli" else ("jet" if p["jet"] else "prop")) if p else k))
        except Exception:
            me_txt.set("Your aircraft: unknown (Apply in Ask3lad's app first)")
    show_me()
    parent.bind("<Visibility>", lambda e: (show_me(), preview()))
    for w_ in (match_cb, preset_cb, br_cb):
        w_.bind("<<ComboboxSelected>>", preview)

    def create():
        dst, spot = get_map()
        if not dst:
            say("Pick a map on the Map Writer tab first (and optionally click your spawn spot)."); return
        try:
            cfg = {"auto": auto.get(), "preset": preset_cb.current(), "allies": max(1, int(allies.get())),
                   "enemies": max(1, int(enemies.get())), "skill": skill_cb.current(), "missiles": MISSILES[msl_cb.current()][1],
                   "respawn": respawn.get(), "waves": waves.get(), "minutes": max(0, int(minutes.get())),
                   "attackers": attackers.get(), "bombers": bombers.get(), "ground": ground.get(),
                   "slow_key": max(0, min(8, int(slow_key.get()))), "match": match_cb.current(),
                   "repair_key": max(0, min(8, int(repair_key_v.get()))),
                   "br": BR_STEPS[br_cb.current()], "use_br": use_br.get(), "use_preset": use_preset.get(), "fair": fair_v.get(),
                   "lineup": max(1, min(5, int(line.get()))), "runway": runway_v.get()}
        except (ValueError, tk.TclError):
            say("Team sizes, lineup, minutes and the keys must be numbers."); return
        for key_, what_ in (("slow_key", "slow motion"), ("repair_key", "repair")):
            if cfg[key_] and cfg[key_] in damage_keys(wt.get(), mw):
                say("Radio message %d is one of your Damage keys for this aircraft - pick another %s key "
                    "(or 0 = off)." % (cfg[key_], what_)); return
        if cfg["slow_key"] and cfg["slow_key"] == cfg["repair_key"]:
            say("The repair key and the slow motion key need different radio messages (or 0 for one of them)."); return
        my_n = [n for n, _ in NATIONS if mine_v[n].get()]
        en_n = [n for n, _ in NATIONS if theirs_v[n].get()]
        if custom.get():
            if not my_n or not en_n:
                say("Tick at least one nation for each team (or untick 'Choose the nations myself')."); return
            cfg.update(my_nations=my_n, enemy_nations=en_n)
        mw.save_app_settings(air_battle=dict(cfg, missiles=msl_cb.current(), custom_nations=custom.get(),
                                             my_nations=my_n, enemy_nations=en_n))
        cfg.update(get_sky())
        if spot is None:
            t = mw.terrain(dst)
            spot = ((t.box[0] + t.box[2]) / 2, (t.box[1] + t.box[3]) / 2, 0.0)
        # 15 Dec (Dani): built in the background with a turning circle on the preview, like Ground Battle
        import applog
        folder = wt.get()
        applog.log("Air Battle build: map %s, spot %s, settings %s" % (dst, spot, json.dumps(cfg, default=str)))
        go.configure(state="disabled")
        say("Creating the battle...")
        try:
            out, label, a, e, note = ui.busy_run(parent, [cv], lambda: build_battle(folder, dst, spot, cfg, mw))
        except tk.TclError:
            return  # the program was closed meanwhile
        except Exception as ex:
            applog.error("Air Battle build (%s)" % dst)
            say("Nothing written: %s" % ex); return
        finally:
            try:
                go.configure(state="normal")
            except tk.TclError:
                pass
        preview()
        applog.log("Air Battle build: done -> %s" % out)
        say("Saved: %s\n%s%s\n\nYour team: %s\n\nEnemies: %s\n\n"
            'In game: Single missions > User missions > "Map Writer - Air Battle (%s)"\n'
            "Each Create picks a new random mix of aircraft." % (out, label, note, a, e, mw.MAPS[dst]["label"]))
    go.configure(command=create)
