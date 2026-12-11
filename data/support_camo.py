"""Game camos on the support aircraft (Customization > Camo, 10 Dec).
The support aircraft is spawned by the game from your tank, so no mission can give it a skin, and the game looks
camos up by the real aircraft's file name, which Ask3lad's copy doesn't have. What works (tested in game):
- the mission holds a hidden, never-spawned real aircraft of the same type wearing the camo ("carrier"), so the
  game loads that camo's textures when the mission loads;
- Ask3lad's copy of the support aircraft gets a default_skin block that points at those loaded textures by name
  (the cache file the game itself uses, from data/air_camos.json).
A mission WITHOUT the carrier shows "Skin texture ... not found" at load, so the carrier goes into every mission
your tank is in (Ask3lad's own and the Map Writer's) before the aircraft file is touched.
An Apply in Ask3lad's app wipes both parts (skins.check_reset clears the pick)."""
import json, os, re

MARK = "// NDX-support-camo"
WAS = "//NDX-camo-was "  # the aircraft's own default_skin lines, kept as comments so "no override" puts them back
CARRIER = "NDX_SkinCarrier"
TANK = 'unit_class:t="ask3lad_ground_player"'
FOLDERS = ("Ask3lad", "Ask3lad_MapWriter")
_data = None


def data():
    global _data
    if _data is None:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "air_camos.json"), encoding="utf-8") as f:
                _data = json.load(f)
        except (OSError, ValueError):
            _data = {}
    return _data


def camos(air):
    return sorted(data().get((air or "").lower(), {}))


def root(wt):
    """The game folder as the game itself writes it: real upper/lower case, forward slashes."""
    return os.path.realpath(wt).replace("\\", "/").rstrip("/")


def tex_file(wt, row):
    """-> (the cache file to point at for one texture, is it on the disk). The game downloads either the small file
    (lod2) or the full one (lod0) and the other may never arrive - Su-24M "algeria" came small, F7F-3 "late_usmc"
    full (11 Dec; what decides is not known) - so go by what is in the cache, the small one first."""
    paths = ["%s/cache/content/%s/%s.ddsx" % (root(wt), h[:2], h[2:]) for h in row[1:]]
    return next(((p, True) for p in paths if os.path.isfile(p)), (paths[0], False))


def block(wt, air, camo):
    rows = "".join('\treplace_tex {\n\t\tfrom:t = "%s"\n\t\tto:t = "%s"\n\t}\n' % (row[0], tex_file(wt, row)[0])
                   for row in data()[air.lower()][camo])
    return "default_skin {  %s %s\n%s}\n" % (MARK, camo, rows)


def strip(text):
    """Take our block out and put the aircraft's own default_skin back."""
    text = re.sub(r"(?ms)^default_skin \{  %s[^\n]*\n.*?^\}\n" % re.escape(MARK), "", text)
    return re.sub(r"(?m)^%s" % re.escape(WAS), "", text)


def put(text, blk):
    text = strip(text)
    text = re.sub(r"(?ms)^default_skin\s*\{\n.*?^\}\n", lambda m: re.sub(r"(?m)^", WAS, m.group(0).rstrip("\n")) + "\n", text)
    m = re.search(r"(?m)^user_skin\s*\{", text)
    return text[:m.start()] + blk + text[m.start():] if m else text.rstrip("\n") + "\n" + blk


def pick(wt, mw):
    """-> (support aircraft, picked camo or None); (None, None) if Ask3lad wrote no support aircraft."""
    r = __import__("support_loadout").read_support(wt, raw=True)
    if not r:
        return None, None
    camo = mw.load_app_settings().get("support_camo", {}).get(r[3])
    return r[3], camo if camo in camos(r[3]) else None


