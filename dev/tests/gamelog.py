"""NDX flight recorder: read War Thunder's own game log (.game_logs\\*.clog) and report what our battles did.

    python gamelog.py [<file.clog> | <.game_logs folder>] [--battle N] [--unit Blue_03_1] [--rec <battle_*.jsonl>]

No argument: the newest log in D:\\SteamLibrary\\steamapps\\common\\War Thunder\\.game_logs. The log is XOR-scrambled with
a repeating 128-byte key; it's recovered from the file itself (most common byte per column = a space).
What it reads (9 Dec 2026):
- "[MISSION][RANDOM] <var> = <n>": every varSetRandomInt. Our breadcrumbs MW_Log_<family> (ground_battle.py
  LOG_FAMILIES, n = unit index x 100 + detail, translated with the mission's .logkey.json); the adaptive AI's MW_R_
  (hit by an unseen shooter: 1-4 cover, 5-6 fall back, 7-8 push on, 9-10 hold), MW_S_ (stuck), MW_Brk_ (flyby break).
- "RespawnAction: sending respawn to unit mission_name:<unit>": lineup replacements.
- "Death report on <unit> (<class>) ... killed by: <class>": aircraft deaths with the killer (tanks get none - our
  MW_Log_Lost covers them).
- "visual_assertion_handler : ..." popups (e.g. Skin texture ... not found).
The key file is the one next to the mission NOW: if the battle was rebuilt after it was played, unit names are wrong.
--rec: the Map Writer's battle recording of the same battle. Its map dots get NAMES: a waypoint breadcrumb (tank X is at
waypoint Y now) or a respawn (tank X appears at its spawn area now) pins a dot, which is then followed second by second
until it's lost. Per tank: seconds tracked, share standing, distance; the named positions go to <recording>.named.csv.
Enemy dots exist only while spotted, so red tanks get few seconds."""
import calendar, collections, json, math, os, re, sys, time

LOGS = r"D:\SteamLibrary\steamapps\common\War Thunder\.game_logs"
MOVES = {1: "cover", 2: "cover", 3: "cover", 4: "cover", 5: "fall back", 6: "fall back", 7: "push on", 8: "push on",
         9: "hold", 10: "hold"}


def decode(path):
    d = open(path, "rb").read()
    key = bytes(collections.Counter(d[i::128]).most_common(1)[0][0] ^ 0x20 for i in range(128))
    return bytes(b ^ key[i % 128] for i, b in enumerate(d)).decode("utf-8", "replace")


def battles(text):
    """[(title, mission file, [lines])] - one per mission load (the game prints each load twice)."""
    out, cur = [], None
    for l in text.splitlines():
        m = re.search(r"Load mission '[^']*' \('([^']*)'\) from file '([^']*)'", l)
        if m:
            if cur and cur[1] == m.group(2) and len(cur[2]) < 400:  # the same load, printed again
                continue
            cur = (m.group(1), m.group(2), [])
            out.append(cur)
        elif cur:
            cur[2].append(l)
    return out


def t_of(l):
    m = re.match(r"\s*([\d.]+) ", l)
    return float(m.group(1)) if m else None


