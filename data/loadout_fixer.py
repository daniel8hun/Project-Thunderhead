"""Ask3lad Loadout Fixer - gives your Ask3lad test-drive aircraft the equipment its weapons need.

Ask3lad's Weapon Override hangs any weapon on any aircraft, but guided weapons also need gear on the
aircraft itself: a targeting camera, a laser designator, a working targeting pod, a datalink pod.
This tool adds that gear to the aircraft file Ask3lad writes (ask3lad_air_player.blk), right after
every Apply in his app. Every line it adds ends with "// LoadoutFixer", so "Remove my changes" (or
Ask3lad's own Restore) takes it back out cleanly. Nothing else in his file is touched.

Before writing, it checks that every game file it points to still exists in your current game
(aces.vromfs.bin), so a game update can't make it write a broken aircraft.
Needs Python 3; before Python 3.14 also the "zstandard" package (the .bat installs it).
"""
import json, os, re, struct, sys, time, shutil

HERE = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
MARK = "// LoadoutFixer"
PLAYER_REL = os.path.join("content", "pkg_local", "gameData", "flightModels", "ask3lad_air_player.blk")
ASK3LAD_HEAD = "// Ask3lad Test Drive 3.0 player:"
# older aircraft (no WeaponSlots): Ask3lad writes the injected weapons to this preset file instead
CUSTOM_REL = os.path.join("content", "pkg_local", "gameData", "flightModels", "weaponPresets", "ask3lad_air_custom.blk")
SPLIT = MARK + " preset file"
SETTINGS = os.path.join(HERE, "loadout_fixer_settings.json")
BACKUPS = os.path.join(HERE, "backups")

# Game files this tool points to. Checked against your game before every write.
REQ = {
    "laser":   "gameData/sensors/LaserDesignatorSensor.blk",
    "tracker": "gameData/sensors/ir_tracker_tgp.blk",
    "dummy":   "gameData/Weapons/dummy_weapon.blk",
    "apk9":    "gameData/Weapons/equipment/su_apk_9.blk",
    # 9 Dec: the other plain datalink pods (a missileCommandLine payload, nothing else - like the APK-9)
    "asw55":   "gameData/Weapons/equipment/is_asw_55_pod.blk",
    "kd88":    "gameData/Weapons/equipment/ch_kd88_datalink_pod.blk",
    "dlin":    "gameData/Weapons/equipment/uk_data_lin_pod.blk",
}
PARTS = [  # key, label, needs
    ("laser",  "Laser designator (Hellfire, Kh-38ML, laser bombs)", ["laser"]),
    ("camera", "Targeting camera (camera-aimed weapons, Ask3lad's Fire and Forget)", ["dummy"]),
    ("pod",    "Make injected targeting pods work (Damocles, Litening...)", ["tracker"]),
    ("apk9",   "Datalink pod for weapons you steer through their camera (Kh-59, KD-88, Walleye ER/DL, GBU-15, "
               "SLAM-ER, AGM-130, Martel...)", ["apk9", "asw55", "kd88", "dlin"]),
    ("aim",    "Bomb and rocket aiming (CCIP / CCRP) when the loadout has bombs or rockets", []),
    ("names",  "Show real weapon names on the HUD (not 'ask3lad_light_0' / 'ask3lad_gpod_0')", []),
    ("belts",  "Keep the gun belt I picked in Ask3lad's app (his 'all upgrades' turns it into the stealth belt)", []),
]
MISSION_REL = os.path.join("UserMissions", "Ask3lad", "ask3lad_testdrive_air.blk")
GUN_RE = re.compile(r'trigger:t\s*=\s*"(machine gun|cannon|additional gun|gunner\d+)"')

# 9 Dec: weapons you steer through their own camera after launch (designationSourceType "shellFpv" in the game
# files, 2.61) - they need a datalink pod (a missileCommandLine payload) on the aircraft. Which pod: what their
# carriers fly (Kh-59: APK-9, KD-88: its pod, Martel: the UK one); Western ones mostly AN/ASW-55.
FPV = ("ch_kd_88_missile_ir", "ch_kd_88_missile_tv", "cn_cm_502kg_he", "fr_aj_168", "il_spice_250", "is_delilah",
       "rs_kosava_3_tm", "spike_er", "spike_nlos", "su_kh_59", "su_lmur", "uk_pgm_2000", "uk_pgm_500",
       "us_2000lb_agm_130a", "us_2000lb_gbu_15v", "us_agm_62a_2_erdl", "us_agm_84h_slam_er", "us_agm_84k_slam_er",
       "us_gbu_53")
FPV_RE = re.compile(r"(?:^|/)(%s)[\w]*\.blk" % "|".join(FPV))


def datalink_for(name):
    """The datalink pod (REQ key) for a camera-steered weapon."""
    return "apk9" if name.startswith(("su_", "rs_")) else "kd88" if name.startswith(("ch_", "cn_")) else \
        "dlin" if name.startswith("fr_aj") else "asw55"


WT_GUESSES = [r"D:\SteamLibrary\steamapps\common\War Thunder",
              r"C:\Program Files (x86)\Steam\steamapps\common\War Thunder",
              os.path.expandvars(r"%LOCALAPPDATA%\WarThunder")]
WT_GUESSES += [d + r":\SteamLibrary\steamapps\common\War Thunder" for d in "CEFG"]
WT_GUESSES += [d + r":\Games\War Thunder" for d in "CDEF"]


def find_wt():
    for d in WT_GUESSES:
        if os.path.isfile(os.path.join(d, "aces.vromfs.bin")):
            return d
    return ""


def load_settings():
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_settings(**kw):
    st = load_settings()
    st.update(kw)
    try:
        write_atomic(SETTINGS, json.dumps(st, indent=1))
    except OSError:
        pass


def write_atomic(path, text):
    """Write to a temp file and swap it in, so the game never sees a half-written file."""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)


# ---------------------------------------------------------------- game archive (file list only)
K1 = struct.pack("<4I", 0xAA55AA55, 0xF00FF00F, 0xAA55AA55, 0x12481248)
K2 = struct.pack("<4I", 0x12481248, 0xAA55AA55, 0xF00FF00F, 0xAA55AA55)
_cache = {}
GAME_VERSION = {}


def unzstd(blob):
    """Zstandard decompression: Python's own module (3.14 and newer), else the "zstandard" package. So a Python too
    new for a ready-made zstandard package still works."""
    try:
        from compression import zstd
    except ImportError:
        import zstandard
        return zstandard.ZstdDecompressor().decompressobj().decompress(blob)
    return zstd.ZstdDecompressor().decompress(blob)


