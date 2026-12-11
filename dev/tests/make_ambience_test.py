"""Ambience test (30 Nov, Dani: planes as battle immersion - low passes over the points / over you, dogfights).
Stand-alone user mission ndx_ambience_test.blk made from his last Ground Battle (test pack lines stripped):
  Pass_Front_1/2  F-16A pair, your side: route loop, low pass (100 m) along the middle of the battle, holds fire
  Pass_You_1/2    MiG-29 pair, enemy:    route loop, low pass (150 m) over your spawn, blue->red axis, holds fire
  Dogfight        2 F-16A vs 2 MiG-29, guns only, 2-2.5 km up over the battle, ordered at each other every 30 s
Every plane drops flares all the time (Dani: deco planes should flare more often) - the game's own way, from
its PvE bomber presets: plane{ weaponTriggers{ trigger "countermeasures", releaseSeriesNum -1 (no end), interval }}.
Every plane: back 20 s after a loss at its start (unitRespawn, like Ground Battle's planes); a hint on each loss.
Route heights: the highest ground within 1 km of each leg + the pass height (terrain from the Map Writer data)."""
import math, re, sys
sys.path.insert(0, "MapWriter"); sys.path.insert(0, "testpack"); sys.argv = ["x"]
import map_writer as mw
from test_pack import strip, hint, trig
from air_battle import tm

src = "/mnt/user-data/uploads/War Thunder/UserMissions/Ask3lad_MapWriter/mw_groundbattle_avg_arctic.blk"
out = "amb/ndx_ambience_test.blk"
t = strip(open(src, encoding="utf-8", newline="").read()).replace("\r\n", "\n")
level = re.search(r'level:t="levels/(\w+)\.bin"', t).group(1)
terr = mw.terrain(level)
gh = lambda x, z: terr.surface(x, z) or terr.height(x, z) or 0.0
box = terr.box
inside = lambda x, z: (min(max(x, box[0] + 600), box[2] - 600), min(max(z, box[1] + 600), box[3] - 600))
pos = lambda a: [float(v) for v in re.search(r"(?ms)^  %s\{.*?tm:m=\[.*?\] \[.*?\] \[.*?\] \[([-\d.e]+), ([-\d.e]+), ([-\d.e]+)\]\]" % a, t).groups()]
bx, by, bz = pos("MW_Blue_Base"); rx, ry, rz = pos("MW_Red_Base")
d = math.hypot(rx - bx, rz - bz); ux, uz = (rx - bx) / d, (rz - bz) / d; px, pz = -uz, ux
mx, mz = (bx + rx) / 2, (bz + rz) / 2


def clear(x0, z0, x1, z1, h):
    """Height for a leg: the highest ground near it + h."""
    top = 0.0
    for i in range(41):
        f = i / 40
        x, z = x0 + (x1 - x0) * f, z0 + (z1 - z0) * f
        for ox, oz in ((0, 0), (300, 0), (-300, 0), (0, 300), (0, -300)):
            top = max(top, gh(x + ox, z + oz))
    return top + h


def racetrack(cx, cz, ax, az, low, high):
    """Closed loop: run-in, low over (cx, cz) along (ax, az), climb out, turn wide, come back high."""
    L, W = 3500, 2500
    pts = [(cx - ax * L, cz - az * L), (cx, cz), (cx + ax * L, cz + az * L),
           (cx + ax * L - az * W, cz + az * L + ax * W), (cx - ax * L - az * W, cz - az * L + ax * W)]
    pts = [inside(x, z) for x, z in pts]
    ys = [clear(*pts[0], *pts[1], low) + 100, clear(*pts[0], *pts[2], low), clear(*pts[1], *pts[2], low) + 150,
          max(gh(*pts[3]), gh(*pts[4])) + high, max(gh(*pts[3]), gh(*pts[4])) + high]
    return [(x, y, z) for (x, z), y in zip(pts, ys)]


def wp(name, x, y, z, kmh):
    return f'''      {name}{{
        type:t="normal"
        tm:m=[[1, 0, 0] [0, 1, 0] [0, 0, 1] [{x:.2f}, {y:.2f}, {z:.2f}]]
        props{{
          speed:r={kmh}
          moveType:t="MOVETO_STRAIGHT"
          tas:b=no
          shouldKeepFormation:b=no
          canUsePathFinder:b=no
          waypointReachedDist:r=400
        }}
      }}
'''


def plane(name, cls, preset, army, x, y, z, head, attack, kmh, route=None):
    way = "".join(wp("%s_wp_%02d" % (name, i + 1), *p, kmh) for i, p in enumerate(route or []))
    return f'''  armada{{
    name:t="{name}"
    tm:m={tm(x, y, z, head)}
    unit_class:t="{cls}"
    objLayer:i=1
    closed_waypoints:b={"yes" if route else "no"}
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
      attack_type:t="{attack}"
      skill:i=4
      speed:r={kmh}
      plane{{
        wing_formation:t="Diamond"
        row_distances:r=3
        col_distances:r=3
        super_formation:t="Diamond"
        super_row_distances:r=1.5
        super_col_distances:r=1.5
        ai_skill:t="ACE"
        task:t="FLY_WAYPOINT"
        weaponTriggers{{
          trigger:t="countermeasures"
          set:b=yes
          releaseAfter:r=0.3
          releaseSeriesNum:i=-1
          releaseSeriesInterval:r=3.0
        }}
      }}
    }}
    way{{
{way}    }}
  }}
'''


