"""Round 5 heli test (30 Nov) - same route loop at 120 m, five other helicopter types (Ka-52 = what Ask3lad's
test drive uses and Dani says flies fine): does the looping depend on the type? Round 4 (AH-1F / BO 105): looped.
Round 4 heli test (30 Nov) - real way{} routes (the game's normal route system for AI aircraft), no triggers
moving them: a closed loop on our side at 50 / 120 / 250 m over the ground. Only question: do they follow it?
Round 3 notes (Ask3lad's trigger copied - ignored, they flew straight off the map):
Round 3 heli test (30 Nov) - Ask3lad's Sys_Heli_Patrol copied as is: ONE trigger per heli, periodicEvent 0,
enableAfterComplete no, then = near P1 -> go to P2, else = load the tree + go to P1 again (every tick until P1 is
reached). Round 2 (tree + order given once at mission start, then only at the points) crashed them all.
Round 2 notes:: a stand-alone user mission ndx_heli_test.blk made from Dani's last Ground Battle.
Ask3lad's pattern (his ground test drive Ka-52s): behaviour tree missionHitThePoint + unitMoveTo shuttle, altRange 300.
  Patrol_Rockets  AH-1F FFAR rockets  - shuttles between two points on our side overlooking the enemy
  Patrol_ATGM     BO 105 PAH-1 (HOT)  - the same, other flank
  Assault         AH-1F FFAR rockets  - behaviour tree missionAssault + unitAttackTarget on the enemy tanks"""
import math, re, sys
sys.path.insert(0, "MapWriter"); sys.path.insert(0, "testpack"); sys.argv = ["x"]
import map_writer as mw
from test_pack import strip, hint, trig
from air_battle import tm

SRC, OUT = sys.argv_src if hasattr(sys, "argv_src") else None, None
src = "/mnt/user-data/uploads/War Thunder/UserMissions/Ask3lad_MapWriter/mw_groundbattle_avg_arctic.blk"
out = "heli2/ndx_heli_test.blk"
t = strip(open(src, encoding="utf-8", newline="").read()).replace("\r\n", "\n")
level = re.search(r'level:t="levels/(\w+)\.bin"', t).group(1)
terr = mw.terrain(level)
gh = lambda x, z: terr.surface(x, z) or terr.height(x, z) or 0.0
pos = lambda a: [float(v) for v in re.search(r"(?ms)^  %s\{.*?tm:m=\[.*?\] \[.*?\] \[.*?\] \[([-\d.e]+), ([-\d.e]+), ([-\d.e]+)\]\]" % a, t).groups()]
bx, by, bz = pos("MW_Blue_Base"); rx, ry, rz = pos("MW_Red_Base")
d = math.hypot(rx - bx, rz - bz); ux, uz = (rx - bx) / d, (rz - bz) / d; px, pz = -uz, ux  # to enemy / sideways
red = [m.group(1) for m in re.finditer(r'(?ms)^  tankModels\{\n    name:t="([^"]+)".*?^    props\{.*?army:i=(\d)', t) if m.group(2) == "2"]

def at(f, s):  # f = share of the way to the enemy base, s = metres sideways
    x, z = bx + ux * d * f + px * s, bz + uz * d * f + pz * s
    return x, 200.0, z  # Ask3lad: 200 m absolute

def heli(name, cls, preset, x, y, z, head=0.0, way=""):
    return f'''  armada{{
    name:t="{name}"
    tm:m={tm(x, y, z, head)}
    unit_class:t="{cls}"
    objLayer:i=1
    closed_waypoints:b=yes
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
      army:i=1
      count:i=1
      free_distance:r=70
      floating_distance:r=50
      minimum_distance_to_earth:r=20
      altLimit:r=550
      attack_type:t="fire_at_will"
      skill:i=4
      speed:r=50
      plane{{
        wing_formation:t="Diamond"
        row_distances:r=3
        col_distances:r=3
        super_formation:t="Diamond"
        super_row_distances:r=1.5
        super_col_distances:r=1.5
        ai_skill:t="NORMAL"
        task:t="FLY_WAYPOINT"
      }}
    }}
    way{{
{way}    }}
  }}
'''

def area(name, x, y, z):
    return f'''  {name}{{
    type:t="Point"
    tm:m=[[1, 0, 0] [0, 1, 0] [0, 0, 1] [{x:.2f}, {y:.2f}, {z:.2f}]]
    objLayer:i=0
    props{{}}
  }}
'''