def game_files(wt):
    """(version, set of lower-case paths) inside aces.vromfs.bin. Cached until the file changes."""
    path = os.path.join(wt, "aces.vromfs.bin")
    st = os.stat(path)
    key = (path, st.st_mtime_ns, st.st_size)
    if key in _cache:
        return _cache[key]
    raw = open(path, "rb").read()
    magic, _plat, _size, packed = struct.unpack_from("<4sIII", raw)
    if magic not in (b"VRFx", b"VRFs"):
        raise ValueError("aces.vromfs.bin has an unknown format (%r) - the game changed its archive layout" % magic)
    version = ".".join(str(b) for b in reversed(raw[20:24])) if magic == b"VRFx" else "?"
    off = 24 if magic == b"VRFx" else 16
    body = bytearray(raw[off:off + (packed & 0x3FFFFFF)])
    body[:16] = bytes(a ^ b for a, b in zip(body[:16], K1))
    end = len(body) & ~3
    body[end - 16:end] = bytes(a ^ b for a, b in zip(body[end - 16:end], K2))
    data = unzstd(bytes(body))
    names_off, count = struct.unpack_from("<II", data, 0)
    names = set()
    for i in range(count):
        p = struct.unpack_from("<Q", data, names_off + 8 * i)[0]
        names.add(data[p:data.index(b"\0", p)].decode("utf-8", "replace").lower())
    _cache.clear()
    _cache[key] = (version, names)
    GAME_VERSION["v"] = version
    return _cache[key]


def exists(wt, names, ref):
    """Does a gameData/... path exist in the game or in Ask3lad's pkg_local folder?"""
    ref = ref.replace("\\", "/").lstrip("/")
    ref = re.sub(r"^#/develop/gameBase/", "", ref, flags=re.I)
    if ref.lower() in names:
        return True
    return os.path.isfile(os.path.join(wt, "content", "pkg_local", *ref.split("/")))


# ---------------------------------------------------------------- text BLK helpers (line based)
def code(line):
    """The line without its // comment (paths never contain //)."""
    i = line.find("//")
    return line if i < 0 else line[:i]


def blocks(lines):
    """[(name, first line, closing line, depth)] for every 'name {' block."""
    out, stack = [], []
    for i, ln in enumerate(lines):
        c = code(ln)
        m = re.match(r'\s*"?([\w@:]+)"?\s*\{', c)
        opens, closes = c.count("{"), c.count("}")
        if m and opens == 1 and closes == 0:
            stack.append([m.group(1), i, None, len(stack)])
            continue
        for _ in range(opens - closes) if opens > closes else ():
            stack.append(["?", i, None, len(stack)])
        for _ in range(closes - opens) if closes > opens else ():
            b = stack.pop()
            b[2] = i
            out.append(tuple(b))
    if stack:
        raise ValueError("unbalanced braces in Ask3lad's file")
    return sorted(out, key=lambda b: b[1])


def children(blist, parent):
    _, s, e, d = parent
    return [b for b in blist if s < b[1] and b[2] < e and b[3] == d + 1]


def top(blist, name):
    return next((b for b in blist if b[3] == 0 and b[0] == name), None)


def has_key(lines, s, e, key, depth_lines=None):
    """Is 'key:' set directly inside lines s..e (not in a nested block)?"""
    d = 0
    for ln in lines[s + 1:e]:
        c = code(ln)
        if d == 0 and re.match(r"\s*%s\s*:" % re.escape(key), c):
            return True
        d += c.count("{") - c.count("}")
    return False


def top_key(lines, key):
    """Value of a top-level key, or None."""
    d = 0
    for ln in lines:
        c = code(ln)
        if d == 0:
            m = re.match(r"\s*%s\s*:\s*\w+\s*=\s*(.*?)\s*$" % re.escape(key), c)
            if m:
                return m.group(1).strip('"')
        d += c.count("{") - c.count("}")
    return None


def indent_of(line):
    return line[:len(line) - len(line.lstrip())]


def mk(ind, rows):
    """Rows of BLK text, each marked as ours."""
    return [ind + r + "  " + MARK for r in rows]


def strip(text):
    """Ask3lad's file without our changes: added lines dropped, changed lines put back as they were."""
    out = []
    for ln in text.split("\n"):
        m = re.search(r'"([^"]+)"  ' + MARK + r' was: (\S+)$', ln)
        if m:
            out.append(ln[:m.start()] + '"' + m.group(2) + '"')
        elif MARK not in ln or ln.endswith(SPLIT):  # SPLIT lines only exist while the files are joined
            out.append(ln)
    return "\n".join(out)


WRAP_DIR = "gameData/Weapons/loadout_fixer"
LIGHT_RE = re.compile(r"gameData/Weapons/ask3lad/ask3lad_(?:light|gpod)_\d+\.blk")  # 9 Dec: + gun pod copies


def make_wrapper(wt, ref, wrappers, report):
    """Ask3lad's Weightless copy is named ask3lad_light_N.blk (gun pods: ask3lad_gpod_N), so the HUD shows that instead of the weapon's
    name (the game looks the name up by file name). Make the same file under the original weapon's name."""
    src = os.path.join(wt, "content", "pkg_local", *ref.split("/"))
    if not os.path.isfile(src):
        return None
    with open(src, encoding="utf-8", errors="replace") as f:
        body = f.read()
    m = re.search(r'include\s+"([^"]+)"', body)
    if not m:
        return None
    name = m.group(1).replace("\\", "/").rsplit("/", 1)[-1]
    # containers point at another light copy for the missile inside: rename that one too
    body = LIGHT_RE.sub(lambda x: make_wrapper(wt, x.group(0), wrappers, report) or x.group(0), body)
    new = f"{WRAP_DIR}/{name}"
    if wrappers.get(new, body) != body:
        msg = f"! name fix: two different copies of {name} - left as Ask3lad named it"
        if msg not in report:
            report.append(msg)
        return None
    wrappers[new] = body
    return new


# ---------------------------------------------------------------- what we add
def mission_belts(wt):
    """The belts Ask3lad's air mission picks for your plane: {"slot": belt id}, "" = default belt."""
    try:
        with open(os.path.join(wt, MISSION_REL), encoding="utf-8", errors="replace") as f:
            t = f.read()
    except OSError:
        return {}
    i = t.find('unit_class:t="ask3lad_air_player"')
    if i < 0:
        return {}
    j = t.find("unit_class:t=", i + 10)
    return dict(re.findall(r'bullets(\d+):t="([^"]*)"', t[i:j if j > 0 else len(t)]))


