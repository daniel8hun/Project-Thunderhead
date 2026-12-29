"""Any shell in your ground vehicle's main gun (Customization > Ammo, 6 Dec 2026, Dani).
15 Dec: custom shell values (shell_edit.py) and the tank's OTHER weapons - see patch_tank.

How the game does ammo (checked 6 Dec): every shell type is a game-wide "modification" (char.vromfs
config/modifications.blk - can't be changed) pointing at a block of the same name in the gun's weapon file; the
tank file lists the ones the tank has, and Ask3lad's test-drive mission loads up to 4 of them (bullets0..3 +
bulletsCount0..3 on the "You" unit; "" = the gun's default shell). So a shell from another gun goes in like this:
 - our copy of the main gun (ndx_tankweapons/ndx_ammo_main.blk) = the real gun + that shell's block, copied
   (data/shells.pack); Ask3lad's No Recoil lines come along
 - its name (and its ammo pack) in the tank file's modifications list
 - the slot + count in the mission (his and the Map Writer's)
 - the slot counts must fit the gun (bullets:i of the main gun) - else the last slot got none; "Gun holds" raises it
Tested on a T-90M: M829A3 (120 mm) and 3OF45 (152 mm, impact / radio fuze switch works) fired fine.
A game name can only hold one shell per gun: a shell whose name your gun already has can't come in from another gun.
Our lines end with  // NDX-ammo ; a changed line is kept as //NDX-ammo-was <original>.
Remembered per vehicle in mapwriter_settings.json "tank_ammo": {vehicle: {"slots": [key|None]*4, "n": [int|None]*4,
"cap": int|None, "edit": {shell: {field: value}}, "belt": {gun: ammo name}}}. "belt" = the one kind of ammo
another weapon carries (15 Dec). "edit" = custom shell values (15 Dec, shell_edit.py): shell = a
slot's content (your gun's own shell by its game name, "" = the stock shell, or a shell key from shells.json). Data: data/shells.json + shells.pack from dev/generators/make_shells.py."""
import glob, json, os, re, time, zlib
import tkinter as tk
from tkinter import ttk

HERE = os.path.dirname(os.path.abspath(__file__))
GROUND = "ask3lad_ground_player"
TANK = os.path.join("content", "pkg_local", "gameData", "units", "tankModels", GROUND + ".blk")
ASK_GUN = os.path.join("content", "pkg_local", "gameData", "weapons", "ask3lad", "ask3lad_ground_gun.blk")
WRAP = "gameData/Weapons/ndx_tankweapons/ndx_ammo_main.blk"
MARK, WAS, OURS = "  // NDX-ammo", "//NDX-ammo-was ", "  //NDX-ours "
ORANGE, DIM = "#f59e0b", "#8d9099"
TABS = [("Its own", "own"), ("Same calibre", "cal"), ("Tank guns", "gun"), ("Autocannons", "belt"), ("Ship guns", "naval")]
_d, _pack = {}, {}


def data():
    if not _d:
        try:
            with open(os.path.join(HERE, "shells.json"), encoding="utf-8") as f:
                _d.update(json.load(f))
        except (OSError, ValueError):
            _d.update(shells={}, guns={})
    return _d


def block_text(h):
    if not _pack:
        with open(os.path.join(HERE, "shells.pack"), "rb") as f:
            _pack.update(json.loads(zlib.decompress(f.read())))
    return _pack[h]


SLOT = re.compile(r"\s*(bullets(?:Count)?\d):")


def vehicle(wt):
    """The real vehicle behind Ask3lad's tank file (as map_writer.player_vehicle reads it), "" if unknown."""
    try:
        with open(os.path.join(wt, TANK), encoding="utf-8", errors="replace") as f:
            head = f.read(4000)
    except OSError:
        return ""
    m = re.search(r'include "[^"]*/([^/"]+)\.blk"', head) or re.search(r"// Ask3lad Test Drive 3\.0 player: (\S+)", head)
    return m.group(1) if m else ""


def strip(text, v=None):
    """Our lines out, the originals back. A mission's slot line: the original is kept in a //NDX-ammo-was line that
    also says for which vehicle and what we wrote (OURS vehicle|line); the line after it is the live one.
    17 Dec (Dani: an EMBT showed the Bradley's TOW-2A, twice): Ask3lad's app writes his loadout into the live
    lines' VALUES in place (read in his code: a parser that skips comments, a value-only replace), so our -was
    lines survive his Apply and brought the old vehicle's originals back. With v (the vehicle now) given: an
    original kept for another vehicle is dropped and the live line stays (his), and so does a live line that isn't
    what we wrote. Still open: the same vehicle re-applied in his app with a slot changed to exactly what we wrote.
    (A -was line without OURS is the old format: the original comes back, as before.)"""
    out, pend = [], None
    for line in text.split("\n"):
        if pend:
            (orig, ours, key), pend = pend, None
            m = SLOT.match(line)
            if m and m.group(1) == key:
                live = line[:-len(MARK)] if line.endswith(MARK) else line
                veh, bar, wrote = (ours or "").partition("|")
                mine = ours is None or v is None or (bar and veh == v and live.strip() == wrote)
                out.append(orig if mine else live)
                continue
            out.append(orig)
        if line.lstrip().startswith(WAS):
            orig, tag, ours = line.lstrip()[len(WAS):].partition(OURS)
            m = SLOT.match(orig)
            if m:
                pend = (orig, ours.strip() if tag else None, m.group(1))
            else:
                out.append(orig)
        elif not line.endswith(MARK.strip()):
            out.append(line)
    if pend:
        out.append(pend[0])
    return "\n".join(out)


def his_apply(wt, mw):
    """Ask3lad's app has just applied a vehicle (skins.check_reset): what is in his missions' slots now is his -
    the originals we kept belong to the vehicle before."""
    for p in glob.glob(os.path.join(wt, "UserMissions", "Ask3lad", "*.blk")):
        with open(p, encoding="utf-8", errors="replace", newline="") as f:
            raw = f.read()
        keep = []
        for l in raw.split("\n"):
            core, cr = (l[:-1], "\r") if l.endswith("\r") else (l, "")
            if core.lstrip().startswith(WAS) and SLOT.match(core.lstrip()[len(WAS):]):
                continue
            keep.append((core[:-len(MARK)] if core.endswith(MARK) and SLOT.match(core) else core) + cr)
        if "\n".join(keep) != raw:
            mw.write_atomic(p, "\n".join(keep))


def read(p, v=None):
    with open(p, encoding="utf-8", errors="replace", newline="") as f:
        raw = f.read()
    return raw, strip(raw.replace("\r\n", "\n"), v)


def write(mw, p, raw, new):
    new = new.replace("\n", "\r\n") if "\r\n" in raw else new
    if new != raw:
        mw.write_atomic(p, new)
        return True
    return False


def label(key):
    s = data()["shells"].get(key)
    return "%s %s" % (s["n"], s["tl"]) if s else key


def main_gun(wt, lines):
    """(first Weapon's (w0, w1), gun file stem, Ask3lad's No Recoil lines) - the gun the game really uses."""
    import tank_weapons as tw
    ws = tw.slots(lines)[1]
    if not ws:
        return None, None, []
    stem, extra = ws[0][4][:-4], []
    ask = os.path.join(wt, ASK_GUN)
    if any("ask3lad/ask3lad_ground_gun.blk" in l for l in lines[-6:]) and os.path.isfile(ask):
        with open(ask, encoding="utf-8", errors="replace") as f:
            al = f.read().replace("\r\n", "\n").split("\n")
        m = re.search(r'([^/"]+)\.blk"', al[0]) if al and al[0].startswith("include") else None
        if m:
            stem, extra = m.group(1), al[1:]
    return ws[0][:2], stem.lower(), extra


