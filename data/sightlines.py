"""Sightlines for Ground Battle: what each side can see of the battle area, from the map's heights.

Phase 2, step 1 (17 Nov): analysis + a picture to check it; nothing in the missions uses it yet.
- height grid: the battle area on a CELL m grid, raised by the tallest building, wall or tree in each cell where
  the level places objects (13 Dec: ground_battle.Layout.top_near, the obstacle layer); elsewhere towns (the map
  picture's built-up mask) raised TOWN m - the height data is bare ground
- exposure: viewshed sweeps from the enemy's threat points (their spawns, routes, the zones) - how many of
  them see a tank's hull (HULL m) at each cell; widely seen open ground = a killing zone
- hull-down spots: on your own half, spots where the threats see a tank's turret (TURRET m) but not its hull
Plain Python (no numpy in the EXE); a few seconds per battle.
"""
import math

CELL, TOWN, EYE, HULL, TURRET, RANGE, NEAR = 16.0, 8.0, 2.5, 1.0, 2.8, 1500.0, 200.0


def buildings(dst, mw):
    """(mask, box, size) of the map picture's buildings: dark colourless pixels, hatching closed, anything
    thinner than ~5 px (rails, road edges) dropped. None if the map has no picture."""
    import io
    from PIL import Image, ImageChops, ImageFilter
    views = sorted(mw.MAPS[dst].get("views", []), key=lambda v_: v_["box"][2] - v_["box"][0])
    if not views:
        return None
    img = Image.open(io.BytesIO(mw.read_pack(views[0]["img"]))).convert("RGB")
    r, g, b = img.split()
    sat = ImageChops.lighter(ImageChops.difference(r, g), ImageChops.difference(g, b))
    m = ImageChops.multiply(img.convert("L").point(lambda v: 255 if v < 95 else 0), sat.point(lambda v: 255 if v < 22 else 0))
    m = m.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))  # close the hatching
    m = m.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))  # open: thin lines out
    return m.load(), views[0]["box"], img.size


class Sight:
    def __init__(self, lay, pts, margin=400.0, dst=None, mw=None):
        """lay: ground_battle's Layout (heights, towns); pts: points the area must cover; dst + mw: the map,
        for its buildings (raised TOWN m like towns)."""
        self.lay = lay
        bld = buildings(dst, mw) if dst and mw else None
        xs, zs = [p[0] for p in pts], [p[1] for p in pts]
        b = lay.t.fine.box
        self.x0, self.z0 = max(b[0], min(xs) - margin), max(b[1], min(zs) - margin)
        self.x1, self.z1 = min(b[2], max(xs) + margin), min(b[3], max(zs) + margin)
        self.nx, self.nz = int((self.x1 - self.x0) / CELL) + 1, int((self.z1 - self.z0) / CELL) + 1
        h, self.valid = [], bytearray()  # valid: the map has height data there
        for j in range(self.nz):
            z = self.z0 + (j + 0.5) * CELL
            for i in range(self.nx):
                x = self.x0 + (i + 0.5) * CELL
                g = lay.t.height(x, z)
                self.valid.append(g is not None)
                # 13 Dec: the real buildings, walls and trees where the level places objects (their heights);
                # elsewhere the picture's guess, raised TOWN m
                tall = lay.top_near(x, z, CELL / 2) if hasattr(lay, "top_near") else None
                if tall is None:
                    solid = lay.built(x, z)
                    if bld and not solid:
                        px, bx = bld[0], bld[1]
                        u, v = int((x - bx[0]) / (bx[2] - bx[0]) * bld[2][0]), int((bx[3] - z) / (bx[3] - bx[1]) * bld[2][1])
                        solid = 0 <= u < bld[2][0] and 0 <= v < bld[2][1] and px[u, v] > 0
                    tall = TOWN if solid else 0.0
                h.append((g if g is not None else 0.0) + tall)
        self.h = h

    def cell(self, x, z):
        i, j = int((x - self.x0) / CELL), int((z - self.z0) / CELL)
        return j * self.nx + i if 0 <= i < self.nx and 0 <= j < self.nz else -1

    def ground(self, x, z):
        k = self.cell(x, z)
        return self.h[k] if k >= 0 else None

    def sees(self, a, b, eye, tgt):
        """Line of sight from a (eye m up) to b (tgt m up), over the grid."""
        ha, hb = self.ground(*a), self.ground(*b)
        if ha is None or hb is None:
            return False
        ya, yb = ha + eye, hb + tgt
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        n = int(d / CELL)
        for s in range(1, n):
            f = s / n
            g = self.ground(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f)
            if g is not None and g > ya + (yb - ya) * f:
                return False
        return True

    def viewshed(self, o, rays=240):
        """Cells where a tank's hull can be seen from o (radial sweep, RANGE m)."""
        ho = self.ground(*o)
        out = set()
        if ho is None:
            return out
        y0 = ho + EYE
        for r in range(rays):
            a = 2 * math.pi * r / rays
            ca, sa = math.cos(a), math.sin(a)
            best = -1e9  # steepest slope of the ground so far
            d = CELL  # ground closer than NEAR m counts for the slope, not as exposure
            while d <= RANGE:
                x, z = o[0] + ca * d, o[1] + sa * d
                k = self.cell(x, z)
                if k < 0:
                    break
                g = self.h[k]
                if d >= NEAR and self.valid[k] and (g + HULL - y0) / d >= best:
                    out.add(k)
                best = max(best, (g - y0) / d)
                d += CELL
        return out

    def exposure(self, threats):
        """{cell: how many threats see a hull there}."""
        cnt = {}
        for o in threats:
            for k in self.viewshed(o):
                cnt[k] = cnt.get(k, 0) + 1
        return cnt

    def hull_down(self, threats, region, n=12, step=48.0, gap=80.0):
        """Best hull-down spots inside region(x, z) -> bool: threats (300-RANGE m away) that see the turret
        but not the hull, minus those that see the hull too. [(score, x, z)]"""
        cands = []
        z = self.z0 + step / 2
        while z < self.z1:
            x = self.x0 + step / 2
            while x < self.x1:
                if region(x, z) and self.lay.ok(x, z):
                    good = bad = 0
                    for t in threats:
                        d = math.hypot(t[0] - x, t[1] - z)
                        if 300 <= d <= RANGE and self.sees(t, (x, z), EYE, TURRET):
                            if self.sees(t, (x, z), EYE, HULL):
                                bad += 1
                            else:
                                good += 1
                    if good >= 2:
                        cands.append((good - bad, x, z))
                x += step
            z += step
        cands.sort(reverse=True)
        out = []
        for c in cands:
            if all(math.hypot(c[1] - o[1], c[2] - o[2]) >= gap for o in out):
                out.append(c)
            if len(out) == n:
                break
        return out


