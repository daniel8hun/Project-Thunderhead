"""Usage: make_fm_tuning.py <unpacked gamedata dir> <game version> <out fm_tuning.json>

The flight-model values the Support Tuning tab overrides (Map Writer data\\fm_tuning.json): per flight model file
(fm/<name>.blk, lower case) its engines' max thrust, empty mass, wing strength and the speeds that break parts.
The tab writes a small flight model that includes the game's one and overrides these, scaled.
Also "weapons": {weapon file (gamedata/weapons/..., lower case): [kind, inner weapon]} for Weightless Loadout -
kind = rocket / bomb / payload (drop tanks, pods) / container (its inner weapon's file).
5 Dec: "aoa" {block path: [AoaLimits / UseAoAGLimits]} for AoA Unlock; "tvc" {Engine<N>/Nozzle0: [its thrust-vectoring
keys and blocks]} for Thrust Vectoring (only jets where every engine has a nozzle), "tvc_mode" = AvailableControls has
hasThrustVectoringMode (1), lacks it (0), or no such block (absent)."""
import json, os, re, sys

KEEP = {"ThrustMax", "EmptyMass", "CritOverload", "VNE", "MNE", "CockpitOpenedDoorBreakSpeed",
        "GearDestructionIndSpeed", "FlapsDestructionIndSpeedP0", "FlapsDestructionIndSpeedP1", "Type", "AfterburnerBoost",
        "AoaLimits", "UseAoAGLimits", "hasThrustVectoringMode", "HasThrustVecMainControlsMode"}
# 15 Dec: + "fuel" {MaxFuelMass<N>: kg} and "tanks" {tank<N>_capacity: kg} (Mass and Mass/Parts) for Fuel Load
TVC = ("AileronsToThrust", "ElevatorToThrust", "ReverseToThrust", "RudderToThrust", "AileronsToThrustDeflection",
       "ElevatorToThrustDeflection", "RudderToThrustDeflection")  # + 0/1 tables of the Deflection ones and RudderToThrust
TVC_BLOCKS = ("NozzleAnglesRanges", "NozzleAnglesAxesWeights")


def values(text):
    """[(block path, key, type, value text)] for the keys we need."""
    st, out = [], []
    for line in text.splitlines():
        s = line.split("//")[0].strip()
        if not s:
            continue
        if s.endswith("{"):
            st.append(s[:-1].strip().strip('"'))
            continue
        if s == "}":
            if st:
                st.pop()
            continue
        m = re.match(r'"?([\w]+)"?\s*:\s*(\w+)\s*=\s*(.*)$', s)
        if m and (m.group(1) in KEEP or m.group(1).startswith(("ThrustMax", "MaxFuelMass")) or re.match(r"tank\d+_capacity$", m.group(1)) or m.group(1).rstrip("01") in TVC or "/NozzleAngles" in "/".join(st)):
            out.append(("/".join(st), m.group(1), m.group(2), m.group(3).strip()))
    return out