def mission_files(wt):
    """Ask3lad's missions + the Map Writer's (6 Dec: battles built earlier kept a removed shell). Oldest first, so
    the mission his app wrote last is still the newest one after we rewrite them (his_mission, 19 Dec)."""
    ps = [p for d in ("Ask3lad", "Ask3lad_MapWriter") for p in glob.glob(os.path.join(wt, "UserMissions", d, "*.blk"))]
    return sorted(ps, key=os.path.getmtime)


def you_block(lines):
    """(first, last) line of the "You" unit using Ask3lad's tank, or None."""
    for i, l in enumerate(lines):
        if l.strip() == 'name:t="You"':
            a = next((k for k in range(i - 1, -1, -1) if re.match(r"  \w+\{", lines[k])), i - 1)  # the unit's first
            # line: in a mission his app imported, the ammo lines it adds stand above the name (alpha.26, 19 Dec)
            b = next((k for k in range(i, len(lines)) if lines[k].startswith("  }")), None)
            if b and any('unit_class:t="%s"' % GROUND in lines[k] for k in range(a, b)):
                return a, b
    return None


def set_slots(text, cfg, mark=True, veh=""):
    """The "You" tank's ammo slots in a mission text (our slots / counts; None = leave his)."""
    lines = text.split("\n")
    yb = you_block(lines)
    if not yb:
        return text
    for k in range(yb[0], yb[1]):
        m = re.match(r'(\s*)bullets(Count)?(\d):(\w)=', lines[k])
        if not m:
            continue
        i = int(m.group(3))
        v = (cfg.get("n") or [None] * 4)[i] if m.group(2) else (cfg.get("slots") or [None] * 4)[i]
        if i > 3 or v is None:
            continue
        if not m.group(2):
            v = '"%s"' % data()["shells"].get(v, {}).get("mod", v) if v else '""'
        new = "%sbullets%s%d:%s=%s" % (m.group(1), m.group(2) or "", i, m.group(4), v)
        if new.strip() != lines[k].strip():
            lines[k] = (WAS + lines[k] + OURS + veh + "|" + new.strip() + "\n" + new) if mark else new
    return "\n".join(lines)


_his = [None, None]


def his_mission(wt):
    """The ground mission Ask3lad's app wrote last: his Apply writes only the mission picked there - his test
    drive, or since alpha.26 a Workshop or imported one (19 Dec). No such mission: his test drive."""
    ps = sorted(glob.glob(os.path.join(wt, "UserMissions", "Ask3lad", "*.blk")), key=os.path.getmtime, reverse=True)
    key = [(p, os.path.getmtime(p)) for p in ps]
    if _his[0] != key:
        _his[:] = key, os.path.join(wt, "UserMissions", "Ask3lad", "ask3lad_testdrive.blk")
        for p in ps:
            try:
                with open(p, encoding="utf-8", errors="replace") as f:
                    if you_block(f.read().replace("\r\n", "\n").split("\n")):
                        _his[1] = p
                        break
            except OSError:
                pass
    return _his[1]


def mission_slots(wt):
    """His loadout in the mission his app wrote last: ([4 names], [4 counts]) without our changes."""
    p = his_mission(wt)
    names, counts = [""] * 4, [0] * 4
    if os.path.isfile(p):
        lines = read(p, vehicle(wt))[1].split("\n")
        yb = you_block(lines)
        for k in range(*yb) if yb else ():
            m = re.match(r'\s*bullets(Count)?(\d):\w=("?)([^"]*)\3', lines[k])
            if m and int(m.group(2)) < 4:
                if m.group(1):
                    counts[int(m.group(2))] = int(m.group(4) or 0)
                else:
                    names[int(m.group(2))] = m.group(4)
    return names, counts


def slot_mods(wt, cfg):
    """The game names of the 4 slots' shells, in slot order (yours, else his)."""
    names = mission_slots(wt)[0]
    out = []
    for i, k in enumerate((cfg.get("slots") or [None] * 4)[:4]):
        k = names[i] if k is None else k
        out.append(data()["shells"].get(k, {}).get("mod", k))
    return out


def slot_order(lines, order):
    """The game lists shells in the order of the tank's modifications list, not the mission's slots (6 Dec: the
    T-90M's ATGM, listed before its 3BM60, came first) - so the slots' shells go to the end of the list, in slot
    order (the originals kept as //NDX-ammo-was lines)."""
    tw = __import__("tank_weapons")
    mods = tw.blocks(lines, 0, len(lines), "modifications")
    if not mods:
        return lines
    moved = []
    for name in [n for i, n in enumerate(order) if n and n not in order[:i]]:
        a, b = tw.blocks(lines, 0, len(lines), "modifications")[0]
        bl = tw.blocks(lines, a + 1, b, re.escape(name))
        if not bl:
            continue
        x, y = bl[0]
        block = [l[:-len(MARK)] if l.endswith(MARK) else l for l in lines[x:y + 1]]
        lines[x:y + 1] = [WAS + l for l in lines[x:y + 1] if not l.endswith(MARK)]
        moved += [l + MARK for l in block]
    a, b = tw.blocks(lines, 0, len(lines), "modifications")[0]
    lines[b:b] = moved
    return lines


def loaded(wt, cfg):
    """Rounds in each of the 4 slots: yours, else his."""
    counts = mission_slots(wt)[1]
    return [n if n is not None else counts[i] for i, n in enumerate((cfg.get("n") or [None] * 4)[:4])]


def cfg_for(wt, mw):
    v = mw.player_vehicle(wt, GROUND)
    return v, mw.load_app_settings().get("tank_ammo", {}).get(v) if v != GROUND else None


def belt_text(name):
    """The bullets of a gun's own ammo by its game name (the same ammo from whichever gun we packed it), or None."""
    s = data()["shells"].get(name) or next((x for x in data()["shells"].values() if x["mod"] == name), None)
    return block_text(s["h"]) if s else None


def other_guns(lines):
    """Your tank's other weapons whose ammo we know (15 Dec, Dani: a Bushmaster in the roof MG's place should get its
    belts): [(Weapon number - 1 is the main gun, group, gun file stem)]. The game's own ground guns only."""
    import shell_edit
    ws = __import__("tank_weapons").slots(lines)[1]
    return [(n + 1, s[3], s[4][:-4]) for n, s in enumerate(ws) if n and s[4][:-4] in data()["guns"]
            and (data()["guns"][s[4][:-4]]["own"] or shell_edit.fields(shell_edit.own(s[4][:-4], "")))]


def gone(wt, lines, name):
    """Is this a shell of a weapon that is no longer on the tank? (17 Dec, Dani: the Bradley's TOW launcher swapped
    for a cannon in the Weapons tab, Ask3lad's loadout still had TOW-2A in slot 1 - "Cannot find modification block",
    and the main gun came up without ammo.) Only names we know as some ground gun's own shell."""
    g = data()["guns"]
    have = [s[4][:-4] for s in __import__("tank_weapons").slots(lines)[1]] + [main_gun(wt, lines)[1]]
    return bool(name) and any(name in x["own"] for x in g.values()) and \
        not any(name in g.get(h or "", {}).get("own", {}) for h in have)


