# Corrects areas.json: an area belongs to the map of the MISSION that uses it - the mission's own areas plus those of
# every template it imports (templates often carry another map's level line, or "water"; the old data went by that
# line). An entry that no mission of its map uses, but missions of other maps do, is moved to those maps.
# usage: fix_areas.py <folder that holds gamedata/ (mis.vromfs.bin unpacked)> [out areas.json]   (without out: report only)
# 30 Dec 2026. The result replaces areas.json in data\\mapdata1.pack (same member order, nothing else touched).
import sys, os, re, json, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", ".."), os.path.join(HERE, "..", "..", "data")]
import map_writer as mw
ROOT = sys.argv[1]; ALL = os.path.join(ROOT, "gamedata", "missions")
IMPORT = re.compile(r'file:t="(gamedata/missions/[^"]+\.blk)"')
LEVEL = re.compile(r'level:t="levels/([^"]+)\.bin"')
AREA = re.compile(r'(\w+)\s*\{\s*type:t="(\w+)"\s*tm:m=\[\[([^\]]*)\]\s*\[[^\]]*\]\s*\[([^\]]*)\]\s*\[([^\]]*)\]\]')

def shapes(path):
    """(centre (x, z), box corners or None) of every area in a mission file."""
    out = []
    for name, typ, ax, az, pos in AREA.findall(text(path)):
        ax, az, p = ([float(v) for v in s.split(",")] for s in (ax, az, pos))
        cx, cz = p[0], p[2]
        box = [(cx - s1 * ax[0] / 2 - s2 * az[0] / 2, cz - s1 * ax[2] / 2 - s2 * az[2] / 2) for s1, s2 in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
        out.append(((cx, cz), box))
    return out

def level(path):
    m = LEVEL.search(text(path))
    return m.group(1) if m else None

def same(e, shape):
    (cx, cz), box = shape
    if "c" in e:
        return abs(e["c"][0] - cx) <= 1 and abs(e["c"][1] - cz) <= 1
    return sorted((round(x), round(z)) for x, z in e["box"]) == sorted((round(x), round(z)) for x, z in box) or \
        all(min(abs(c[0] - x) + abs(c[1] - z) for x, z in box) <= 2 for c in e["box"])

files = {}  # lower-case path from gamedata/ -> real path (import lines don't always match the files' case)
for r_, _, fs in os.walk(ALL):
    for f in fs:
        if f.endswith(".blk"):
            p_ = os.path.join(r_, f)
            files[os.path.relpath(p_, ROOT).replace(os.sep, "/").lower()] = p_
_text = {}
def text(p_):
    if p_ not in _text:
        _text[p_] = open(p_, encoding="utf-8", errors="replace").read()
    return _text[p_]

def with_imports(p_, seen):
    if p_ in seen:
        return
    seen.add(p_)
    for imp in IMPORT.findall(text(p_)):
        q = files.get(imp.lower())
        if q:
            with_imports(q, seen)

_shapes = {}
def shapes_of(p_):
    if p_ not in _shapes:
        _shapes[p_] = shapes(p_)
    return _shapes[p_]

used = collections.defaultdict(set)  # map -> every file its missions use
for p_ in files.values():
    if "template" in os.path.basename(p_).lower():
        continue
    l = level(p_)
    if l and l != "water":
        with_imports(p_, used[l])
own_shapes = {m: [s for f in fs for s in shapes_of(f)] for m, fs in used.items()}

def index(sh):
    ix = collections.defaultdict(list)
    for s in sh:
        ix[(round(s[0][0] / 8), round(s[0][1] / 8))].append(s)
    return ix

def lookup(ix, e):
    cx, cz = e["c"] if "c" in e else (sum(c[0] for c in e["box"]) / 4, sum(c[1] for c in e["box"]) / 4)
    k = (round(cx / 8), round(cz / 8))
    return any(same(e, s) for dx in (-1, 0, 1) for dz in (-1, 0, 1) for s in ix.get((k[0] + dx, k[1] + dz), ()))

own_ix = {m: index(sh) for m, sh in own_shapes.items()}
areas = json.loads(json.dumps(mw.AREAS))
moved = collections.Counter(); unknown = collections.Counter(); copies = collections.Counter()
GROUND = {m for m in areas if mw.MAPS.get(m, {}).get("kind") == "Ground"}  # only Ground maps are corrected
for w in sorted(GROUND):
    for e in list(areas[w]):
        if w in own_ix and lookup(own_ix[w], e):
            continue
        to = [m for m, ix in own_ix.items() if m != w and m in GROUND and lookup(ix, e)]
        if not to or len(to) > 3:
            unknown[w] += 1  # used by no mission of today's game, or by many maps (a stock template): left where it is
            continue
        copies[len(to)] += 1
        areas[w].remove(e)
        for m in to:
            if e not in areas[m]:
                areas[m].append(e)
            moved[(w, m, e["label"])] += 1
print("missions' maps:", len(used), " entries no mission uses today (left in place):", sum(unknown.values()), dict(unknown.most_common(8)))
print("moved entries by number of maps they went to:", dict(copies))
# a Ground map left without a battle area: the ones its own missions define (their templates' level line had sent
# them nowhere) - <mode>_battle_area_arcade / _hardcore; a Box's scale is its full size, a Cylinder's its radius
BATTLE = re.compile(r'((?:bttl|conq|dom)\w*_battle_area_(?:arcade|hardcore))\s*\{\s*type:t="(\w+)"\s*tm:m=\[\[([^\]]*)\]\s*\[[^\]]*\]\s*\[([^\]]*)\]\s*\[([^\]]*)\]\]')
added = {}
for m in sorted(GROUND):
    if any(a["label"] == "Tank battle area" for a in areas[m]):
        continue
    for f in sorted(used.get(m, ())):
        for name, typ, ax, az, pos in BATTLE.findall(text(f)):
            ax, az, p_ = ([float(v) for v in s.split(",")] for s in (ax, az, pos))
            if typ == "Box":
                e = {"cat": "battle", "label": "Tank battle area", "box": [[round(p_[0] - s1 * ax[0] / 2 - s2 * az[0] / 2),
                     round(p_[2] - s1 * ax[2] / 2 - s2 * az[2] / 2)] for s1, s2 in ((1, 1), (-1, 1), (-1, -1), (1, -1))]}
            elif typ == "Cylinder":
                e = {"cat": "battle", "label": "Tank battle area", "c": [round(p_[0]), round(p_[2])], "r": round(abs(ax[0]))}
            else:
                continue
            if e not in areas[m]:
                areas[m].append(e); added.setdefault(m, []).append(e.get("box") or (e["c"], e["r"]))
print("battle areas added from the maps' own missions:", {m: v for m, v in added.items()})
by = collections.defaultdict(collections.Counter)
for (w, m, lab), n in moved.items():
    by[(w, m)][lab] += n
for (w, m), c in sorted(by.items()):
    print("  %-26s -> %-26s %s" % (w, m, dict(c)))
print("entries before", sum(len(v) for v in mw.AREAS.values()), "after", sum(len(v) for v in areas.values()))
for m in sorted(areas):
    a, b = len(mw.AREAS[m]), len(areas[m])
    if a != b:
        print("  %-28s %d -> %d" % (m, a, b))
if len(sys.argv) > 2:
    json.dump(areas, open(sys.argv[2], "w"))