def main():
    g, version, dst = sys.argv[1:4]
    fm_dir = os.path.join(g, "flightmodels", "fm")
    out = {}
    for fn in sorted(os.listdir(fm_dir)):
        if not fn.endswith(".blk"):
            continue
        text = open(os.path.join(fm_dir, fn), encoding="utf-8", errors="replace").read()
        if re.search(r'(?m)^\s*include\s', text):
            continue  # a flight model built from another file: skipped (the tab says the plane can't be tuned)
        v = values(text)
        e = {"engines": len(re.findall(r"(?m)^Engine\d+\s*\{", text)), "thrust": {}, "jet": False, "boost": {}}
        for path, k, t, val in v:
            if path.startswith("EngineType") and path.endswith("/Main/ThrustMax") and re.match(r"ThrustMax\d+$", k):
                e["thrust"].setdefault(path, {})[k] = float(val)
            elif path.startswith("EngineType") and path.endswith("/Main") and k == "Type":
                e["jet"] = e["jet"] or "jet" in val.lower() or "rocket" in val.lower()
            elif path.startswith("EngineType") and path.endswith("/Main") and k == "AfterburnerBoost":
                e["boost"][path] = float(val)
            elif path == "Mass" and k in ("EmptyMass", "GearDestructionIndSpeed"):
                e[k] = float(val)
            elif path == "Mass" and re.match(r"MaxFuelMass\d+$", k):
                e.setdefault("fuel", {})[k] = float(val)
            elif path == "Mass/Parts" and re.match(r"tank\d+_capacity$", k):
                # (in game 15 Dec: MaxFuelMass0 alone changed nothing on the MiG-29 - with SeparateFuelTanks the
                # tanks in Parts{} are what counts)
                e.setdefault("tanks", {})[k] = float(val)
            elif path == "Mass" and k.startswith("FlapsDestructionIndSpeedP"):
                e[k] = [float(x) for x in val.split(",")]
            elif path == "" and k == "CockpitOpenedDoorBreakSpeed":
                e[k] = float(val)
            elif path.endswith("/Strength") and k in ("CritOverload", "VNE", "MNE"):
                s = e.setdefault("strength", {}).setdefault(path, {})
                s[k] = [float(x) for x in val.split(",")] if k == "CritOverload" else float(val)
            elif k in ("AoaLimits", "UseAoAGLimits") and path == "Autopilot/Pitch":  # (Ask3lad leaves Autopilot/Aim)
                e.setdefault("aoa", {}).setdefault(path, []).append(k)
            elif k == "hasThrustVectoringMode" and path == "AvailableControls":
                e["tvc_mode"] = 1
            elif re.match(r"Engine\d+/Nozzle0(/|$)", path) and (k.rstrip("01") in TVC or k == "HasThrustVecMainControlsMode"
                                                                 or "/NozzleAngles" in path):
                p = "/".join(path.split("/")[:2])
                b = path.split("/")[2] if path.count("/") >= 2 else None
                e.setdefault("tvc", {}).setdefault(p, set()).add(b if b in TVC_BLOCKS else k)
        if "tvc_mode" not in e and re.search(r"(?m)^AvailableControls\s*\{", text):
            e["tvc_mode"] = 0
        if "tvc" in e:
            if len(e["tvc"]) == e["engines"] and e["jet"]:
                e["tvc"] = {p: sorted(ks) for p, ks in e["tvc"].items()}
            else:
                del e["tvc"]
        out["fm/" + fn.lower()] = e
    wpn = {}
    for root, _, files in os.walk(os.path.join(g, "weapons")):
        for fn in files:
            if not fn.endswith(".blk"):
                continue
            full = os.path.join(root, fn)
            t = open(full, encoding="utf-8", errors="replace").read()
            rel = "gamedata/" + os.path.relpath(full, g).replace(os.sep, "/").lower()
            m = re.search(r'(?m)^blk:t\s*=\s*"([^"]+)"', t)
            if re.search(r"(?m)^container:b\s*=\s*(yes|true)", t) and m:
                wpn[rel] = ["container", m.group(1)]
            else:
                k = next((b for b in ("rocket", "bomb", "payload") if re.search(r"(?m)^%s\s*\{" % b, t)), None)
                if k:
                    wpn[rel] = [k, ""]
    json.dump({"game_version": version, "fm": out, "weapons": wpn}, open(dst, "w"), separators=(",", ":"))
    print(len(wpn), "rocket / bomb / payload / container weapon files")
    print(len(out), "flight models;", sum(1 for e in out.values() if e["jet"]), "jets;",
          sum(1 for e in out.values() if "tvc" in e), "can vector thrust;", sum(1 for e in out.values() if "aoa" in e),
          "have AoA limits ->", dst, os.path.getsize(dst), "bytes")


if __name__ == "__main__":
    main()