def without_gone(wt, cfg, lines):
    """cfg with the slots you left to Ask3lad emptied where his shell belongs to a weapon that is gone."""
    names, cfg = mission_slots(wt)[0], dict(cfg or {})
    slots, n = list((cfg.get("slots") or [None] * 4)[:4]), list((cfg.get("n") or [None] * 4)[:4])
    for i in range(4):
        if slots[i] is None and gone(wt, lines, names[i]):
            slots[i], n[i] = "", 0
            cfg["slots"], cfg["n"] = slots, n
    return cfg


def edit_key(stem, name, main):
    """How a shell's custom values are kept: the main gun's by the slot's content, another weapon's with its gun."""
    return name if main else "w:%s:%s" % (stem, name)


def patch_tank(wt, text, cfg, write_file, counts=(), order=()):
    """Tank text (without our lines) + your shells -> new text. counts / order: the 4 slots' rounds and game names.
    The main gun: shells from other guns + your values, in our copy of it. Another weapon (15 Dec): the ONE kind of
    ammo you picked for it becomes its stock ammo in our copy of that gun (cfg "belt": {gun: name}), with your
    values - pointed at by an override line at the end, so the Weapons tab's own lines in the weapon list are left
    alone. (First try, same day: its belts by name in the 4 slots - in game the roof gun kept firing its stock belt,
    Dani; guns on the MG key have no ammo selector.)"""
    import shell_edit
    lines = text.split("\n")
    wb, stem, extra = main_gun(wt, lines)
    if not wb:
        return text
    guns, sh, edits = data()["guns"], data()["shells"], cfg.get("edit") or {}
    known = stem in guns  # else not one of the game's ground guns (an aircraft gun swapped in): its ammo is left alone
    own = guns[stem]["own"] if known else {}
    counts, order = (list(counts) + [0] * 4)[:4], (list(order) + [""] * 4)[:4]
    others, tail = other_guns(lines), []

    def put_file(ref, text):  # 15 Dec: the folder may not be there yet ("No such file or directory ... .tmp")
        # 28 Dec (Dani: the game still drew the KF41's belt on the M1A2 until it was restarted): the game's
        # interface keeps a weapon file it has read, by its path, for as long as the vehicle's NAME stays the
        # same - and Ask3lad's copy always has the same name. So the file's name carries a mark of its content:
        # another vehicle or other shells = another path. -> the path to write into the tank file
        ref = "%s_%08x.blk" % (ref[:-4], zlib.crc32(text.encode("utf-8")))
        dst = os.path.join(wt, "content", "pkg_local", *ref.split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        write_file(dst, text)
        stem = os.path.basename(ref)[:-13]
        # the ones before it go - but not at once (29 Dec, Dani: after adding a shell the battle "kicks me back into
        # the hangar"): a running game still holds the tank file it read earlier, with the OLD path in it, and its
        # interface stops the battle when that file is gone ("BLK not found: ...ndx_ammo_main_9aec423a.blk" in the
        # game log). Two days cover any game session.
        for old in glob.glob(os.path.join(os.path.dirname(dst), stem + "*.blk")):
            if re.fullmatch(re.escape(stem) + r"(_[0-9a-f]{8})?\.blk", os.path.basename(old)) and old != dst:
                try:
                    if time.time() - os.path.getmtime(old) > 2 * 86400:
                        os.remove(old)
                except OSError:
                    pass
        return ref
    mine_ = [k for k in (cfg.get("slots") or [])[:4] if known and k and k in sh]
    picks = [sh[k] for k in mine_]
    foreign = [(k, sh[k]) for k in mine_ if sh[k]["mod"] not in own]
    gv, gun_values = cfg.get("gun") or {}, __import__("gun_values")  # 19 Dec: the guns' own numbers (Weapons page)
    tuned = gun_values.lines(stem, gv.get(stem))  # + 15 Dec: your values for the gun's own shells
    cv = __import__("crew_voice")  # 20 Dec: shell types the crew has no "loaded" line for get one (crew_voice.FIX)
    for name in ([""] + list(own)) if known else []:
        tuned += cv.fix_lines(name, shell_edit.own(stem, name))
    for name, e in sorted(edits.items()):
        if known and (name == "" or name in own):
            tuned += shell_edit.override_lines(name, shell_edit.own(stem, name), e)
    # 26 Dec: a belt-fed gun's slot counts are belts, its "bullets" line is rounds (ItPsV 90: 15 belts asked, the
    # gun held 250 rounds = 1 belt) - it is made to hold counts x the belt; each barrel of a twin gun has the line
    mag = int((gv.get(stem) or {}).get("mag") or gun_values.stock(stem).get("mag") or 1)
    cap = max(int(cfg.get("cap") or 0), sum(counts) * (mag if mag > 50 else 1))
    tw = __import__("tank_weapons")
    for s in [x for x in tw.slots(lines)[1] if known and x[4] == tw.slots(lines)[1][0][4]]:
        for k in range(s[0], s[1] + 1):  # 6 Dec: over the gun's capacity the last slot got no rounds
            m = re.match(r"(\s*)bullets:i\s*=\s*(\d+)", lines[k])
            if m:
                if cap > int(m.group(2)):
                    lines[k] = WAS + lines[k] + "\n" + "%sbullets:i = %d%s" % (m.group(1), cap, MARK)
                break
    for n, s in enumerate(tw.slots(lines)[1]):
        num, gun, mine = n + 1, s[4][:-4], []
        if not n:
            continue
        if (num, gun) in [(x[0], x[2]) for x in others]:
            belt = (cfg.get("belt") or {}).get(gun)
            # 17 Dec (Dani: missiles / rockets on a coax or added gun): a shell from another gun (a shells.json key)
            body = belt_text(belt) if belt in guns[gun]["own"] else block_text(sh[belt]["h"]) if belt in sh else None
            if body:  # the gun's own stock bullets out, the picked ammo's in (with your values)
                mine = ['"@delete-all:bullet"{}',
                        cv.fix_text(shell_edit.text_apply(body, edits.get(edit_key(gun, belt, False))))]
            else:
                mine = shell_edit.override_lines("", shell_edit.own(gun, ""), edits.get(edit_key(gun, "", False)))
        if "ndx_tankweapons" not in (tw.value(lines, s[0], s[1], "blk") or ""):  # not one of the Weapons page's copies
            mine = mine + gun_values.lines(gun, gv.get(gun))
            if not (mine and mine[0].startswith('"@delete-all')):
                mine = mine + cv.fix_lines("", shell_edit.own(gun, ""))
        rounds = (gv.get(gun) or {}).get("rounds")  # its total rounds: the weapon's own line, like the main gun's above
        for k in range(s[0], s[1] + 1) if rounds else ():
            m = re.match(r"(\s*)bullets:i\s*=\s*(\d+)\s*$", lines[k])  # (a line the Weapons page wrote has its mark)
            if m:
                if int(m.group(2)) != int(rounds):
                    lines[k] = WAS + lines[k] + "\n" + "%sbullets:i = %d%s" % (m.group(1), int(rounds), MARK)
                break
        if mine:
            ref = put_file(WRAP[:-8] + "w%d.blk" % num, "\r\n".join(
                ['include "#/develop/gameBase/gameData/Weapons/groundModels_weapons/%s.blk"' % gun] + mine) + "\r\n")
            tail.append('"@override:commonWeapons" { "@override:Weapon[%d]" { "@override:blk":t = "%s" }}%s' % (num, ref, MARK))
    mods = tw.blocks(lines, 0, len(lines), "modifications")
    if mods:
        a, b = mods[0]
        have = {l.split("{")[0].strip() for l in lines[a + 1:b] if l.startswith("\t") and not l.startswith("\t\t")}
        add = []
        for req, mod in [(s["req"], s["mod"]) for s in picks]:
            for n in (req, mod):
                if n and n not in have:
                    have.add(n)
                    add += ["\t%s {%s" % (n, MARK), "\t}%s" % MARK]
        lines[b:b] = add
        lines = slot_order(lines, order)
    if foreign or tuned:
        no_recoil = any("recoilMultiplier" in l for l in extra)
        out = ['include "#/develop/gameBase/gameData/Weapons/groundModels_weapons/%s.blk"' % stem] + extra + tuned
        done = set()
        for k, s in foreign:
            if s["mod"] in done:
                continue
            done.add(s["mod"])
            body = cv.fix_text(shell_edit.text_apply(block_text(s["h"]), edits.get(k)))
            if no_recoil:
                body = re.sub(r"(?m)^(\s*)recoilMultiplier:r=.*$", r"\1recoilMultiplier:r=0.0", body)
                if "recoilMultiplier" not in body:
                    body = body.replace("  bullet{", "  bullet{\n    recoilMultiplier:r=0.0")
            out += ["", "%s{" % s["mod"], body, "}"]
        ref = put_file(WRAP, "\r\n".join(out) + "\r\n")
        tail.insert(0, '"@override:commonWeapons" { "@override:Weapon[1]" { "@override:blk":t = "%s"}}%s' % (ref, MARK))
    if tail:
        while lines and lines[-1] == "":
            lines.pop()
        lines += tail + [""]
    return "\n".join(lines)


def apply(wt, mw):
    """Your shells on Ask3lad's tank file + his missions (none: both go back to his). Returns True if changed."""
    v, cfg = cfg_for(wt, mw)
    cfg = cfg or {}
    gv = mw.load_app_settings().get("tank_guns", {}).get(v) if v != GROUND else None
    if gv:
        cfg = dict(cfg, gun=gv)
    r = False
    p = os.path.join(wt, TANK)
    if os.path.isfile(p):
        raw, text = read(p)
        cfg = without_gone(wt, cfg, text.split("\n"))
        # 20 Dec: with nothing of yours set, the tank still goes through - for the crew's "loaded" lines alone
        r = write(mw, p, raw, patch_tank(wt, text, cfg, mw.write_atomic, loaded(wt, cfg), slot_mods(wt, cfg))
                  if cfg else patch_tank(wt, text, {}, mw.write_atomic))
    names, counts = mission_slots(wt)
    for m in mission_files(wt):
        raw, text = read(m, vehicle(wt))
        if any(counts) and os.path.basename(os.path.dirname(m)) == "Ask3lad_MapWriter":
            # 26 Dec: a battle built earlier kept the ammo of the vehicle it was built with (KF41: the BMP-2M's
            # 2A42 belt = "Cannot find modification block", no ammo) - his loadout of now goes in first
            text = set_slots(text, {"slots": names, "n": counts}, mark=False)
        r = write(mw, m, raw, set_slots(text, cfg, veh=vehicle(wt)) if cfg else text) or r
    return r


def dress(wt, text, mw):
    """A mission the Map Writer is building: your shells in the "You" tank's slots."""
    cfg = cfg_for(wt, mw)[1]
    p = os.path.join(wt, TANK)
    if os.path.isfile(p):
        cfg = without_gone(wt, cfg, read(p)[1].split("\n"))
    if not cfg:
        return text
    full = dict(cfg)
    names, counts = mission_slots(wt)  # his loadout for the slots you left alone
    full["slots"] = [s if s is not None else names[i] for i, s in enumerate((cfg.get("slots") or [None] * 4))]
    full["n"] = [n if n is not None else counts[i] for i, n in enumerate((cfg.get("n") or [None] * 4))]
    return set_slots(strip(text, vehicle(wt)), full, veh=vehicle(wt))  # marked, so a later Apply can take it back out


PICS = [("apds_fs", "apdsfs_tank"), ("apds", "apds_tank"), ("apcbc", "apcbc_tank"), ("aphebc", "aphebc_tank"),
        ("aphe", "aphe_tank"), ("apcr", "apcr_tank"), ("apbc", "apbc_tank"), ("apc", "apc_tank"), ("ap", "ap_tank"),
        ("sap", "sap_tank"), ("heat_fs", "heat_fs_tank"), ("heat", "heat_tank"), ("hesh", "hesh_tank"),
        ("he_frag_dist", "he_frag_dist_fuse_ship"), ("he_frag_radio", "he_frag_proxi_fuze_ship"), ("he", "he_frag_tank"),
        ("atgm", "atgm"), ("sam", "sam"), ("smoke", "smoke_tank"), ("shrapnel", "shrapnel_tank"),
        ("practice", "practice_tank"), ("rocket", "rocket_tank")]


def icon(name):
    """Overlay fallback for a shell the game's icon data doesn't know (ships' shells): a picture by its type."""
    s = next((x for x in data()["shells"].values() if x["mod"] == name), None)
    bt = (s or {}).get("bt", "").lower()
    return next((pic for k, pic in PICS if bt.startswith(k)), None) if bt else None


def native(lines, stem):
    """Your tank's own shells: [(slot name, shell, type)] - the default one ("") + the ones its file lists."""
    g = data()["guns"].get(stem or "", {})
    mods = __import__("tank_weapons").blocks(lines, 0, len(lines), "modifications")
    have = set()
    if mods:
        a, b = mods[0]
        have = {l.split("{")[0].strip() for l in lines[a + 1:b] if l.startswith("\t") and not l.startswith("\t\t")}
    out = [("", (g.get("def") or ["default shell", ""])[0], (g.get("def") or ["", ""])[1])] if g else []
    return out + [(m, v[0], v[1]) for m, v in g.get("own", {}).items() if m in have]


def build_section(parent, wt, mw):
    """The Ammo page: your slots + your tank's own shells (left), shells from other guns (right). Returns (refresh, save).
    6 Dec (Dani): own shells only on the left, finder tabs by kind of gun, names the way the game shows them."""
    # 15 Dec (Dani: "quite a lot of text gets cut off"): the page fits the smallest window (1250 x 860) and grows with
    # it - no help paragraph, lists that stretch, and two bands across the bottom: the other weapons' ammo (Dani,
    # 23:04: "Keep the main gun and the secondary weapon ammos separate ... the bottom part should show the machine
    # guns and swapped weapons") and Custom values
    cols = ttk.Frame(parent); cols.pack(fill="both", expand=True, padx=12, pady=4)
    cols.columnconfigure(0, weight=5, uniform="c"); cols.columnconfigure(1, weight=6, uniform="c")
    cols.rowconfigure(0, weight=1)

    def tree(master, spec, height):
        t = ttk.Treeview(master, columns=[c for c, _, _ in spec], show="headings", height=height, selectmode="browse")
        for c, w, txt in spec:
            t.heading(c, text=txt, anchor="w"); t.column(c, width=w, anchor="w", stretch=c in ("shell", "type", "gun", "on"))
        t.tag_configure("new", foreground=ORANGE); t.tag_configure("dim", foreground=DIM)
        return t

    # 17 Dec (Dani: "a bit messy now with all the things"): left = what is loaded (the main gun's slots, the other
    # weapons' ammo), right = what can be loaded (ONE list - the gun's own shells are its first tab), bottom = the
    # numbers of whatever is selected
    lcol = ttk.Frame(cols); lcol.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
    left = ttk.LabelFrame(lcol, text="Main gun", padding=8); left.pack(fill="x")
    total = tk.StringVar()
    ttk.Label(left, textvariable=total, foreground=DIM).pack(anchor="w")
    mine = tree(left, (("slot", 40, "Slot"), ("shell", 150, "Shell"), ("type", 110, "Type"), ("n", 60, "Rounds")), 4)
    mine.pack(fill="x", pady=(2, 6))
    f = ttk.Frame(left); f.pack(anchor="w", fill="x")
    ttk.Label(f, text="Rounds in the selected slot:").pack(side="left")
    n_var = tk.IntVar(value=10)
    n_box = ttk.Spinbox(f, from_=0, to=500, textvariable=n_var, width=5, command=lambda: set_n())
    n_box.pack(side="left", padx=6)
    n_box.bind("<Return>", lambda e: set_n()); n_box.bind("<FocusOut>", lambda e: set_n())
    ttk.Label(f, text="Gun holds:").pack(side="left", padx=(12, 0))
    cap_var = tk.IntVar(value=40)
    cap_box = ttk.Spinbox(f, from_=1, to=500, textvariable=cap_var, width=5, command=lambda: set_cap())
    cap_box.pack(side="left", padx=6)
    cap_box.bind("<Return>", lambda e: set_cap()); cap_box.bind("<FocusOut>", lambda e: set_cap())
    f = ttk.Frame(left); f.pack(anchor="w", fill="x", pady=(6, 0))
    ttk.Button(f, text="Empty slot", command=lambda: empty()).pack(side="left")
    ttk.Button(f, text="Back to Ask3lad's", command=lambda: undo()).pack(side="left", padx=6)
    ttk.Button(f, text="Undo all", command=lambda: clear()).pack(side="left")

    def note(master, color, wrap, above=None):
        """A line of text that takes no room while it is empty (above: shown over that button, from the bottom)."""
        var = tk.StringVar()
        lbl = ttk.Label(master, textvariable=var, foreground=color, wraplength=wrap, justify="left")
        show_ = (lambda: lbl.pack(side="bottom", anchor="w", before=above)) if above else (lambda: lbl.pack(anchor="w", pady=(4, 0)))
        var.trace_add("write", lambda *_: show_() if var.get() else lbl.pack_forget())
        return var
    atip = note(left, "#e8c547", 440)  # 8 Dec: a shell that won't work as loaded, in yellow
    tip = note(left, DIM, 440)
    oth = ttk.LabelFrame(lcol, text="Other weapons", padding=8); oth.pack(fill="x", pady=(6, 0))
    ttk.Label(oth, text="Machine guns and swapped-in weapons carry one kind of ammo.", foreground=DIM).grid(
        row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))
    ttk.Label(oth, text="Weapon:").grid(row=1, column=0, sticky="w")
    gun_cb = ttk.Combobox(oth, state="readonly", width=44)
    gun_cb.grid(row=1, column=1, sticky="ew", padx=(6, 0), pady=1)
    ttk.Label(oth, text="Ammo:").grid(row=2, column=0, sticky="w")
    belt_cb = ttk.Combobox(oth, state="readonly", width=30)
    belt_cb.grid(row=2, column=1, sticky="ew", padx=(6, 0), pady=1)
    oth.columnconfigure(1, weight=1)
    oth_note = tk.StringVar()
    ttk.Label(oth, textvariable=oth_note, foreground=DIM).grid(row=3, column=0, columnspan=2, sticky="w")
    edit_box = ttk.LabelFrame(cols, text="Custom values", padding=6)  # 15 Dec (Dani): the selected slot's shell
    edit_box.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))

    right = ttk.LabelFrame(cols, text="Shells for the main gun", padding=8); right.grid(row=0, column=1, sticky="nsew")
    nb = ttk.Notebook(right)
    for t, _ in TABS:
        nb.add(ttk.Frame(nb, height=1), text=t)
    nb.pack(anchor="w", fill="x", pady=(0, 4))
    f = ttk.Frame(right); f.pack(anchor="w", fill="x")
    ttk.Label(f, text="Find:").pack(side="left")
    q = tk.StringVar()
    ttk.Entry(f, textvariable=q, width=24).pack(side="left", padx=6)
    count = tk.StringVar()
    ttk.Label(f, textvariable=count, foreground=DIM).pack(side="left", padx=8)
    res = tree(right, (("shell", 130, "Shell"), ("type", 90, "Type"), ("cal", 40, "mm"), ("gun", 120, "Gun"),
                       ("on", 140, "Used by")), 3)
    put_res = ttk.Button(right, text="Put in the selected slot", command=lambda: put())
    put_res.pack(side="bottom", anchor="w")
    why = note(right, DIM, 520, put_res)
    res.pack(fill="both", expand=True, pady=(4, 4))
    res.bind("<Double-1>", lambda e: put() if res.identify_row(e.y) else None)

    def tab():
        return TABS[nb.index("current")][1] if nb.tabs() else "own"

    # native: every weapon's ammo we can name [(game name, shell, type, gun)]; guns: [(Weapon number, group, gun)],
    # the main gun first; wsel: the one picked in the Other weapons band (an index into guns, 0 = none)
    st = dict(vehicle=None, stem=None, cal=0, own={}, native=[], his=([""] * 4, [0] * 4), cap0=40, cfg=None, note="",
              guns=[], wsel=0, wpick=None, nslot=None, lines=[])

    # 11 Dec (Dani): hover a shell in any of the three lists -> its numbers + the game's penetration clip
    import shell_card
    card = shell_card.Card(parent)

    def of_name(name):  # a shell by its game name -> (name, type, stats)
        nat = next((x for x in st["native"] if x[0] == name), None)
        if nat and nat[3]:
            return nat[1], nat[2], shell_card.shell(mw, "groundmodels_weapons/%s.blk" % nat[3], name)
        sh = data()["shells"].get(name)
        return (sh["n"], sh["tl"], shell_card.shell(mw, sh["src"], sh["mod"])) if sh else None

    def of_slot(i):
        s = ((st["cfg"] or {}).get("slots") or [None] * 4)[int(i)]
        return None if slot_view(int(i))[0] == "- empty -" else of_name(s if s is not None else st["his"][0][int(i)])
    card.watch(mine, of_slot)
    card.watch(res, lambda r: info_of(st["stem"], "" if r == "__default__" else r) if tab() == "own" else of_name(r))

    import shell_edit

    def sel_gun():  # the gun file of the weapon picked in the Other weapons band, or None
        return st["guns"][st["wsel"]][2] if 0 < st["wsel"] < len(st["guns"]) else None

    def info_of(gun, name):  # a gun's own ammo ("" = its stock ammo) -> (name, type, stats)
        g = data()["guns"].get(gun or "", {})
        n, t = (g.get("def") or ["stock ammo", ""]) if name == "" else g.get("own", {}).get(name, [name, ""])
        s = shell_card.shell(mw, "groundmodels_weapons/%s.blk" % gun, name)
        if gun != st["stem"] or not st["vehicle"] or g.get("belt"):
            return n, t, s
        shown = dict({k: v[0] for k, v in g.get("own", {}).items()}, **({"": g["def"][0]} if g.get("def") else {}))
        return n, t, s, shell_card.role(st["vehicle"], gun, name, s.get("type", ""), shown)  # 17 Dec: as the game says it

    def belt_info(gun, name):  # another weapon's ammo: its own, or (17 Dec) a shell from another gun
        return info_of(gun, name) if name == "" or name in data()["guns"].get(gun, {}).get("own", {}) else \
            (of_name(name) or (name, "", {}))

    def slot_gun(name):  # the gun a slot's content belongs to (the main gun unless another weapon has the name)
        nat = next((x for x in st["native"] if x[0] == name), None)
        return nat[3] if nat else st["stem"]

    def key_of(name, gun=None):
        gun = gun or slot_gun(name)
        return edit_key(gun, name, gun == st["stem"])

    def marks():
        for j in range(4):
            nm = slot_name(j)
            mine.set(str(j), "shell", slot_view(j)[0] + (" *" if nm is not None and custom(key_of(nm)) else ""))

    def slot_name(i):  # the shell in a slot ("" = the gun's stock shell), None = empty
        s = ((st["cfg"] or {}).get("slots") or [None] * 4)[i]
        return None if slot_view(i)[0] == "- empty -" else (s if s is not None else st["his"][0][i])

    def custom(key):
        return ((st["cfg"] or {}).get("edit") or {}).get(key) or {}

    def shown(x):  # a number the way a box shows it (never 1e+06)
        return ("%.4f" % x).rstrip("0").rstrip(".")

    pending = []  # the open Custom values boxes' "take what is typed" calls (see save)

    def fill_edit(row=None):
        """The Custom values boxes: the selected slot's shell, or (row = (gun, name) given) a gun's own ammo picked
        in the own-shells list or the Other weapons band. Only what that shell has."""
        for w in edit_box.winfo_children():
            w.destroy()
        pending.clear()
        i = sel_slot()
        if row is not None and st["vehicle"] and st["stem"]:
            gun, name = row
            info = belt_info(gun, name)
        else:
            name = slot_name(i) if i is not None and st["vehicle"] and st["stem"] else None
            gun, info = slot_gun(name), of_name(name) if name is not None else None
        key = key_of(name, gun) if name is not None else None
        # one of the gun's own shells is read from its own data even if another gun's copy has the same name (bug hunt)
        sh = data()["shells"].get(name) if name and name not in data()["guns"].get(gun or "", {}).get("own", {}) else None
        bl = shell_edit.parse(block_text(sh["h"])) if sh else shell_edit.own(gun, name) if name is not None else []
        hint = shell_edit.pen_hint((info or ("", "", {}))[2])
        ed = custom(key) if key is not None else {}
        if hint and ed.get("pen0") == 1.0 and "pen" in ed and shell_edit.rough(bl) and not shell_edit.rough(bl, hint):
            ed["pen"], ed["pen0"] = round(ed["pen"] * round(hint), 1), round(hint)  # set as "x stock" before: the same in mm
        fl = shell_edit.fields(bl, hint, custom(key) if key is not None else None)
        edit_box.configure(text="Custom values" + (" - %s" % info[0] if info and fl else ""))
        if not fl:
            ttk.Label(edit_box, foreground=DIM, text="Select a loaded slot." if name is None else
                      "Nothing to change on this shell.").grid(row=0, column=0, sticky="w")
            return
        def commit(fid, v0, var, w, text):
            raw = var.get().strip().replace(",", ".")
            try:
                val = raw if text else float(raw)
            except ValueError:
                val = None
            ok = val is not None and (bool(re.fullmatch(r"[\w.]+", raw)) if text else
                                      (0 <= val <= 1e6 and (val > 0 or fid in ("filler", "fuze"))))
            e = cfg().setdefault("edit", {}).setdefault(key, {})
            if not ok:  # not a usable value: the box goes back to what it held (your value, else stock)
                var.set(e.get(fid, v0) if text else shown(e.get(fid, v0)))
            elif val == v0:
                e.pop(fid, None)
                var.set(v0 if text else shown(v0))
            else:
                e[fid] = val
            if fid == "pen":  # the figure your penetration is measured against
                e.pop("pen0", None)
                if "pen" in e:
                    e["pen0"] = v0
            if not e:
                cfg()["edit"].pop(key, None)
            try:
                w.configure(foreground=ORANGE if fid in e else "")
            except tk.TclError:
                pass  # the box is already gone (another slot was picked)
            marks()

        for k, (fid, label, v0, text) in enumerate(fl):
            r, c = divmod(k, 4)
            ttk.Label(edit_box, text=label).grid(row=r, column=c * 2, sticky="w", padx=(0 if c == 0 else 18, 4), pady=1)
            cur = custom(key).get(fid, v0)
            var = tk.StringVar(value=cur if text else shown(cur))
            w = ttk.Combobox(edit_box, textvariable=var, width=11, values=shell_edit.tracers(bl) if fid == "tracer" else
                             shell_edit.pack().get("_types", [])) if text \
                else ttk.Entry(edit_box, textvariable=var, width=8)
            w.grid(row=r, column=c * 2 + 1, sticky="w", pady=1)
            w.configure(foreground=ORANGE if fid in custom(key) else "")
            go = lambda e=None, a=(fid, v0, var, w, text): commit(*a)
            for ev in ("<Return>", "<FocusOut>", "<<ComboboxSelected>>"):
                w.bind(ev, go)
            pending.append(go)
        r = (len(fl) + 3) // 4

        def stock_all():
            (cfg().get("edit") or {}).pop(key, None)
            fill_edit(row)
            marks()
        if shell_edit.can_add(bl):  # 15 Dec (Dani): a filler for a shell that never had one
            add_v = tk.BooleanVar(value=bool(custom(key).get("add_filler")))

            def add_filler():
                e = cfg().setdefault("edit", {}).setdefault(key, {})
                for k in ("add_filler", "filler", "extype", "fuze"):
                    e.pop(k, None)
                if add_v.get():
                    e["add_filler"] = True
                if not e:
                    cfg()["edit"].pop(key, None)
                fill_edit(row)
                marks()
            ttk.Checkbutton(edit_box, text="Add an explosive filler and fuze (experimental)", variable=add_v,
                            command=add_filler).grid(row=r, column=4, columnspan=4, sticky="w", padx=18, pady=(4, 0))
        ttk.Button(edit_box, text="Stock values", command=stock_all).grid(row=r, column=0, sticky="w", pady=(4, 0))
        ttk.Label(edit_box, foreground=DIM, text="Orange = changed. Penetration is at 10 m.").grid(
            row=r, column=1, columnspan=3, sticky="w", padx=6, pady=(4, 0))

    def cfg():
        if st["cfg"] is None:
            st["cfg"] = {"slots": [None] * 4, "n": [None] * 4, "cap": None}
        return st["cfg"]

    def slot_view(i):
        """(shell, type, rounds, changed by you?)"""
        c = st["cfg"] or {}
        s, n = (c.get("slots") or [None] * 4)[i], (c.get("n") or [None] * 4)[i]
        name = s if s is not None else st["his"][0][i]
        rounds = n if n is not None else st["his"][1][i]
        new = s is not None or n is not None
        if rounds == 0 and (name == "" or s is None):
            return "- empty -", "", 0, new
        nat = next((x for x in st["native"] if x[0] == name), None)
        if nat:
            return nat[1], nat[2], rounds, new
        sh = data()["shells"].get(name)
        return (sh["n"], sh["tl"], rounds, new) if sh else (name, "", rounds, new)

    def show(keep=None):
        # bug hunt, 16 Dec: the selection has to be read BEFORE the rows are rebuilt - changing "Main gun holds" or
        # pressing "Undo all" used to jump back to slot 1
        keep = keep or (mine.selection() or ("0",))[0]
        mine.delete(*mine.get_children())
        tot = 0
        for i in range(4):
            n, t, r, new = slot_view(i)
            name = slot_name(i)
            tot += r
            mine.insert("", "end", iid=str(i), values=(i + 1, n + (" *" if name is not None and custom(key_of(name)) else ""), t, r),
                        tags=("new",) if new else ())
        mine.selection_set(keep or (mine.selection() or ("0",))[0])
        cap = (st["cfg"] or {}).get("cap") or st["cap0"]
        total.set("%d rounds loaded   (orange = changed, * = custom values)" % tot)
        tip.set(st["note"] or ("More loaded than the gun holds - it is made to hold them." if tot > cap else ""))
        warn = []
        try:
            import radar_extras
            others = radar_extras.vehicle_sensors(wt.get(), mw)[1]
        except Exception:
            others = None
        for i in range(4):  # a beam-riding missile from another gun needs the sensor your tank may not have
            k = ((st["cfg"] or {}).get("slots") or [None] * 4)[i]
            sh = data()["shells"].get(k or "")
            if sh and others is not None and not any("laserbeamriding" in x for x in others) and \
                    re.search(r"beamRider:b=yes", block_text(sh["h"])):
                warn.append("Slot %d: %s rides a laser beam - add the Beam-riding sensor (Radar tab > Extra sensors), "
                            "or it flies blind." % (i + 1, sh["n"]))
        for i in range(4):  # 15 Dec: a name no weapon on this tank has (a swapped-in gun taken off again)
            nm = slot_name(i)
            if nm and nm not in data()["shells"] and not any(x[0] == nm for x in st["native"]) and nm not in st["own"]:
                warn.append("Slot %d: no weapon on this tank has %s - the slot stays empty in the game." % (i + 1, nm))
            elif nm and ((st["cfg"] or {}).get("slots") or [None] * 4)[i] is None and gone(wt.get(), st["lines"], nm):
                warn.append("Slot %d: %s belongs to a weapon that is no longer on this tank - the slot is left empty "
                            "in the game. Put another shell in it, or press Empty." % (i + 1, slot_view(i)[0]))
        atip.set("\n".join("\u26a0 " + x for x in warn))
        # 17 Dec (Dani: "the round adder is a bit busted"): the Rounds box belongs to ONE slot. Clicking another slot
        # used to hand the box's number to that slot (the box loses the cursor after the selection has moved).
        st["nslot"] = sel_slot()
        if st["nslot"] is not None:
            n_var.set(slot_view(st["nslot"])[2])

    def sel_slot():
        s = mine.selection()
        return int(s[0]) if s else None

    def on_mine(*_):
        set_n()  # what was typed for the slot the box belonged to
        i = st["nslot"] = sel_slot()
        if i is not None:
            n_var.set(slot_view(i)[2])
        fill_edit()
    mine.bind("<<TreeviewSelect>>", on_mine)

    tab_ = tab

    def search(*_):
        words, tab = q.get().lower().split(), tab_()
        res.delete(*res.get_children())
        why.set("")
        res.heading("on", text="Role" if tab == "own" else "Used by")
        if tab == "own":  # the main gun's own shells (they used to be a second list on the left)
            rows = [x for x in st["native"] if all(w in (x[1] + " " + x[2]).lower() for w in words)]
            for m, n, t, _ in rows:
                what = (info_of(st["stem"], m) + (None,))[3]
                res.insert("", "end", iid=m or "__default__", values=(n, t, st["cal"] or "", "this gun", (
                    ("\u2605 " if what["kind"] == "recommended" else "") + what["badge"]) if what else ""))
            count.set("%d shells" % len(rows))
            return
        rows, taken = {}, {m for g in st["guns"][1:] for m in data()["guns"][g[2]]["own"]}
        for k, s in data()["shells"].items():
            if s["mod"] in st["own"] or s["mod"] in taken:  # a weapon of yours has a shell under that name: it can't
                continue                                      # come in (and yours are left)
            if tab == "cal" and (s["cat"] == "naval" or s["cal"] != st["cal"]):
                continue
            if tab != "cal" and s["cat"] != tab:
                continue
            if not all(w in (s["n"] + " " + s["tl"] + " " + s["gun"] + " " + " ".join(s["on"])).lower() for w in words):
                continue
            r = rows.setdefault((s["cal"], s["n"], s["tl"]), [k, [], []])  # the same shell from several guns: one row
            if s["gun"] not in r[1]:
                r[1].append(s["gun"])
            r[2] += [v for v in s["on"] if v not in r[2]]
        hits = sorted(rows.items())
        for (cal, n, t), (k, guns, on) in hits[:1500]:
            res.insert("", "end", iid=k, values=(n, t, cal or "", guns[0] + (" +%d" % (len(guns) - 1) if len(guns) > 1 else ""),
                                                 ", ".join(on[:3]) + (" +%d" % (len(on) - 3) if len(on) > 3 else "")))
        count.set("%d shells" % len(hits) if len(hits) <= 1500 else "%d shells (first 1500)" % len(hits))
        why.set("")
    q.trace_add("write", search)
    nb.bind("<<NotebookTabChanged>>", search)

    def put():
        i, sel = sel_slot(), res.selection()
        if i is None or not sel or not st["vehicle"]:
            return
        k = "" if sel[0] == "__default__" else sel[0]
        c = cfg()
        nm = slot_name(i)
        if nm and c["slots"][i] is None and nm not in st["own"] and not gone(wt.get(), st["lines"], nm):
            # 28 Dec (Dani's 90 mm shell went into the Spike's slot of the KF41: the launcher showed 0)
            why.set("Slot %d holds %s - that is another weapon's ammo, and a shell here would leave that weapon "
                    "empty. Use another slot, or press 'Empty slot' first if you mean it." % (i + 1, slot_view(i)[0]))
            return
        s = data()["shells"].get(k) if tab() != "own" else None
        if s:
            clash = [j for j in range(4) if j != i and (c["slots"][j] or "") in data()["shells"]
                     and data()["shells"][c["slots"][j]]["mod"] == s["mod"] and c["slots"][j] != k]
            if clash:
                why.set("Slot %d has another shell under the same game name - only one of them fits the gun." % (clash[0] + 1))
                return
        c["slots"][i] = k
        if slot_view(i)[2] == 0:
            c["n"][i] = 10
        why.set("")
        show(str(i))

    def set_n():
        i = st["nslot"]
        try:
            n = int(n_var.get())
        except (tk.TclError, ValueError):
            return
        if i is not None and st["vehicle"] and 0 <= n <= 500 and n != slot_view(i)[2]:
            if slot_view(i)[0] == "- empty -":
                # 15 Dec (Dani): rounds on an empty slot turned it into the main gun's stock shell (a nameless slot
                # with rounds is exactly that) - looked like the roof gun's stock ammo changing into DM12A1
                n_var.set(0)
                tip.set("This slot is empty - put a shell in it first, then set its rounds.")
                return
            cfg()["n"][i] = n
            show()

    def empty():
        i = sel_slot()
        if i is not None and st["vehicle"]:
            cfg()["slots"][i], cfg()["n"][i] = "", 0
            show(str(i))

    def set_cap():
        try:
            n = int(cap_var.get())
        except (tk.TclError, ValueError):
            return
        if st["vehicle"] and 1 <= n <= 500:
            cfg()["cap"] = None if n == st["cap0"] else n
            show()

    def undo():
        i = sel_slot()
        if i is not None and st["cfg"]:
            st["cfg"]["slots"][i] = st["cfg"]["n"][i] = None
            show(str(i))

    def clear():
        # 15 Dec (bug hunt): "Undo all" is the slots' button - it used to throw away the custom values and the other
        # weapons' ammo as well, while the Other weapons band went on showing the old pick
        keep = {k: v for k, v in (st["cfg"] or {}).items() if k in ("edit", "belt") and v}
        st["cfg"] = dict({"slots": [None] * 4, "n": [None] * 4, "cap": None}, **keep) if keep else None
        cap_var.set(st["cap0"])
        show()

    def list_other(*ev):
        """The Other weapons band: the picked weapon's kinds of ammo, the one it carries selected."""
        st["wsel"] = gun_cb.current() + 1 if st["guns"][1:] else 0
        gun = sel_gun()
        if not gun:
            belt_cb.configure(values=[]); belt_cb.set("")
            gun_cb.configure(state="disabled"); belt_cb.configure(state="disabled")
            oth_note.set("No other weapon with ammo we know on this tank." if st["vehicle"] else "")
            return
        gun_cb.configure(state="readonly"); belt_cb.configure(state="readonly")
        g = data()["guns"][gun]
        now = ((st["cfg"] or {}).get("belt") or {}).get(gun, "")
        # 19 Dec (Dani: "2 of the same ammo, but one saying stock"): the gun's own ammo that IS its stock ammo (same
        # name and same numbers) is listed once, as stock
        same = [k for k, x in g["own"].items() if g.get("def") and list(x[:2]) == list(g["def"][:2])
                and shell_edit.own(gun, k) == shell_edit.own(gun, "")]
        now = "" if now in same else now
        names = [""] + [k for k in g["own"] if k not in same] + (
            [now] if now in data()["shells"] and now not in g["own"] else [])
        belt_cb.names = names
        belt_cb.configure(values=["%s  %s%s" % (tuple(belt_info(gun, m)[:2]) + ("  (stock)" if m == "" and g.get("def") else "",)) for m in names])
        belt_cb.current(names.index(now) if now in names else 0)
        oth_note.set("Its numbers are in Custom values below." if ev else "")
        if ev:
            st["wpick"] = gun
            fill_edit((gun, belt_cb.names[belt_cb.current()]))

    def pick_belt(*_):
        gun = sel_gun()
        if not gun or belt_cb.current() < 0:
            return
        name = belt_cb.names[belt_cb.current()]
        belts = cfg().setdefault("belt", {})
        belts.pop(gun, None)
        if name:
            belts[gun] = name
        oth_note.set("%s it is. Press Apply." % belt_info(gun, name)[0])
        fill_edit((gun, name))

    gun_cb.bind("<<ComboboxSelected>>", list_other)
    belt_cb.bind("<<ComboboxSelected>>", pick_belt)
    res.bind("<<TreeviewSelect>>", lambda e: fill_edit(  # one of the gun's own shells: its numbers below
        (st["stem"], "" if res.selection()[0] == "__default__" else res.selection()[0]))
        if res.selection() and tab() == "own" and st["stem"] else None)

    def refresh():
        keep_slot = (mine.selection() or ("0",))[0]
        w = wt.get()
        v = mw.player_vehicle(w, GROUND)
        p = os.path.join(w, TANK)
        found = v != GROUND and os.path.isfile(p)
        lines = read(p)[1].split("\n") if found else []
        wb, stem, _ = main_gun(w, lines) if found else (None, None, None)
        found = bool(stem)  # his default file only points at the game's tank: no gun to read until he Applies one
        st.update(vehicle=v if found else None, stem=None, own={}, native=[], cal=0, note="", nslot=None, lines=[])
        if found:
            import tank_weapons as tw
            st["lines"] = lines
            g = data()["guns"].get(stem or "")
            st.update(stem=stem, own=(g or {}).get("own", {}), native=[x + (stem,) for x in native(lines, stem)])
            st["guns"] = [(1, "primary", stem)] + other_guns(lines)
            st["cap0"] = int(tw.value(lines, wb[0], wb[1], "bullets") or 0) if wb else 0
            st["cal"] = next((s["cal"] for s in data()["shells"].values() if s["src"].endswith("/%s.blk" % stem)), 0)
            st["his"] = mission_slots(w)
            try:
                import skins
                name = skins.nice(v)
            except Exception:
                name = v
            left.configure(text="Main gun: %s - %s" % (tw.nice(stem + ".blk"), name))
            gun_cb.configure(values=["%s - %s" % (tw.GROUPS.get(grp, grp), tw.nice(gun + ".blk")) for _, grp, gun in st["guns"][1:]])
            if not g:
                st["note"] = "Your main gun isn't one of the game's own ground guns, so shells can't be swapped in."
        else:
            left.configure(text="Main gun")
            st["guns"] = []
            gun_cb.configure(values=[])
            st["note"] = "Not set yet - Apply a ground test drive in Ask3lad's app, then 'Reload vehicles'."
        if not data()["shells"]:
            st["note"] = "shells.json is missing from the data folder."
        c = mw.load_app_settings().get("tank_ammo", {}).get(v) if found else None
        st["cfg"] = json.loads(json.dumps(c)) if c else None
        cap_var.set((c or {}).get("cap") or st["cap0"])
        if st["guns"][1:]:
            belts, others = (c or {}).get("belt") or {}, [g[2] for g in st["guns"][1:]]
            first = next((k for k, g in enumerate(others) if g in belts),  # one with ammo you picked, else one with a
                         next((k for k, g in enumerate(others) if data()["guns"][g]["own"]), 0))  # choice to make
            gun_cb.current(others.index(st["wpick"]) if st["wpick"] in others else first)  # the one you picked stays
        else:
            gun_cb.set("")
        list_other()
        show(keep_slot)  # bug hunt: Apply (it reloads the page) used to jump back to slot 1
        search()

    def save():
        if not st["vehicle"]:
            return
        # bug hunt, 16 Dec: a value typed but not confirmed with Enter was lost on Apply (clicking a button doesn't
        # take the cursor out of the box) - whatever is in the boxes now counts
        for go in list(pending):
            go()
        set_n(); set_cap()
        ta = mw.load_app_settings().get("tank_ammo", {})
        c = st["cfg"]
        if c and (any(x is not None for x in c["slots"] + c["n"]) or c.get("cap") or c.get("edit") or c.get("belt")):
            ta[st["vehicle"]] = c
        else:
            ta.pop(st["vehicle"], None)
        mw.save_app_settings(tank_ammo=ta)

    return refresh, save