def move(obj, pt):
    return f'''      unitLoadBehTree{{
        name:t="missionHitThePoint"
        objects:t="{obj}"
        loadType:t="tree"
      }}
      unitMoveTo{{
        object_marking:i=0
        object_var_name:t=""
        object_var_comp_op:t="equal"
        object_var_value:i=0
        target:t="{pt}"
        target_var_name:t=""
        target_var_comp_op:t="equal"
        target_var_value:i=0
        target_marking:i=0
        waypointReachedDist:r=10
        recalculatePathDist:r=-1
        follow_target:b=no
        fastClimb:b=no
        destTimeMode:b=no
        teleportHeightType:t="absolute"
        useUnitHeightForTele:b=yes
        shouldKeepFormation:b=no
        teleportHeightValue:r=1000
        horizontalDirectionForTeleport:b=yes
        object:t="{obj}"
        move_type:t="move"
        altRange:p2=-100000, 300
      }}
'''

def near(obj, pt):
    return f'''      unitDistanceBetween{{
        value:r=500
        math:t="2D"
        object_type:t="any"
        object_marking:i=0
        object_var_name:t=""
        object_var_comp_op:t="equal"
        target_type:t="any"
        target_marking:i=0
        check_objects:t="any"
        check_targets:t="any"
        object:t="{obj}"
        target:t="{pt}"
      }}
'''

def down(obj):
    return trig("NDX_H2_Down_" + obj, "      periodicEvent{\n        time:r=1\n      }\n",
                '      unitWhenStatus{\n        object_type:t="isKilled"\n        check_objects:t="any"\n'
                '        object_marking:i=0\n        object_var_name:t=""\n        object_var_comp_op:t="equal"\n'
                '        object_var_value:i=0\n        target_type:t="isAlive"\n        check_period:r=1\n'
                f'        object:t="{obj}"\n      }}\n',
                hint("NDX test: %s is down" % obj).replace("time:r=2", "time:r=8"), repeat=False)

units, areas, trigs = [], [], []
every = lambda s: f"      periodicEvent{{\n        time:r={s}\n      }}\n"
def wp(name, x, y, z, last):
    return f'''      {name}{{
        type:t="normal"
        tm:m=[[1, 0, 0] [0, 1, 0] [0, 0, 1] [{x:.2f}, {y:.2f}, {z:.2f}]]
        props{{
          speed:r=150
          moveType:t="MOVETO_STRAIGHT"
          tas:b=no
          shouldKeepFormation:b=no
          canUsePathFinder:b=no
          waypointReachedDist:r=150
        }}
      }}
'''

for k, (name, cls, preset, h) in enumerate((("NDX_Ka52", "ka_52", "ka_52_default", 120),
                                           ("NDX_AH64A", "ah_64a", "", 120), ("NDX_Mi28N", "mi_28n", "", 120),
                                           ("NDX_AH1Z", "ah_1z", "", 120), ("NDX_UH1C", "uh_1c", "", 120))):
    o = (k - 2) * 120  # three loops side by side, 120 m apart
    pts = [(f, s_ + o) for f, s_ in ((0.05, -700), (0.30, -700), (0.30, 700), (0.05, 700))]
    xyz = []
    for f, s_ in pts:
        x, _, z = at(f, s_)
        xyz.append((x, gh(x, z) + h, z))
    way = "".join(wp("%s_wp_%02d" % (name, n + 1), *p, n == 3) for n, p in enumerate(xyz))
    x0, z0 = xyz[3][0], xyz[3][2]
    head = math.atan2(xyz[0][2] - z0, xyz[0][0] - x0)
    units.append(heli(name, cls, preset, x0, xyz[3][1], z0, head, way))
    trigs.append(down(name))
trigs.append(trig("NDX_H4_Hello", "      initMission{}\n", "",
                  hint("Heli test 5: Ka-52, AH-64A, Mi-28N, AH-1Z, UH-1C on a route loop at 120 m"), repeat=False))
t = re.sub(r'locName:t="[^"]*"', 'locName:t="NDX heli test 5 (%s)"' % level.replace("avg_", ""), t, count=1)
for key, add in (("\nunits{\n", units), ("\nareas{\n", areas), ("\ntriggers{\n", trigs)):
    i = t.index(key) + len(key)
    t = t[:i] + "".join(a.rstrip("\n") + "\n" for a in add) + t[i:]
assert t.count("{") == t.count("}"), "braces"
open(out, "w", encoding="utf-8", newline="").write(t.replace("\n", "\r\n"))
print(out, len(red), "enemy tanks; old spawn", [round(v) for v in at(-0.05, 0)], "points",
      [[round(v) for v in at(0.30, s)] for s in (-800, -200, 200, 800)])