def area(name, x, y, z, head=0.0):
    return f'''  {name}{{
    type:t="Point"
    tm:m={tm(x, y, z, head)}
    objLayer:i=0
    props{{}}
  }}
'''


def killed(obj):
    return ('      unitWhenStatus{\n        object_type:t="isKilled"\n        check_objects:t="any"\n'
            '        object_marking:i=0\n        object_var_name:t=""\n        object_var_comp_op:t="equal"\n'
            '        object_var_value:i=0\n        target_type:t="isAlive"\n        check_period:r=1\n'
            f'        object:t="{obj}"\n      }}\n')


every = lambda s: f"      periodicEvent{{\n        time:r={s}\n      }}\n"
wait = lambda s: f"      wait{{\n        time:r={s}\n      }}\n"
attack = lambda objs, tgts: ("      unitAttackTarget{\n        playerAttracted:b=no\n" + "".join(
    f'        object:t="{o}"\n' for o in objs) + "".join(f'        target:t="{o}"\n' for o in tgts) +
    "        fireRandom:b=yes\n      }\n")
units, areas, trigs = [], [], []
dog = {1: [], 2: []}


def add(name, cls, preset, army, x, y, z, head, attack_type, kmh, route=None, orders=""):
    units.append(plane(name, cls, preset, army, x, y, z, head, attack_type, kmh, route))
    areas.append(area("NDX_Start_" + name, x, y, z, head))
    trigs.append(trig("NDX_Back_" + name, every(2), killed(name),
                      hint("NDX ambience: %s is down" % name.replace("NDX_", "")).replace("time:r=2", "time:r=6") +
                      wait(20) + f'      unitPutToSleep{{\n        target:t="{name}"\n      }}\n' + wait(1) +
                      f'      unitWakeUp{{\n        target:t="{name}"\n      }}\n' +
                      f'      unitRespawn{{\n        delay:r=1\n        offset:p3=0, 0, 0\n        object:t="{name}"\n'
                      f'        target:t="NDX_Start_{name}"\n      }}\n' +
                      f'      unitSetProperties{{\n        object:t="{name}"\n        speed:r={kmh}\n      }}\n' + orders,
                      repeat=True))


# low passes: F-16A pair sideways along the middle of the battle; MiG-29 pair over your spawn along the axis
for tag, cls, preset, army, cx, cz, ax, az, low in (("Front", "f_16a_block_10", "f_16a_block_10_default", 1, mx, mz, px, pz, 100),
                                                    ("You", "mig_29_9_12", "mig_29_9_12_default", 2, bx, bz, -ux, -uz, 150)):
    for k in (0, 1):
        r = racetrack(cx + px * 150 * k, cz + pz * 150 * k, ax, az, low, 900)
        r = r[-1:] + r[:-1]  # start on the far high leg, so the first thing they do is a pass
        x0, y0, z0 = r[0]
        x1, _, z1 = r[1]
        add("NDX_Pass_%s_%d" % (tag, k + 1), cls, preset, army, x0 - ax * 300 * k, y0, z0 - az * 300 * k,
            math.atan2(z1 - z0, x1 - x0), "dont_aim", 800, r[1:] + r[:1])
# dogfight: 2 v 2, guns only, 4 km apart over the middle of the battle, facing each other
for army, cls, preset, s in ((1, "f_16a_block_10", "f_16a_block_10_default", -1), (2, "mig_29_9_12", "mig_29_9_12_default", 1)):
    for k in (0, 1):
        x, z = inside(mx + ux * 2000 * s + px * 300 * (k - 0.5), mz + uz * 2000 * s + pz * 300 * (k - 0.5))
        n = "NDX_Dog_%s_%d" % ("Blue" if army == 1 else "Red", k + 1)
        dog[army].append(n)
        units_y = gh(x, z) + 2000 + 300 * k
        head = math.atan2(-uz * s, -ux * s)
        add(n, cls, preset, army, x, units_y, z, head, "fire_at_will_air", 800)
orders = attack(dog[1], dog[2]) + attack(dog[2], dog[1])
trigs.append(trig("NDX_Dog_Orders", every(30), "", orders, repeat=True))
trigs.append(trig("NDX_Amb_Hello", "      initMission{}\n", "",
                  hint("Ambience test: low passes (F-16A pair mid-battle, MiG-29 pair over your spawn), 2v2 dogfight up high"),
                  repeat=False))

t = re.sub(r'locName:t="[^"]*"', 'locName:t="NDX ambience test (%s)"' % level.replace("avg_", ""), t, count=1)
for key, add_ in (("\nunits{\n", units), ("\nareas{\n", areas), ("\ntriggers{\n", trigs)):
    i = t.index(key) + len(key)
    t = t[:i] + "".join(a.rstrip("\n") + "\n" for a in add_) + t[i:]
assert t.count("{") == t.count("}"), "braces"
open(out, "w", encoding="utf-8", newline="").write(t.replace("\n", "\r\n"))
print(out, "box", [round(v) for v in box], "bases", round(bx), round(bz), round(rx), round(rz))
for u in units:
    n = re.search(r'name:t="([^"]+)"', u).group(1)
    ws = re.findall(r"\[([-\d.]+), ([-\d.]+), ([-\d.]+)\]\]\n", u)
    print(n, [(round(float(a)), round(float(b)), round(float(c))) for a, b, c in ws])
