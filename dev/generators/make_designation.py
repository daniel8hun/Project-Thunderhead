"""Usage: make_designation.py <extracted gamedata (weapons + sensors)> <game version> <out designation.json>

What a guided weapon needs from the plane to be aimed ("designation"), and what each sensor provides - for the
Support Aircraft tab's "On your planes" check (weapon_help.py).
  weapons: {"gamedata/weapons/.../x.blk": {"src": [...], "lock": m, "minSize": m, "air": bool}}
           src = the weapon's designationSourceType list (any one of them is enough). Launcher/container
           files take the list of the missile they hold.
  sensors: {"x": {"t": [tags], "m": {source: [radar mode names]}, "n": display name}}
           tags: the designation sources a radar gives (radar, radarSs = surface targets, sensor), or esm
           (passive radar receiver), irst, tracker (targeting-pod auto tracker)
"""
import json, os, re, sys

G, VER, OUT = sys.argv[1], sys.argv[2], sys.argv[3]


def walk(sub):
    root = os.path.join(G, sub)
    for dp, _, fs in os.walk(root):
        for f in fs:
            if f.endswith(".blk"):
                p = os.path.join(dp, f)
                yield ("gamedata/" + os.path.relpath(p, G).replace(os.sep, "/")).lower(), \
                    open(p, encoding="utf-8", errors="ignore").read()


def num(t, k):
    m = re.search(r"\b%s:r\s*=\s*([\d.]+)" % k, t)
    return float(m.group(1)) if m else 0


files = dict(walk("weapons"))
weapons = {}
for key, t in files.items():
    src = sorted(set(re.findall(r'\bdesignationSourceType:t="([^"]+)"', t)))
    if src:
        weapons[key] = {"src": src, "lock": num(t, "lockDistance"), "minSize": num(t, "targetRadiusMin"),
                        "air": not re.search(r"aircraftAsTarget:b\s*=\s*(no|false)", t)}
for key, t in files.items():  # launchers / containers: the weapon they hold
    if key not in weapons:
        for ref in re.findall(r'blk:t="(gamedata/weapons/[^"]+\.blk)"', t, re.I):
            if ref.lower() in weapons:
                weapons[key] = weapons[ref.lower()]
                break

def modes(t):
    """{source: [radar mode names]} from the radar's action templates (setModeName + setDesignationSourceType)."""
    out, stack, cur = {}, [], None
    for line in t.splitlines():
        l = line.strip()
        if l.endswith("{"):
            stack.append(l[:-1])
            if len(stack) >= 2 and stack[-2] == "actionsTemplates":
                cur = {"names": [], "src": []}
        elif l == "}":
            if len(stack) >= 2 and stack[-2] == "actionsTemplates" and cur:
                for src in cur["src"]:
                    out.setdefault(src, [])
                    out[src] += [n for n in cur["names"] if n not in out[src]]
                cur = None
            if stack:
                stack.pop()
        elif cur is not None:
            m = re.match(r'(name|sourceType):t="([^"]+)"', l)
            if m and stack[-1] == "setModeName":
                cur["names"].append(m.group(2))
            elif m and stack[-1] == "setDesignationSourceType" and m.group(2) != "dummy":
                cur["src"].append(m.group(2))
    return out


sensors = {}
for key, t in walk("sensors"):
    if not re.search(r'^type:t="radar"', t, re.M):
        continue  # rwr, lws, mlws, lds
    name = key.rsplit("/", 1)[-1][:-4]
    title = (re.search(r'^name:t="([^"]+)"', t, re.M) or re.search(r'name:t="([^"]+)"', t))
    m = {}
    if "designationSourceType:i=" in t:
        tags = ["tracker"]
    elif "radarIntercept" in t:
        tags = ["esm"]
    elif re.search(r"\bband:i\s*=", t):  # radar bands = an active radar (some files add an IRST too)
        m = modes(t)  # the sources it gives, per mode; radars that declare none give a plain radar lock
        tags = sorted(set(m) | {"radar"}) + (["irst"] if 'visibilityType:t="infraRed"' in t else [])
    else:
        tags = ["irst"]
    sensors[name] = {"t": tags, "m": {k: v for k, v in m.items() if v}, "n": title.group(1) if title else name}

json.dump({"version": VER, "weapons": weapons, "sensors": sensors}, open(OUT, "w"), separators=(",", ":"))
print("%d guided weapons, %d sensors -> %s" % (len(weapons), len(sensors), OUT))
