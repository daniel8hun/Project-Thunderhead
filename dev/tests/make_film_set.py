"""FILM SET (30 Nov, Dani: trailer footage without the replay viewer). Ambience test v2 machinery, pumped:
- You: immortal, not targeted by the AI (unitSetProperties isImmortal / targetableByAi) - sit and film.
- 12 low-pass jets (6 a side, 3 types each) over YOU, back in every 24 s: a pass every ~2 s; 40-120 m, 1300 km/h.
- 3 v 3 gun dogfight overhead; an S-75 SAM site behind the enemy base (fires at your side's jets).
- Fires / smoke columns around the middle of the battle, distant bomb blasts every few seconds.
- The battle's slow-motion key works live. Every plane drops flares.
Ambience test v2 (30 Nov, after Dani's first video: "they didn't pass me over the ground, but in the air they
sure did" - the 'over you' pass flew over the fixed spawn while he had driven off). v2: the planes passing over
YOU follow you - unitMoveTo target "You" (follow_target yes, as the game's missions do with "player"), a low
height band (altRange) over the battle's highest ground, then out to a far exit point once within 700 m, and back
in every 50 s: 2 MiG-29 (enemy, exit behind your base) + 1 F-16A (yours, exit behind the enemy base), staggered.
v1 notes:
Ambience test (30 Nov, Dani: planes as battle immersion - low passes over the points / over you, dogfights).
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
out = "film/ndx_film_set.blk"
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


# ---- film set
tops = sorted(h_ for h_ in (gh(bx + ux * d * f + px * s_, bz + uz * d * f + pz * s_) for f in [i / 10 for i in range(-5, 16)]
                            for s_ in range(-3000, 3001, 250)) if h_ < 3000)
top = tops[int(len(tops) * 0.95)]
lo, hi = top + 40, top + 120
KMH = 1300


def move_to(obj, target, follow, a0, a1):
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
        speed:r={KMH}
        altRange:p2={a0:.0f}, {a1:.0f}
      }}
'''


near_you = lambda obj: ('      unitDistanceBetween{\n        value:r=700\n        math:t="2D"\n        object_type:t="any"\n'
                        '        object_marking:i=0\n        object_var_name:t=""\n        object_var_comp_op:t="equal"\n'
                        '        target_type:t="any"\n        target_marking:i=0\n        check_objects:t="any"\n'
                        f'        check_targets:t="any"\n        object:t="{obj}"\n        target:t="You"\n      }}\n')
BLUE = [("f_16a_block_10", "f_16a_block_10_default"), ("f_15a", "f_15a_default"), ("tornado_gr1", "tornado_gr1_default")]
RED = [("mig_29_9_12", "mig_29_9_12_default"), ("su_27", "su_27_default"), ("su_25", "su_25_default")]
PERIOD, N = 24, 6
passers = []
for i in range(N):
    for army, types in ((2, RED), (1, BLUE)):
        passers.append(("NDX_Film_%s_%d" % ("Red" if army == 2 else "Blue", i + 1),) + types[i % 3] + (army,))
for k, (n, cls, preset, army) in enumerate(passers):
    sgn = 1 if army == 2 else -1
    side = (k % 6 - 2.5) * 700
    sx, sz = inside(mx + ux * 6000 * sgn + px * side, mz + uz * 6000 * sgn + pz * side)
    ex, ez = inside(mx - ux * 6000 * sgn + px * side * 1.5, mz - uz * 6000 * sgn + pz * side * 1.5)
    areas.append(area("NDX_Exit_" + n, ex, top + 700, ez))
    add(n, cls, preset, army, sx, top + 700, sz, math.atan2(-uz * sgn, -ux * sgn), "dont_aim", KMH)
    trigs.append(trig("NDX_In_" + n, every(PERIOD), "", move_to(n, "You", True, lo, hi) +
                      f'      triggerEnable{{\n        target:t="NDX_Out_{n}"\n      }}\n', enabled=False))
    trigs.append(trig("NDX_Out_" + n, every(1), near_you(n), move_to(n, "NDX_Exit_" + n, False, top + 300, top + 900) +
                      f'      triggerDisable{{\n        target:t="NDX_Out_{n}"\n      }}\n', enabled=False))
    trigs.append(trig("NDX_Go_" + n, "      initMission{}\n", "", wait(round(4 + k * PERIOD / len(passers), 1)) +
                      f'      triggerEnable{{\n        target:t="NDX_In_{n}"\n      }}\n', repeat=False))
# dogfight 3 v 3 overhead, guns only
for army, types, s in ((1, BLUE, -1), (2, RED, 1)):
    for k in range(3):
        cls, preset = types[(k + 1) % 3]
        x, z = inside(mx + ux * 2500 * s + px * 400 * (k - 1), mz + uz * 2500 * s + pz * 400 * (k - 1))
        n = "NDX_Dog_%s_%d" % ("Blue" if army == 1 else "Red", k + 1)
        dog[army].append(n)
        add(n, cls, preset, army, x, top + 1500 + 250 * k, z, math.atan2(-uz * s, -ux * s), "fire_at_will_air", 900)
trigs.append(trig("NDX_Dog_Orders", every(30), "", attack(dog[1], dog[2]) + attack(dog[2], dog[1]), repeat=True))
# you: immortal and ignored by the AI
trigs.append(trig("NDX_Film_You", every(5), "", '      unitSetProperties{\n        object:t="You"\n        isImmortal:b=yes\n'
                  '        targetableByAi:b=no\n      }\n', repeat=True))
# S-75 SAM site 1.2 km behind the enemy base (the test pack's linked site)
from test_pack import unit_block, SAM
cx, cz = rx + ux * 1200, rz + uz * 1200
for role, cls, nn in SAM:
    names = []
    for i in range(nn):
        a = 2 * math.pi * i / nn
        x, z = (cx + 45 * math.cos(a), cz + 45 * math.sin(a)) if role == "launcher" else (cx + (12 if role == "tracker" else -12), cz)
        names.append("NDX_SAM_%s_%d" % (role.title(), i + 1))
        units.append(unit_block(names[-1], cls, x, gh(x, z) + 1, z))
    units.append('  squad{\n    name:t="NDX_SAM_%s_Squad"\n    tm:m=[[1, 0, 0] [0, 1, 0] [0, 0, 1] [%.2f, %.2f, %.2f]]\n'
                 '    props{\n%s    }\n  }' % (role.title(), cx, gh(cx, cz), cz, "".join('      squad_members:t="%s"\n' % m for m in names)))
trigs.append(trig("NDX_SAM_Site", "      initMission{}\n", "",
                  '      unitsSetSite{\n        missileChannelsMax:i=2\n        detector:t="NDX_SAM_Detector_Squad"\n'
                  '        tracker:t="NDX_SAM_Tracker_Squad"\n        fireUnit:t="NDX_SAM_Launcher_Squad"\n'
                  '        object_type:t="isActive"\n      }\n', repeat=False))
# fires and smoke columns around the middle; distant blasts
fx = []
for i in range(8):
    a = 2 * math.pi * i / 8 + 0.4
    r_ = 600 + 350 * (i % 3)
    x, z = mx + math.cos(a) * r_, mz + math.sin(a) * r_
    fx.append("NDX_FX_%d" % (i + 1))
    areas.append(area(fx[-1], x, gh(x, z), z))


def effect(name, target, loop):
    return (f'      unitPlayEffect{{\n        effect:t="{name}"\n        offset:p3=0, 0, 0\n        show:b=yes\n'
            f'        loop:b={"yes" if loop else "no"}\n        scale:r=1\n        effect_type:t="specify"\n'
            f'        radiusOffset:p2=0, 0\n        attach:b=no\n        loopSpawn:b=no\n        delay:p2=0, 0\n'
            f'        target:t="{target}"\n      }}\n')


trigs.append(trig("NDX_FX_Fires", "      initMission{}\n", "", "".join(
    effect("location_fire_composite" if i % 2 == 0 else "ship_smoke_big", f, True) for i, f in enumerate(fx)), repeat=False))
blast = "".join(wait(3) + effect("bomb_expl_500kg", fx[(i * 3) % len(fx)], False) for i in range(len(fx)))
trigs.append(trig("NDX_FX_Blasts", every(1), "", blast, repeat=True))
trigs.append(trig("NDX_Amb_Hello", "      initMission{}\n", "",
                  hint("FILM SET: you're immortal and ignored - 12 jets passing over you, a 3v3 dogfight, SAMs, fires. "
                       "Slow motion is on your slow-motion radio key."), repeat=False))

t = re.sub(r'locName:t="[^"]*"', 'locName:t="NDX FILM SET (%s)"' % level.replace("avg_", ""), t, count=1)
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
