"""Writes "No camera mount - aircraft.txt": aircraft where the Loadout Fixer finds no camera spot (no optic
mount, no free weapon point with the default loadout, no pylon). Uses the Fixer's own rules, so run it AFTER
points.json is rebuilt (it reads data\\points.json through loadout_fixer).
usage: make_nocam_list.py <extracted gamedata> <game version> <Map Writer data dir> <out.txt>"""
import os, re, json, sys
G, VER, DATA, OUT = sys.argv[1:5]
sys.path.insert(0, DATA)
import loadout_fixer as lf  # noqa: E402  (needs tkinter importable; on Linux stub it if missing)

FM = os.path.join(G, "flightmodels")
air = json.load(open(os.path.join(DATA, "battle.json")))["aircraft"]
NAT = {"usa": "USA", "germany": "Germany", "ussr": "USSR", "britain": "Britain", "japan": "Japan", "china": "China",
       "italy": "Italy", "france": "France", "sweden": "Sweden", "israel": "Israel"}
ids = []
for k in air:
    p = os.path.join(FM, k.lower() + ".blk")
    if not os.path.isfile(p):
        continue
    t = open(p, encoding="utf-8", errors="replace").read()
    pres = [os.path.join(G, r.split("/", 1)[1].lower())
            for r in re.findall(r'blk:t="([^"]+weaponpresets/[^"]+\.blk)"', t, re.I)]
    pres = [open(q, encoding="utf-8", errors="replace").read() for q in pres if os.path.isfile(q)]
    head = "// Ask3lad Test Drive 3.0 player: %s\n" % k
    if lf.camera_mount(t + "".join(pres))[2] is None and \
            not lf.free_point(head + t + (pres[0] if pres else ""), {}):
        ids.append(k)
jets = sum(1 for k in ids if air[k].get("jet"))
out = ["""NO CAMERA MOUNT - laser/TV weapon camera view stays inside the aircraft
========================================================================
%d aircraft (game %s). Their 3D model has no camera mount, no hidden pylon and no free
external weapon point (a bomb/rocket point under the wing or fuselage that the loaded loadout doesn't use -
the Fixer hangs the camera there when it can). Most left here only carry guns, or carry their bombs in an
internal bay. The fixer still adds the laser and camera parts, and the log says 'no safe point'. Laser
weapons fire from third person; the camera view is unusable. Counted with each aircraft's default loadout -
a different loadout can free or use up points. Mostly WW2 propeller aircraft, plus %d early jets.
""" % (len(ids), VER, jets)]
by = {}
for k in ids:
    by.setdefault(NAT.get(air[k]["nation"], air[k]["nation"].title()), []).append((air[k]["name"], k))
for n in sorted(by):
    out.append("%s (%d)\n%s\n%s\n" % (n, len(by[n]), "-" * len(n),
               "\n".join("%s (%s)" % x for x in sorted(by[n], key=lambda x: x[0].lower()))))
open(OUT, "w", newline="\r\n").write("\n".join(out))
print(len(ids), "aircraft on the list")