def picture(dst, mw, sight, layers, path, size=1100):
    """Draw the analysis on the map's sharpest picture: exposure (red), hull-down spots (green, by side),
    threats (orange), routes, bases, zones. layers: dict - see ground_battle's debug hook."""
    import io
    from PIL import Image, ImageDraw
    views = sorted(mw.MAPS[dst].get("views", []), key=lambda v_: v_["box"][2] - v_["box"][0])
    box = views[0]["box"]
    img = Image.open(io.BytesIO(mw.read_pack(views[0]["img"]))).convert("RGB")
    # crop to the battle area
    W, H = img.size
    to_px = lambda x, z: ((x - box[0]) / (box[2] - box[0]) * W, (box[3] - z) / (box[3] - box[1]) * H)
    l, t_ = to_px(sight.x0, sight.z1)
    r, b = to_px(sight.x1, sight.z0)
    img = img.crop((int(l), int(t_), int(r), int(b)))
    k = size / max(img.size)
    img = img.resize((int(img.size[0] * k), int(img.size[1] * k)))
    P = lambda x, z: ((to_px(x, z)[0] - l) * k, (to_px(x, z)[1] - t_) * k)
    over = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    exp, n = layers["exposure"], max(1, layers["threat_count"])
    cs = CELL * k * W / (box[2] - box[0])
    for cell, c in exp.items():
        f = c / n
        if f >= 0.15:
            j, i = divmod(cell, sight.nx)
            x, y = P(sight.x0 + i * CELL, sight.z0 + (j + 1) * CELL)
            d.rectangle((x, y, x + cs, y + cs), fill=(255, 40, 30, int(40 + 150 * min(1.0, f))))
    for pts, col in layers.get("routes", []):
        d.line([P(*p) for p in pts], fill=col + (200,), width=2)
    for p in layers["threats"]:
        x, y = P(*p); d.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(255, 160, 0, 255))
    for p, col in layers.get("marks", []):
        x, y = P(*p); d.rectangle((x - 6, y - 6, x + 6, y + 6), outline=col + (255,), width=3)
    for (s, x_, z_), col in layers["spots"]:
        x, y = P(x_, z_)
        d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=col + (230,), outline=(0, 0, 0, 255))
        d.text((x + 8, y - 6), str(s), fill=(255, 255, 255, 255))
    for p in layers.get("zones", []):
        x, y = P(*p); rr = 50 * k * W / (box[2] - box[0])
        d.ellipse((x - rr, y - rr, x + rr, y + rr), outline=(255, 255, 255, 255), width=2)
    Image.alpha_composite(img.convert("RGBA"), over).convert("RGB").save(path)