def load_json(name):
    for d in (HERE, os.path.join(HERE, "data")):  # next to the app, or in its data folder
        try:
            with open(os.path.join(d, name), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            pass
    return {}


def load_views():
    """views.json: which camera view each TV/IR weapon asks for (its gunnerOpticsName), and that view's
    settings copied from an aircraft that carries the weapon natively. Made from the game files."""
    return load_json("views.json")


VIEWS = load_views()
# points.json: the weapon points of older aircraft (no weapon stations), from the game's preset files (free_point)
POINTS = load_json("points.json")
BELTS = load_json("belts.json")  # {"version", "guns": {gun file: [belt names]}} - dev/generators/make_belts.py


def norm(ref):
    return re.sub(r"^#/develop/gamebase/", "", ref.replace("\\", "/").lstrip("/").lower())


def own_needs(text):
    """What a weapon's text asks of the aircraft: 'laser', 'camera' and its named camera view (or None).
    The same rules made views.json from the game files."""
    n = set()
    if re.search(r'guidanceType:t\s*=\s*"laser"', text):
        n |= {"laser", "camera"}
    if re.search(r'designationSourceType:t\s*=\s*"camera"', text):
        n.add("camera")
    m = re.search(r'gunnerOpticsName:t\s*=\s*"([^"]+)"', text)
    return n, (m.group(1) if m else None)


def weapon_refs(wt, lines, s, e):
    """For one weapon preset: (all weapon files as text, camera views needed, needs {'laser','camera'}).
    Follows Ask3lad's copies to the game files behind them. Air-to-air missiles never need these parts."""
    refs, optics, needs = [], set(), set()
    trig = ""
    for ln in lines[s:e + 1]:
        c = code(ln)
        m = re.search(r'trigger:t\s*=\s*"([^"]+)"', c)
        if m:
            trig = m.group(1)
        m = re.search(r'\bblk:t\s*=\s*"([^"]+)"', c)
        if not m:
            continue
        mine = [m.group(1)]
        p = os.path.join(wt, "content", "pkg_local", *m.group(1).split("/"))
        if os.path.isfile(p):
            with open(p, encoding="utf-8", errors="replace") as f:
                t = f.read()
            inc = re.findall(r'include\s+"([^"]+)"', t)
            mine += inc + re.findall(r'bulletName:t\s*=\s*"([^"]+)"', t)
            if not inc:  # Ask3lad's full text copy (Fire and Forget / tuning): read it directly
                n, v = own_needs(t)
                if trig != "aam":
                    needs |= n
                    optics |= {v} if v else set()
        refs += mine
        if trig == "aam":
            continue
        for r in mine:
            r = norm(r)
            needs |= set(VIEWS.get("needs", {}).get(r, []))
            if r in VIEWS.get("weapons", {}):
                optics.add(VIEWS["weapons"][r])
    return " ".join(refs).lower(), optics, needs


def camera_pos(wt, fm=None):
    """Where an added camera sits: just ahead of the nose and a bit low (from the aircraft's length in
    Ask3lad's flight model copy), so the view isn't inside the airframe. Origin is near the middle.
    fm: the flight model file under flightModels (default: Ask3lad's player aircraft)."""
    try:
        with open(os.path.join(wt, "content", "pkg_local", "gameData", "flightModels",
                               *(fm or "fm/ask3lad_air_player.blk").split("/")), encoding="utf-8", errors="replace") as f:
            m = re.search(r"^\s*Length:r\s*=\s*([\d.]+)", f.read(), re.M)
        length = float(m.group(1))
    except (OSError, AttributeError, ValueError):
        length = 12.0
    return "%.1f, -1, 0" % (0.65 * length + 1)


def free_point(text, loaded):
    """A weapon hard point (an invisible point in the model) that only weapon options you didn't load use: turning it
    for the camera moves nothing you see and no weapon you fire. loaded: {station: option name} from the preset
    file (a station not listed gets its first option, as the game does). Pylons are worse: on the MiG-23ML they
    pivot at the aircraft's centre, so a camera there sat inside the fuselage and turning it swung the pylon.
    Order: the centre station, then from the wingtips in - points beside the fuselage are often tilted (the
    MiG-23ML's under the intakes lean 12 degrees: the view drifted sideways when looking down); wing ones sit level.
    Older aircraft (no weapon stations) keep their points in the game's preset files: points.json lists them, and a
    point the loaded weapons don't use is free (external stores only - bomb-bay points sit inside the fuselage;
    'bomb' points first - on the planes checked they hang level under the wing or fuselage).
    -> node name or None (nothing free)."""
    lines = text.split("\n")
    try:
        bl = blocks(lines)
    except ValueError:
        return None
    slots = top(bl, "WeaponSlots")
    st = {}
    for sl in children(bl, slots) if slots else []:
        if sl[0] != "WeaponSlot":
            continue
        idx = re.search(r"index:i\s*=\s*(\d+)", "\n".join(code(x) for x in lines[sl[1]:sl[2]]))
        opts = {}
        for p in children(bl, sl):
            body = "\n".join(code(x) for x in lines[p[1]:p[2]])
            nm = re.search(r'name:t\s*=\s*"([^"]+)"', body)
            if p[0] == "WeaponPreset" and nm:
                opts[nm.group(1)] = re.findall(r'(?:emitter|flash):t\s*=\s*"([^"]+)"', body)
        if idx and opts:
            st[int(idx.group(1))] = opts
    if not st:
        air = re.match(r"// Ask3lad Test Drive [\d.]+ [^:]*: (\S+)", text)
        busy = set(re.findall(r'(?:emitter|flash):t\s*=\s*"([^"]+)"', "\n".join(code(x) for x in lines)))
        free = set(POINTS.get("aircraft", {}).get(air.group(1) if air else "", [])) - busy
        return min(free, key=lambda e: (not e.lower().startswith("bomb"), e)) if free else None
    busy = set()
    for n, opts in st.items():
        busy |= set(opts.get(loaded.get(n)) or next(iter(opts.values())))
    ext = [n for n in st if n]  # station 0 is the gun
    mid = (min(ext) + max(ext)) / 2 if ext else 0
    for n in sorted(ext, key=lambda n: (n != round(mid), -abs(n - mid), n)):
        free = sorted({e for es in st[n].values() for e in es} - busy)
        free = [e for e in free if not re.search(r"flare|emtr|gun|exhaust", e, re.I)]
        if free:
            return free[0]
    return None


def loaded_presets(ptext):
    """{station: option} from Ask3lad's (or the Support Aircraft tab's) preset file."""
    return {int(a): b for a, b in re.findall(r'slot:i\s*=\s*(\d+)\s*\n\s*preset:t\s*=\s*"([^"]+)"', ptext or "")}


def camera_mount(text, loaded=None):
    """(head, gun, kind) for an added camera. The game hangs a camera on a point in the aircraft's 3D model;
    a missing point puts it at the pilot's eye. kind: 'optic' = the aircraft's own camera mount,
    'node' = a borrowed pylon the aircraft hides, 'point' = a free weapon hard point (free_point; needs loaded),
    else any pylon only some loadouts show ('node' too - pivots at the aircraft's centre on some models),
    None = nothing safe found. Never a point a weapon fires from: on WW2 planes even 'flare' emitters are
    gun muzzles, and turning one would turn the gun."""
    optic = sorted(set(re.findall(r'"(optic\d*)_turret"', text)))
    if optic:
        o = "optic1" if "optic1" in optic else optic[0]
        return o + "_turret", o + "_gun", "optic"
    if loaded is not None:  # a weapon point sits where weapons really hang; a pylon's pivot may not (MiG-23ML)
        pt = free_point(text, loaded)
        if pt:
            return pt, pt, "point"
    hide = re.search(r"\n\tHideNodes \{\n(.*?)\n\t\}", text, re.S)
    cands = re.findall(r'node:t\s*=\s*"(pylon\w*)"', hide.group(1)) if hide else []
    if not cands and SPLIT in text:  # Ask3lad's preset file hides pylons while its weapons are loaded
        part = text.split(SPLIT)[1]
        for b in re.findall(r"\n\s*HideNodes\s*\{\n(.*?)\n\s*\}", part, re.S):
            cands += re.findall(r'node:t\s*=\s*"(\w*pylon\w*)"', b, re.I)
        # these lists are shared by a whole family (Bf 109 F-4's lists G-6 rocket pylons it doesn't have);
        # the aircraft's own racks come first, so take the first one (the pick below takes the last)
        cands = cands[::-1]
    if not cands:
        for b in re.findall(r"(?:ShowNodes|HideNodes)\s*\{\n(.*?)\n\s*\}", text, re.S):
            cands += re.findall(r'node:t\s*=\s*"(\w*pylon\w*)"', b, re.I)
    used = set(re.findall(r'(?:emitter|flash):t\s*=\s*"([^"]+)"', text))
    cands = [c for c in cands if c not in used]
    if cands:
        return cands[-1], cands[-1], "node"
    # (tested: a hitbox like pilot_dm doesn't work - the camera ends up inside the aircraft)
    return "optic1_turret", "optic1_gun", None


def join_custom(text, ptext):
    """Put Ask3lad's preset file inside his 'ask3lad_custom' preset as a weaponConfig (between SPLIT lines),
    so every step below sees its weapons. Older aircraft only; split_custom takes it back out."""
    if ptext is None or re.search(r"(?m)^WeaponSlots\s*\{", text):
        return text
    lines = text.split("\n")
    i = next((k for k, ln in enumerate(lines) if re.search(r'name:t\s*=\s*"ask3lad_custom"', ln)), None)
    if i is None:
        return text
    ind = indent_of(lines[i])
    lines[i + 1:i + 1] = [ind + "weaponConfig {  " + SPLIT] + ptext.split("\n") + [ind + "}  " + SPLIT]
    return "\n".join(lines)


def split_custom(text):
    """(player text, preset text or None) - the reverse of join_custom."""
    lines = text.split("\n")
    at = [k for k, ln in enumerate(lines) if ln.endswith(SPLIT)]
    if len(at) != 2:
        return text, None
    return "\n".join(lines[:at[0]] + lines[at[1] + 1:]), "\n".join(lines[at[0] + 1:at[1]])


def plan(wt, text, want, fm=None, loaded=None, extra=()):
    """Return (new text, report lines). want: set of PART keys the user ticked. fm: see camera_pos.
    loaded: {station: option} actually loaded (lets the camera use a free weapon hard point - free_point).
    extra: more game weapon files whose needs count (8 Dec: donors of Weapon Tuning guidance swaps)."""
    lines = strip(text).split("\n")
    report = [] if VIEWS else ["! views.json not found (next to the app or in its data folder) - "
                                "camera / laser weapons can't be recognised"]
    adds = {}  # insert before line index -> list of rows (applied bottom-up)
    tail = []

    def add(at, rows):
        adds.setdefault(at, []).extend(rows)

    bl = blocks(lines)
    heli = top_key(lines, "expClass") == "exp_helicopter"
    opt = top(bl, "gunnerOpticFps")
    flat_view = opt is not None and has_key(lines, opt[1], opt[2], "head")
    slots = top(bl, "WeaponSlots")
    slot_blocks = children(bl, slots) if slots else []
    # every weapon option: WeaponPreset blocks (newer aircraft) or weaponConfig blocks inside
    # weapon_presets (older aircraft, like the B-29) - same Weapon {} rows inside either
    old = top(bl, "weapon_presets")
    old_cfgs = [c for pr in (children(bl, old) if old else []) for c in children(bl, pr) if c[0] == "weaponConfig"]
    options = [p for sl in slot_blocks for p in children(bl, sl) if p[0] == "WeaponPreset"] + old_cfgs
    all_text = "\n".join(lines)

    def flag(key):
        v = top_key(lines, key)
        if v is None:
            tail.append(f"{key}:b = yes")
        elif v.lower() in ("no", "false", "0"):
            report.append(f"! {key} is switched off in Ask3lad's file - left alone")

    # what the loaded weapons actually need (nothing for guns, bombs, rockets, air-to-air missiles)
    needs, views_needed = set(), set()
    for p in options:
        _, v, n = weapon_refs(wt, lines, p[1], p[2])
        needs |= n
        views_needed |= v
    for r in map(norm, extra):
        needs |= set(VIEWS.get("needs", {}).get(r, []))
        views_needed |= {VIEWS["weapons"][r]} if r in VIEWS.get("weapons", {}) else set()
    if views_needed:
        needs.add("camera")

    # 0. bomb / rocket aiming (9 Dec): the aircraft's CCIP / CCRP switches, when bombs or rockets are loaded.
    # Top-level flags of the game's aircraft files (haveCCIPForBombs etc., 300-400 aircraft each)
    if "aim" in want:
        kinds = set(re.findall(r'trigger:t\s*=\s*"(bombs|rockets)"', "\n".join(code(x) for p in options
                                                                            for x in lines[p[1]:p[2]])))
        keys = (["haveCCIPForBombs", "haveCCRPForBombs"] if "bombs" in kinds else []) + \
               (["haveCCIPForRocket"] if "rockets" in kinds else [])
        new_ = [k for k in keys if top_key(lines, k) is None]
        for k in keys:
            flag(k)
        report.append("+ aiming: " + ", ".join(new_) if new_ else
                      "= aiming: the aircraft already has it" if keys else "= aiming: no bombs or rockets in this loadout")

    # 1. laser designator: flag + an 'lds' sensor (helicopters aim it from the gunner turret)
    if "laser" in want and "laser" not in needs:
        report.append("= laser designator: not needed (no laser-guided weapons in this loadout)")
    if "laser" in want and "laser" in needs:
        flag("laserDesignator")
        sens = top(bl, "sensors")
        row = [f'sensor {{', f'\tblk:t = "{REQ["laser"]}"'] + (['\tnode:t = "optic1_gun"'] if flat_view else []) + ['}']
        if sens is None:
            tail += ["sensors {"] + ["\t" + r for r in row] + ["}"]
            report.append("+ laser designator")
        elif REQ["laser"].lower() not in "\n".join(lines[sens[1]:sens[2]]).lower():
            add(sens[2], mk(indent_of(lines[sens[1]]) + "\t", row))
            report.append("+ laser designator")
        else:
            report.append("= laser designator: the aircraft already has one")

    # 2. targeting camera: a hidden camera turret + a camera view, like Gaijin gives non-pod jets
    if "camera" in want and "camera" not in needs:
        report.append("= targeting camera: not needed (no camera-aimed weapons in this loadout)")
    if "camera" in want and "camera" in needs:
        if not flat_view:  # helicopters with a gunner camera already have everything
            flag("haveOpticTurret")
            flag("havePointOfInterestDesignator")
        head, gun, kind = camera_mount(all_text, loaded)
        # borrowed pylon: 3 m out along the look direction, clear of the airframe (pod cameras sit 1 m out);
        # a hard point already sits under the wing or belly: 1 m ahead (its up axis is flipped on some models, e.g. XA-38)
        cam = {"node": "3, 0, 0", "optic": "1, -0.2, 0", "point": "1, 0, 0"}.get(kind) \
            if head != "optic1_turret" else camera_pos(wt, fm)
        if kind == "point":
            report.append(f"+ camera mounted on the free weapon point '{head}' (no camera mount in this aircraft's model)")
            if not slots and POINTS.get("game_version") != GAME_VERSION.get("v", POINTS.get("game_version")):
                report.append(f"! points.json was made from game {POINTS.get('game_version')}, you're on "
                              f"{GAME_VERSION.get('v')} - it still works, but its data needs a refresh - see the project's GitHub page")
        if kind == "node":
            report.append(f"+ camera mounted on '{head}' (no camera mount in this aircraft's model)")
        elif kind is None:
            report.append("!! WON'T WORK WELL ON THIS AIRCRAFT: its model has nowhere to mount a camera, so the "
                          "camera view stays inside the plane. Laser weapons still fire from third person. "
                          "(It's in 'No camera mount - aircraft.txt'.)")
        has_turret = re.search(r'emitter:t\s*=\s*"optic\d*_gun"', all_text) is not None
        gunner0 = re.search(r'trigger:t\s*=\s*"gunner0"', all_text) is not None
        slot0 = next((b for b in slot_blocks if b[0] == "WeaponSlot"
                      and re.search(r"index:i\s*=\s*0\b", "\n".join(lines[b[1]:b[2]]))), None)
        if has_turret:
            report.append("= camera turret: the aircraft already has one")
        elif gunner0:
            report.append("! camera turret: skipped - turret slot 'gunner0' is a real gun turret on this aircraft")
        elif slot0 is None and not old_cfgs:
            report.append("! camera turret: skipped - no slot 0 to mount it on")
        else:
            row = ["Weapon {", "\tdummy:b = yes", '\ttrigger:t = "gunner0"', '\ttriggerGroup:t = "primary"',
                   f'\tblk:t = "{REQ["dummy"]}"', f'\temitter:t = "{gun}"', "\tdefaultYaw:r = 0",
                   "\tdefaultPitch:r = 0", "\tspeedYaw:r = 25", "\tspeedPitch:r = 25", "\tparkInDeadzone:b = yes",
                   "\taimForOperatedShell:b = yes", "\tturret {", f'\t\thead:t = "{head}"',
                   f'\t\tgun:t = "{gun}"', "\t\tmainTurret:b = yes", "\t}", "\tlimits {",
                   "\t\tyaw:p2 = -90, 90", "\t\tpitch:p2 = -90, 90", "\t}", "}"]
            mounts = [p for p in children(bl, slot0) if p[0] == "WeaponPreset"] if slot0 else old_cfgs
            for p in mounts:
                add(p[2], mk(indent_of(lines[p[1]]) + "\t", row))
            report.append(f"+ camera turret ({'slot 0' if slot0 else 'every loadout'}, {len(mounts)} preset(s))")
        view = ["Target {", f"\tpos:p3 = {cam}", f'\thead:t = "{head}"', '\tcrosshairPreset:t = "test_crosshair"',
                "\tangularLimits:p4 = -160, 160, -160, 15", '\topticType:t = "targeting"', "\tturretNo:i = 0", "}"]
        # weapon views: TV/IR weapons only fire when the aircraft has a camera view with their exact name
        need = set(views_needed)
        have = set(re.findall(r'name:t\s*=\s*"([^"]+)"', "\n".join(lines[opt[1]:opt[2]]))) if opt else set()
        need -= have
        own_pos = None
        if opt is not None:
            for ln in lines[opt[1]:opt[2]]:
                m = re.match(r"\s*pos:p3\s*=\s*(.*?)\s*$", code(ln))
                if m:
                    own_pos = m.group(1)
                    break
        named = []
        for i, name in enumerate(sorted(need)):
            rows = VIEWS.get("views", {}).get(name) or VIEWS.get("views", {}).get("KH-59") or []
            rows = [f"pos:p3 = {own_pos or cam}" if r.startswith("pos:") else r for r in rows]
            rows = [f'head:t = "{head}"' if r.startswith("head:") and (not own_pos or head != "optic1_turret") else r
                    for r in rows]
            named += [f"TV{20 + i} {{"] + ["\t" + r for r in rows] + [f'\tname:t = "{name}"', "}"]
            report.append(f"+ camera view '{name}'" + ("" if name in VIEWS.get("views", {}) else " (no native aircraft has it - generic TV view)"))
        if opt is None:
            tail += ["gunnerOpticFps {"] + ["\t" + r for r in view + named] + ["}"]
            report.append("+ targeting camera view")
        else:
            ind = indent_of(lines[opt[1]]) + "\t"
            if flat_view:
                report.append("= camera view: the aircraft already has a gunner camera")
                if named:  # the single gunner camera becomes one view among several (jets do it this way)
                    add(opt[1] + 1, mk(ind, ["Gunner {"]))
                    add(opt[2], mk(ind, ["}"]))
            elif any(not has_key(lines, v[1], v[2], "name") for v in children(bl, opt)):
                report.append("= camera view: the aircraft already has a general camera view")
            else:
                add(opt[2], mk(ind, view))
                report.append("+ targeting camera view")
            if named:
                add(opt[2], mk(ind, named))
        if need and VIEWS.get("game_version") and VIEWS["game_version"] != GAME_VERSION.get("v"):
            report.append(f"! views.json was made from game {VIEWS['game_version']}, you're on {GAME_VERSION.get('v')} - "
                          "it still works, but its data needs a refresh - see the project's GitHub page")
        if not VIEWS:
            report.append("! views.json is missing next to the app - TV/IR weapon views can't be added")
        cock = top(bl, "cockpit")
        if cock is not None and not has_key(lines, cock[1], cock[2], "targetingPodFov") and not flat_view:
            add(cock[2], mk(indent_of(lines[cock[1]]) + "\t", ["targetingPodFov:p2 = 15.2, 1.5"]))

    # 5. real weapon names: point Ask3lad's Weightless copies at same-content files named like the weapon
    wrappers = {}
    if "names" in want:  # whole file: older aircraft list weapons in weapon_presets, not WeaponSlots
        n = 0
        for i in range(len(lines)):
            m = re.search(r'blk:t\s*=\s*"(' + LIGHT_RE.pattern + ')"', code(lines[i]))
            if m and "//" not in lines[i]:
                new = make_wrapper(wt, m.group(1), wrappers, report)
                if new:
                    lines[i] = lines[i].replace(m.group(1), new) + f"  {MARK} was: {m.group(1)}"
                    n += 1
        report.append(f"+ real weapon names on {n} weapon(s)" if n else "= no Weightless copies to rename")

    # 6. gun belts: Ask3lad's mission applies all upgrades, belts too - the last one (stealth) wins. Point each gun
    # at our file that includes the game's gun and deletes every belt but the one picked in his app (tested 16 Nov).
    # Belt names per gun file: belts.json (his air.json lacks newer aircraft, e.g. the F-15EX).
    if "belts" in want:
        picked = set(mission_belts(wt).values()) - {""}  # "" = default belt (no name)
        n, kept = 0, set()
        for i in range(len(lines)):
            m = re.search(r'blk:t\s*=\s*"([^"]+\.blk)"', code(lines[i]))
            if not m or "//" in lines[i]:
                continue
            start = max((j for j in range(max(0, i - 15), i) if code(lines[j]).rstrip().endswith("{")), default=i)
            near = "\n".join(code(x) for x in lines[start:i + 3])
            ref = m.group(1)
            belts = BELTS.get("guns", {}).get(ref.lower().replace("\\", "/"), [])
            drop = [b for b in belts if b not in picked]
            if not drop or not GUN_RE.search(near) or "dummy" in near or \
                    os.path.isfile(os.path.join(wt, "content", "pkg_local", *ref.split("/"))):  # not Ask3lad's copies
                continue
            rel = "gamedata/" + ref.split("/", 1)[1] if ref.lower().startswith("gamedata/") else ref
            new = f"{WRAP_DIR}/{ref.rsplit('/', 1)[-1]}"
            wrappers[new] = (f"// LoadoutFixer: gun belts - only the belt picked in Ask3lad's app is left\n"
                             f'include "#/develop/gameBase/{rel}"\n' + "".join(f'"@delete:{b}"{{}}\n' for b in drop))
            lines[i] = lines[i].replace(ref, new) + f"  {MARK} was: {ref}"
            kept |= {b for b in belts if b in picked} or {"default"}
            n += 1
        if not BELTS.get("guns"):
            report.append("! gun belts: skipped - belts.json is missing (it comes with the release - copy it back)")
        elif n:
            report.append(f"+ gun belts kept as picked in Ask3lad's app on {n} gun(s): " + ", ".join(sorted(kept)))
            if BELTS.get("version") != GAME_VERSION.get("v"):
                report.append(f"! belts.json was made from game {BELTS.get('version')}, you're on "
                              f"{GAME_VERSION.get('v')} - it still works, but its data needs a refresh - see the project's GitHub page")
        else:
            report.append("= gun belts: no gun with belts to choose from")

    # 3 + 4: per weapon preset
    n_pod = n_apk = 0
    pods = [REQ[k].rsplit("/", 1)[-1].lower() for k in ("apk9", "asw55", "kd88", "dlin")]
    if any(pd in "\n".join(code(x) for x in lines[p[1]:p[2]]).lower() for p in options for pd in pods):
        n_apk = -1  # the aircraft's own loadout already has a datalink pod
    for p in options:
        body = "\n".join(code(x) for x in lines[p[1]:p[2]])
        ind = indent_of(lines[p[1]]) + "\t"
        if "pod" in want and re.search(r'trigger:t\s*=\s*"targetingPod"', body) and "hasTargetingPod" not in body:
            add(p[1] + 1, mk(ind, ["hasTargetingPod:b = yes"]))
            add(p[2], mk(ind, ["sensors {", "\tsensor {", f'\t\tblk:t = "{REQ["tracker"]}"',
                               "\t\tpowerButtonIdx:i = -1", "\t}", "}"]))
            n_pod += 1
        # one datalink pod per aircraft, on the first camera-steered weapon's station: real carriers fly one pod
        # for all their Kh-59s, and one per Kh-59 (7 Dec) put two datalink pods on the one targetingPod control.
        # 9 Dec: every camera-steered weapon (FPV), not just the Kh-59
        fpv = FPV_RE.search(weapon_refs(wt, lines, p[1], p[2])[0]) if "apk9" in want and not n_apk else None
        if fpv and not any(pd in body.lower() for pd in pods):
            em = re.search(r'emitter:t\s*=\s*"([^"]+)"', body)
            dl_pod = REQ[datalink_for(fpv.group(1))]
            add(p[2], mk(ind, ["Weapon {", '\ttrigger:t = "targetingPod"', f'\tblk:t = "{dl_pod}"']
                         + ([f'\temitter:t = "{em.group(1)}"'] if em else []) + ["\tbullets:i = 1", "}"]))
            n_apk += 1
    if "pod" in want:
        report.append(f"+ targeting pod fix on {n_pod} pod option(s)" if n_pod else "= no injected targeting pod in this loadout")
    if "apk9" in want:
        report.append(("+ datalink pod %s (one for all camera-steered weapons)" % dl_pod.rsplit("/", 1)[-1][:-4])
                      if n_apk > 0 else "= a datalink pod is already in the loadout" if n_apk < 0 else
                      "= no camera-steered weapon (Kh-59, Walleye ER/DL, GBU-15...) in this loadout")

    for at in sorted(adds, reverse=True):
        lines[at:at] = adds[at]
    end = len(lines) - 1 if lines and lines[-1] == "" else len(lines)  # keep the final newline
    head = f"{MARK} applied {time.strftime('%Y-%m-%d %H:%M')}: " + ", ".join(sorted(want))
    lines[end:end] = mk("", tail) + [head]
    return "\n".join(lines), report, wrappers


# ---------------------------------------------------------------- apply / remove
def player_path(wt):
    return os.path.join(wt, PLAYER_REL)


def read_player(wt):
    p = player_path(wt)
    if not os.path.isfile(p):
        raise FileNotFoundError("No Ask3lad aircraft yet - pick an aircraft or helicopter in Ask3lad's app and press Apply.")
    with open(p, encoding="utf-8") as f:
        text = f.read()
    if not text.startswith(ASK3LAD_HEAD):
        raise ValueError("ask3lad_air_player.blk doesn't start with Ask3lad's header - his app may have changed "
                         "its file layout, so nothing was written. Please report it on the project's GitHub page (Issues).")
    return p, text


def read_custom(wt):
    """(path, Ask3lad's preset file text or None)."""
    p = os.path.join(wt, CUSTOM_REL)
    try:
        with open(p, encoding="utf-8") as f:
            return p, f.read()
    except OSError:
        return p, None


def backup(p, stem):
    os.makedirs(BACKUPS, exist_ok=True)
    shutil.copy2(p, os.path.join(BACKUPS, time.strftime(stem + "_%Y%m%d_%H%M%S.blk")))
    for old in sorted(f for f in os.listdir(BACKUPS) if f.startswith(stem + "_"))[:-10]:
        os.remove(os.path.join(BACKUPS, old))


def check_refs(wt, names, text):
    """Every game file the aircraft (and Ask3lad's weapon copies) points to must exist."""
    missing = []
    refs = set(re.findall(r'\w*(?:blk|Blk|fmFile)\w*:t\s*=\s*"([^"]+\.blk)"', text))
    for r in list(refs):
        p = os.path.join(wt, "content", "pkg_local", *r.split("/"))
        if os.path.isfile(p):
            with open(p, encoding="utf-8", errors="replace") as f:
                refs.update(re.findall(r'include\s+"([^"]+)"', f.read()))
    for r in sorted(refs):
        if r.startswith("fm/"):
            r = "gameData/flightModels/" + r
        if not exists(wt, names, r):
            missing.append(r)
    return missing


def apply(wt, want):
    """Add the ticked parts. Returns report lines. Never writes a file that fails a check."""
    p, text = read_player(wt)
    version, names = game_files(wt)
    want = set(want)
    out = [f"Game version {version}, aircraft: {text.split(':', 1)[1].splitlines()[0].strip()}"]
    for key, label, needs in PARTS:
        bad = [REQ[n] for n in needs if key in want and not exists(wt, names, REQ[n])]
        if bad:
            want.discard(key)
            out.append(f"! {label}: skipped - {', '.join(bad)} is no longer in the game")
    cp, ptext = read_custom(wt)
    joined = join_custom(strip(text), strip(ptext) if ptext is not None else None)
    new, report, wrappers = plan(wt, joined, want, loaded=loaded_presets(ptext))
    out += report
    new, new_p = split_custom(new)
    if (joined != strip(text)) != (new_p is not None):
        raise RuntimeError("internal check failed: lost Ask3lad's preset file while editing - nothing written")
    # checks: same as Ask3lad's files once our lines are removed, braces balanced, our refs exist
    for a, b in ((new, text), (new_p, ptext)) if new_p is not None else ((new, text),):
        if strip(a) != strip(b):
            raise RuntimeError("internal check failed: the edit would change Ask3lad's own lines - nothing written")
        blocks(a.split("\n"))
        if a.count("{") != a.count("}"):
            raise RuntimeError("internal check failed: unbalanced braces - nothing written")
    write_wrappers(wt, wrappers)  # small extra files only; Ask3lad's file is written last, after the checks
    miss = check_refs(wt, names, new + "\n" + (new_p or ""))
    ours = [m for m in miss if m in REQ.values()]
    if ours:
        raise RuntimeError("internal check failed, missing: " + ", ".join(ours))
    for m in miss:
        out.append(f"! Ask3lad's file points to a game file that doesn't exist: {m}")
    if new_p is not None and new_p != ptext:
        backup(cp, "ask3lad_air_custom")
        write_atomic(cp, new_p)
    if new != text:
        backup(p, "ask3lad_air_player")
        write_atomic(p, new)
    save_settings(last_sig=sig(p), last_version=version, belts_used=mission_belts(wt))
    return out


def write_wrappers(wt, wrappers):
    """Write the renamed copies and delete ones no longer used."""
    d = os.path.join(wt, "content", "pkg_local", *WRAP_DIR.split("/"))
    if wrappers:
        os.makedirs(d, exist_ok=True)
    for path, body in wrappers.items():
        write_atomic(os.path.join(wt, "content", "pkg_local", *path.split("/")), body)
    keep = {path.rsplit("/", 1)[-1].lower() for path in wrappers}
    if os.path.isdir(d):
        for f in os.listdir(d):
            if f.lower() not in keep:
                os.remove(os.path.join(d, f))


def remove(wt):
    p, text = read_player(wt)
    cp, ptext = read_custom(wt)
    if ptext is not None and MARK in ptext:
        write_atomic(cp, strip(ptext))
    if MARK not in text:
        write_wrappers(wt, {})
        return ["Nothing to remove - the file has no LoadoutFixer lines."]
    write_atomic(p, strip(text))
    write_wrappers(wt, {})
    save_settings(last_sig=sig(p))
    return ["Removed all LoadoutFixer lines. Ask3lad's file is back exactly as his app wrote it."]


def sig(p):
    st = os.stat(p)
    return [st.st_mtime_ns, st.st_size]


def needs_apply(wt, belts=False):
    """True when Ask3lad rewrote his file since we last touched it (our lines are gone), or - for the belts
    part - you picked another belt in his app (that rewrites only his missions)."""
    p = player_path(wt)
    if not os.path.isfile(p):
        return False
    with open(p, encoding="utf-8", errors="replace") as f:
        text = f.read()
    return text.startswith(ASK3LAD_HEAD) and (MARK not in text or
                                              (belts and mission_belts(wt) != load_settings().get("belts_used")))


# ---------------------------------------------------------------- window
def build_tab(parent, wt):
    """The fixer's controls inside any Tk container. wt: a StringVar with the War Thunder folder.
    The Map Writer shows this as its "Loadout Fixer" tab; gui() shows it as its own window."""
    import tkinter as tk
    from tkinter import ttk

    st = load_settings()
    auto = tk.BooleanVar(value=st.get("auto", True))
    parts = {k: tk.BooleanVar(value=st.get("parts", {}).get(k, True)) for k, _, _ in PARTS}
    busy = {"t": 0.0}

    # 26 Nov: the page style (ui.py) - title line, settings rows, the log in the side panel, buttons in the bottom bar
    import ui
    ui.page_title(parent, "Loadout Fixer", "for your Ask3lad aircraft")
    ui.hint(parent, "Adds what injected weapons need to your aircraft (Ask3lad's copy of it). Test in a fresh mission "
            "each time.").pack(anchor="w", padx=12, pady=(0, 6))
    btns = ui.bottom_bar(parent)
    left, side = ui.body(parent, 460)
    ui.section(left, "Add to my aircraft", first=True)
    for k, label, _ in PARTS:
        title, _, more = label.partition(" (")
        more = more.rstrip(")")
        ttk.Checkbutton(ui.row(left, title, more[:1].upper() + more[1:]), variable=parts[k], style=ui.on_card("check"),
                        command=lambda: save_settings(parts={k: v.get() for k, v in parts.items()})).pack()
    ui.section(left, "Automatic")
    ttk.Checkbutton(ui.row(left, "Re-apply after every Apply in Ask3lad's app", "Waits until his app has finished "
                           "writing, then puts your additions back"), variable=auto, style=ui.on_card("check"),
                    command=lambda: save_settings(auto=auto.get())).pack()
    ui.section(side, "Log", first=True)
    log = tk.Text(side, height=14, width=56, wrap="word", state="disabled", font=("Segoe UI", 9))
    log.pack(fill="both", expand=True, pady=(0, 2))
    log.tag_configure("warn", foreground="#ff6b6b", font=("Segoe UI", 9, "bold"))

    def say(lines):
        log.configure(state="normal")
        lines = lines[:1] + [x for x in lines[1:] if x.startswith("!!")] + [x for x in lines[1:] if not x.startswith("!!")]
        for i, ln in enumerate(lines):  # lines starting with "!!" stand out: bold red
            log.insert("end", (time.strftime("[%H:%M:%S] ") if i == 0 else "    ") + ln + "\n",
                       "warn" if ln.startswith("!!") else ())
        log.see("end")
        log.configure(state="disabled")

    def run(fn, *a):
        if not os.path.isfile(os.path.join(wt.get(), "aces.vromfs.bin")):
            say(["War Thunder folder not found - use Browse."])
            return
        save_settings(wt=wt.get())
        try:
            say(fn(wt.get(), *a))
        except Exception as e:  # show every problem in the window, never crash
            say([f"Nothing written: {e}"])

    ttk.Button(btns, text="Apply now", command=lambda: run(apply, [k for k, v in parts.items() if v.get()])).pack(side="left")
    def do_remove():
        if auto.get():  # otherwise auto mode would put everything straight back
            auto.set(False)
            save_settings(auto=False)
            say(["Automatic re-apply switched off (tick it again when you want it back)."])
        run(remove)
    ttk.Button(btns, text="Remove my changes", command=do_remove).pack(side="left", padx=6)
    ttk.Button(btns, text="Open backups", command=lambda: os.makedirs(BACKUPS, exist_ok=True) or os.startfile(BACKUPS)).pack(side="left")

    def poll():
        try:
            if auto.get() and needs_apply(wt.get(), parts["belts"].get()):
                # wait until Ask3lad's app has finished writing (file unchanged for 1.5 s)
                s = sig(player_path(wt.get())) + sorted(mission_belts(wt.get()).items())
                if busy.get("sig") != s:
                    busy.update(sig=s, t=time.time())
                elif time.time() - busy["t"] > 1.5 and busy.get("tried") != s:
                    busy["tried"] = s  # one attempt per version of his file, so a problem isn't retried forever
                    say(["Ask3lad's app rewrote the aircraft - re-applying."])
                    run(apply, [k for k, v in parts.items() if v.get()])
        except OSError:
            pass
        parent.after(1000, poll)

    say(["Ready. Press Apply in Ask3lad's app (or 'Apply now' here). Test in a fresh mission each time."])
    poll()


def gui():
    import tkinter as tk
    from tkinter import ttk, filedialog

    root = tk.Tk()
    root.title("Ask3lad Loadout Fixer")
    root.minsize(620, 480)
    wt = tk.StringVar(value=load_settings().get("wt") or find_wt())
    top_f = ttk.Frame(root, padding=8)
    top_f.pack(fill="x")
    ttk.Label(top_f, text="War Thunder folder:").pack(side="left")
    ttk.Entry(top_f, textvariable=wt).pack(side="left", fill="x", expand=True, padx=4)

    def browse():
        d = filedialog.askdirectory(initialdir=wt.get() or "C:\\")
        if d:
            wt.set(os.path.normpath(d))
            save_settings(wt=wt.get())
    ttk.Button(top_f, text="Browse", command=browse).pack(side="left")
    build_tab(root, wt)
    root.mainloop()


if __name__ == "__main__":
    if "--apply" in sys.argv:  # command line: loadout_fixer.py --apply "D:\...\War Thunder"
        print("\n".join(apply(sys.argv[-1], [k for k, _, _ in PARTS])))
    elif "--remove" in sys.argv:
        print("\n".join(remove(sys.argv[-1])))
    else:
        gui()