def read(lines, key):
    units, fams = key.get("units", {}), {}
    ev = []  # (time in the battle, kind, unit, text, time in the log)
    t0 = next((t for t in map(t_of, lines) if t is not None), 0.0)
    for i, l in enumerate(lines):
        raw = t_of(l)
        t = (raw - t0) if raw is not None else None
        m = re.search(r"\[MISSION\]\[RANDOM\] (\w+) = (-?\d+)", l)
        if m:
            var, n = m.group(1), int(m.group(2))
            if var.startswith("MW_Log_"):
                fam = var[7:]
                if fam in ("Sweep", "SweepEnd", "Point"):
                    ev.append((t, fam, "army %d" % (n // 10), "detail %d" % (n % 10), raw))
                else:
                    u = units.get(str(n // 100), "unit#%d" % (n // 100))
                    ev.append((t, fam, u, ("far from point " + "ABCDE"[n % 100 - 1]) if fam == "PtMiss" else
                               "route %d leg %d" % (n % 100 // 10, n % 10) if n % 100 else "", raw))
            elif var.startswith("MW_R_"):
                ev.append((t, "Decide", var[5:], MOVES.get(n, str(n)), raw))
            elif var.startswith("MW_S_"):
                ev.append((t, "StuckRoll", var[5:], "back up" if n == 1 else "swing", raw))
            elif var.startswith("MW_Brk_"):
                ev.append((t, "Break", var[7:], "left" if n == 1 else "right", raw))
            continue
        m = re.search(r"sending respawn to unit mission_name:(\S+)", l)
        if m:
            u = re.sub(r"_0$", "", m.group(1))
            ev.append((t, "Respawn" if re.fullmatch(r"(Blue|Red)_\d+_\d+", u) else "AirRespawn", u, "", raw))
            continue
        m = re.search(r"Death report on (\S+) \((.+)\)-", l)
        if m:
            k = next((re.search(r"killed by: ([^(]+)", x).group(1).strip() or "?" for x in lines[i + 1:i + 4] if "killed by:" in x), "?")
            ev.append((t, "AirDeath", re.sub(r"_0$", "", m.group(1)), "%s, killed by %s" % (m.group(2), k), raw))
            continue
        m = re.search(r"visual_assertion_handler : (.*)", l)
        if m:
            ev.append((t, "Popup", "", m.group(1)[:120], raw))
    return ev


def session_start(text):
    """The log's time 0 as a Unix time (header: 'started at Wed Dec  9 11:03:41 2026 UTC')."""
    m = re.search(r"started at \w+ (\w+)\s+(\d+) (\d+:\d+:\d+) (\d+) UTC", text)
    return calendar.timegm(time.strptime("%s %s %s %s" % m.groups(), "%b %d %H:%M:%S %Y")) if m else None


def mission_places(path):
    """{area name: (x, z)} and {unit: its respawn area} from the mission file."""
    t = open(path, encoding="utf-8", errors="replace").read()
    a = t[t.find("\nareas{"):]
    pos = {m.group(1): (float(m.group(2)), float(m.group(3))) for m in re.finditer(
        r'(?m)^  (\w+)\{\n(?:    [^\n]*\n)*?    tm:m=\[\[[^\]]*\] \[[^\]]*\] \[[^\]]*\] \[([-\d.e]+), [-\d.e]+, ([-\d.e]+)\]\]', a)}
    resp = dict(re.findall(r'unitRespawn\{\n(?:        [^\n]*\n)*?        object:t="([^"]+)"\n        target:t="([^"]+)"', t))
    return pos, resp


def name_dots(rec, ev, start, places, key):
    """Pin and follow the recording's dots (see the module help). Returns {unit: [(unix time, x, z)]}."""
    pos, resp = places
    rows = [json.loads(l) for l in open(rec, encoding="utf-8")]
    mi = next((r["map_info"] for r in rows if isinstance(r.get("map_info"), dict)), None)
    if not mi:
        return {}
    (x0, y0), (x1, y1) = mi["map_min"], mi["map_max"]
    col = {"#174DFF": "Blue", "#fa0C00": "Red", "#f00C00": "Red"}
    frames = []
    for r in rows:
        o = r.get("objects")
        if isinstance(o, list):
            frames.append((r["t"], [(x0 + u["x"] * (x1 - x0), y1 - u["y"] * (y1 - y0), col[u["color"]]) for u in o
                                    if u.get("type") == "ground_model" and u.get("color") in col
                                    and u.get("icon") not in ("Player", "SAM", "Radar")]))
    if not frames:
        return {}
    times = [f[0] for f in frames]
    routes = {k: ("" if v == "first" else v) for k, v in (key.get("routes") or {"0": "first"}).items()}

    def frame_at(t):
        lo, hi = 0, len(times) - 1
        while lo < hi:
            mid = (lo + hi) // 2
            lo, hi = (mid + 1, hi) if times[mid] < t else (lo, mid)
        return lo
    anchors = []  # (unix time, unit, area, search seconds after, radius)
    for t, kind, unit, txt, raw in ev:
        if raw is None:
            continue
        if kind == "Leg" and txt:
            r, k = re.match(r"route (\d+) leg (\d+)", txt).groups()
            area = "MW_Way%s_%s_%s" % (routes.get(r, ""), unit, k)
            anchors.append((start + raw, unit, area, 3, 100.0))
        elif kind == "Respawn" and unit in resp:
            anchors.append((start + raw, unit, resp[unit], 10, 60.0))
    tracks = {}
    for t, unit, area, after, rad in sorted(anchors):
        if area not in pos:
            continue
        ax, az = pos[area]
        best = None
        for i in range(frame_at(t), min(len(frames), frame_at(t + after) + 1)):
            dots = sorted((math.hypot(x - ax, z - az), x, z) for x, z, sd in frames[i][1] if sd == unit[:len(sd)])
            if dots and dots[0][0] <= rad and (len(dots) < 2 or dots[1][0] - dots[0][0] > 15):
                best = (i, dots[0][1], dots[0][2])
                break
        if not best:
            continue
        i, x, z = best
        tr = tracks.setdefault(unit, [])
        seen = {round(p[0], 1) for p in tr}
        while i < len(frames):  # follow it: the nearest dot of its side within 25 m a frame, while that's clear
            if round(frames[i][0], 1) not in seen:
                tr.append((frames[i][0], x, z))
            if i + 1 >= len(frames):
                break
            nxt = sorted((math.hypot(px - x, pz - z), px, pz) for px, pz, sd in frames[i + 1][1] if sd == unit[:len(sd)])
            if not nxt or nxt[0][0] > 25 or (len(nxt) > 1 and nxt[1][0] < 6):
                break
            i, x, z = i + 1, nxt[0][1], nxt[0][2]
        tr.sort()
    return tracks


def track_report(tracks, rec):
    print("\n   named dots (from the recording):")
    rows = []
    for u in sorted(tracks, key=lambda u_: -len(tracks[u_])):
        tr = tracks[u]
        moved = stand = 0.0
        for (ta, xa, za), (tb, xb, zb) in zip(tr, tr[1:]):
            dt, d = tb - ta, math.hypot(xb - xa, zb - za)
            if 0 < dt < 3:
                moved += d
                stand += dt if d / dt < 0.6 else 0
        secs = len(tr)
        rows.append((u, secs, stand, moved))
        print("   %-12s %5d s tracked  standing %3d%%  drove %.1f km" % (u, secs, 100 * stand / max(1, secs), moved / 1000))
    out = os.path.splitext(rec)[0] + ".named.csv"
    with open(out, "w", encoding="utf-8") as f:
        f.write("unix_time,unit,x,z\n")
        for u, tr in tracks.items():
            f.writelines("%.2f,%s,%.1f,%.1f\n" % (t, u, x, z) for t, x, z in tr)
    print("   %d tanks named; positions written to %s" % (len(tracks), out))


def side(u):
    return "Blue" if u.startswith("Blue") else "Red" if u.startswith("Red") else "-"


def scorecard(title, path, ev):
    end = max((e[0] for e in ev if e[0] is not None), default=0)
    print("\n== %s  (%s, %.1f min of log)" % (title, os.path.basename(path), end / 60))
    print("   (Respawn = a tank's lineup replacement: its predecessor died; AirRespawn = aircraft back in)")
    by = collections.defaultdict(list)
    for e in ev:
        by[e[1]].append(e)
    if not any(k in by for k in ("Leg", "Lost", "Decide")):
        print("   no breadcrumbs / AI rolls (not a Map Writer battle, or built before the flight recorder)")
    for fam in ("Lost", "Hop", "TakeGo", "HopGo", "TakeBack", "HopBack", "Hunt", "Leg", "Clock", "Nudge", "Swing", "Kick", "Pull", "Rescue", "Seen", "Dodge", "Fall", "PtDodge", "PtFall", "PtPush", "PtMiss", "AnyFall", "AnyPush", "Down", "Alone", "Smoke", "Evade",
                "Break", "Sweep", "SweepEnd", "Point", "SamLost", "Takeoff", "LastWave", "StuckRoll", "Respawn",
                "AirRespawn"):
        if by.get(fam):
            c = collections.Counter(side(e[2]) for e in by[fam])
            print("   %-9s %4d   %s" % (fam, len(by[fam]), "  ".join("%s %d" % kv for kv in sorted(c.items()) if kv[0] != "-")))
    if by.get("Decide"):
        print("   Decide    %4d   %s" % (len(by["Decide"]), dict(collections.Counter(e[3] for e in by["Decide"]))))
        # 9 Dec: what became of each move decision - moved (a Dodge/Fall/Pt* crumb), every point reaction too far
        # (PtMiss on all points), or no trace (route reactions don't log a miss; points held off-route = a real gap)
        out = collections.Counter()
        for e in by["Decide"]:
            if e[3] == "hold":
                continue
            soon = [x for x in ev if x[2] == e[2] and x[4] is not None and 0 <= x[4] - e[4] <= 5]
            out["moved" if any(x[1] in ("Dodge", "Fall", "PtDodge", "PtFall", "PtPush", "AnyFall", "AnyPush") for x in soon) else
                "too far from every point" if any(x[1] == "PtMiss" for x in soon) else "no trace"] += 1
        print("   moves     %s" % dict(out))
    if by.get("Clock"):
        legs = collections.Counter(e[3] for e in by["Clock"])
        print("   clocks ran out most on: %s" % ", ".join("%s x%d" % kv for kv in legs.most_common(4)))
    if by.get("AirDeath"):
        k = collections.Counter(e[3].split("killed by ")[-1] for e in by["AirDeath"])
        print("   aircraft lost %d - killers: %s" % (len(by["AirDeath"]), ", ".join("%s %d" % kv for kv in k.most_common(5))))
    if by.get("Popup"):
        print("   popups: %s" % "; ".join(sorted({e[3] for e in by["Popup"]})[:5]))


def main(argv):
    path, pick, unit, rec = LOGS, None, None, None
    args = list(argv)
    while args:
        a = args.pop(0)
        if a == "--battle":
            pick = int(args.pop(0))
        elif a == "--unit":
            unit = args.pop(0)
        elif a == "--rec":
            rec = args.pop(0)
        else:
            path = a
    if os.path.isdir(path):
        logs = [os.path.join(path, f) for f in os.listdir(path) if f.endswith(".clog")]
        path = max(logs, key=os.path.getmtime)
    print("log:", path)
    text = decode(path)
    start = session_start(text)
    for n, (title, mis, lines) in enumerate(battles(text), 1):
        if pick and n != pick:
            continue
        kf = os.path.splitext(mis)[0] + ".logkey.json"
        key = json.load(open(kf, encoding="utf-8")) if os.path.isfile(kf) else {}
        ev = read(lines, key)
        if unit:
            print("\n== battle %d: %s - %s" % (n, title, unit))
            for t, kind, u, txt, _ in ev:
                if u == unit or u == unit.rsplit("_", 1)[0] + "_1" and kind in ("Decide", "StuckRoll"):
                    print("   %7.1f s  %-9s %s" % (t or 0, kind, txt))
        else:
            print("\n[battle %d]" % n, end="")
            scorecard(title, mis, ev)
        if rec and start and os.path.isfile(mis):
            r0 = json.loads(open(rec, encoding="utf-8").readline())["t"]
            b0 = next((start + x[4] for x in ev if x[4] is not None), None)
            b1 = max((start + x[4] for x in ev if x[4] is not None), default=None)
            if b0 and b0 - 120 <= r0 <= b1:  # the recording belongs to this battle
                track_report(name_dots(rec, ev, start, mission_places(mis), key), rec)


if __name__ == "__main__":
    main(sys.argv[1:])
