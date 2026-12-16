"""Map data check: where is the water, and is the height data sane?  (16 Dec 2026)

    python dev\\tests\\watercheck.py [map ...]        (no map: every Ground map)

Run it after a game update or when a map is added. Per map it compares the two things Ground Battle takes for water:
- the map picture's colour rule (ground_battle.water_mask before the heights are added), and
- the height data: ground more than ground_battle.WADE metres below the map's water level (deep_water).
"height only" is water the picture missed (Poland's west bay, Kursk's river) - the tool now counts it as water;
"picture only" is shallow water, or roofs / shadows the colour rule takes for water (look at the map if it is large).
"odd" counts height cells more than 400 m below the water level: an ocean floor (Guadalcanal), or bad data - on
16 Dec 2026 Carentan showed 125,000 of them, which was map_writer's height reader not wrapping 16-bit sums (fixed).
"""
import os, sys
root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [root, os.path.join(root, "data")]
import map_writer as mw, ground_battle as gb

S = 256
maps = sys.argv[1:] or [k for k, v in mw.MAPS.items() if v.get("kind") == "Ground"]
print("%-30s %8s %7s %12s %13s %7s" % ("map", "level", "both %", "height only", "picture only", "odd"))
for m in maps:
    try:
        keep, gb.deep_water = gb.deep_water, lambda *a: None  # the picture's rule alone
        gb._water.pop(m, None)
        pic = gb.water_mask(m, mw)
        gb.deep_water = keep
        gb._water.pop(m, None)
        if not pic:
            print("%-30s no picture" % m)
            continue
        p = pic[0].convert("L").resize((S, S)).tobytes()
        deep = gb.deep_water(m, mw, pic[2], (S, S))
        d = deep.tobytes() if deep else bytes(S * S)
        g, level = mw.terrain(m).fine, mw.terrain(m).water
        broken = sum(1 for h in g.h[::16] if h != mw.NODATA and h - level * 4 <= -1600) * 16
        pct = lambda f: 100.0 * sum(1 for a, b in zip(d, p) if f(a, b > 127)) / (S * S)
        print("%-30s %8.1f %7.1f %12.1f %13.1f %7d" % (m, level, pct(lambda a, b: a and b), pct(lambda a, b: a and not b),
                                                     pct(lambda a, b: b and not a), broken))
    except Exception as e:
        print("%-30s ERROR %s" % (m, e))