def dress(text, air, camo):
    """The carrier in one mission (text with \\n line ends): in if a camo is picked and your tank is there, else out."""
    text = re.sub(r'(?ms)^  armada\{\n    name:t="%s"\n.*?^  \}\n\n?' % CARRIER, "", text)
    if not camo or TANK not in text:
        return text
    unit = ('  armada{\n    name:t="%s"\n    tm:m=[[1, 0, 0] [0, 1, 0] [0, 0, 1] [0, 1500, 0]]\n    unit_class:t="%s"\n'
            '    objLayer:i=1\n    closed_waypoints:b=no\n    isShipSpline:b=no\n    shipTurnRadius:r=100\n    weapons:t=""\n'
            '    bullets0:t=""\n    bullets1:t=""\n    bullets2:t=""\n    bullets3:t=""\n    bulletsCount0:i=0\n'
            '    bulletsCount1:i=0\n    bulletsCount2:i=0\n    bulletsCount3:i=0\n    crewSkillK:r=0\n    applyAllMods:b=no\n\n'
            '    props{\n      skin:t="%s"\n      isDelayed:b=yes\n      army:i=1\n      count:i=1\n      free_distance:r=70\n'
            '      floating_distance:r=50\n      minimum_distance_to_earth:r=20\n      altLimit:r=12000\n'
            '      attack_type:t="fire_at_will_gnd"\n      skill:i=5\n      use_search_radar:b=yes\n'
            '      canLeaveRouteForAtack:b=yes\n      allowAntimissile:b=yes\n\n      plane{\n        wing_formation:t="Diamond"\n'
            '        row_distances:r=3\n        col_distances:r=3\n        super_formation:t="Diamond"\n'
            '        super_row_distances:r=1.5\n        super_col_distances:r=1.5\n        ai_skill:t="ACE"\n'
            '        task:t="FLY_WAYPOINT"\n      }\n    }\n\n    way{}\n  }\n\n' % (CARRIER, air, camo))
    m = re.search(r"(?m)^  armada\{\n", text) or re.search(r"(?m)^units\{\n", text)
    if not m:
        return text
    at = m.start() if m.group(0).startswith("  armada") else m.end()
    return text[:at] + unit + text[at:]


def missions(wt, mw, air, camo):
    """Carrier in / out of every mission file of ours and Ask3lad's. -> (files changed, files that couldn't be written)."""
    changed, failed = 0, []
    for folder in FOLDERS:
        d = os.path.join(wt, "UserMissions", folder)
        for fn in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            p = os.path.join(d, fn)
            if not fn.endswith(".blk"):
                continue
            try:
                with open(p, encoding="utf-8", errors="replace", newline="") as fh:
                    raw = fh.read()
            except OSError:
                continue
            i = raw.find('name:t="%s"' % CARRIER)
            seg = raw[i:i + 1500] if i >= 0 else ""
            right = 'unit_class:t="%s"' % air in seg and 'skin:t="%s"' % camo in seg
            if (right if camo and TANK in raw else i < 0):
                continue  # already as it should be - no need to go through the whole file
            old = raw.replace("\r\n", "\n")
            new = dress(old, air, camo)
            if new == old:
                continue
            if new.count("{") != new.count("}"):
                failed.append(fn)
                continue
            mode = os.stat(p).st_mode
            try:
                os.chmod(p, mode | 0o200)  # Ask3lad's files may be read-only
                mw.write_atomic(p, new.replace("\n", "\r\n") if "\r\n" in raw else new)
                changed += 1
            except OSError:
                failed.append(fn)
            finally:
                try:
                    os.chmod(p, mode)
                except OSError:
                    pass
    return changed, failed


def apply(wt, mw):
    """Put the picked camo on the current support aircraft, or take ours off. Missions first: the aircraft file
    only gets the camo when every mission has its carrier. Returns True if the aircraft file changed."""
    air, camo = pick(wt, mw)
    if not air:
        return False
    _, failed = missions(wt, mw, air, camo)
    if failed:
        camo = None
    path, text, crlf, _ = __import__("support_loadout").read_support(wt, raw=True)
    new = put(text, block(wt, air, camo)) if camo else strip(text)
    if new != text and new.count("{") == new.count("}"):
        mw.write_atomic(path, new.replace("\n", "\r\n") if crlf else new)
    if failed:
        raise OSError("support camo left off - couldn't write the hidden aircraft into %s" % ", ".join(failed[:3]))
    return new != text


def state(wt, mw):
    """For the Apply message: '' / what is on now / what is wrong."""
    air, camo = pick(wt, mw)
    if not camo:
        return ""
    r = __import__("support_loadout").read_support(wt, raw=True)
    on = bool(r) and ("%s %s\n" % (MARK, camo)) in r[1]
    if not on:
        return "! support aircraft camo NOT in the aircraft file"
    new = not all(tex_file(wt, row)[1] for row in data()[air.lower()][camo])  # the game hasn't downloaded it yet
    return "support aircraft camo: %s%s" % (camo, " (new to this PC: if the game says 'Skin texture not found', "
                                                  "start any battle once, then Apply again)" if new else "")
