"""Find the game's ammo bar on the screen (20 Dec 2026, Dani: "the overlay automatically seeks out the black box
... when the box moves the ammo icon should move with it").

The bar is a row of equal key tabs ("1", "2", "G" ...) above the boxes, centred on the screen; it shifts when a box
comes or goes (no towing hook in the sniper view). A tab is see-through, but its border is not: a dark line with a
bright line right inside it, on any background. So: mean brightness per column over a few rows, the places where
dark turns bright (a tab starts) or bright turns dark (it ends), and the row of equal tabs at one pitch that sits
in the middle of the screen. Worked out on Dani's own recording (1080p, compact HUD: tab 65 wide, 70 apart,
24 high, 105 moments: every one with the game in it found, 3 or 4 boxes). PIL only - numpy is not in the EXE."""
from PIL import Image

STEP, GLOW = 30, -6  # dark -> bright by at least this; the bright line may be this much under the tab's fill (blur)


def means(img, box, across):
    """Mean brightness of each column (across=False: each row) of a part of a grey picture."""
    part = img.crop(box)
    w, h = part.size
    return list(part.resize((1, h) if across else (w, 1), Image.BOX).tobytes())


def edges(c):
    """-> (starts, ends): places where a tab border starts (dark, bright, fill) / ends (fill, bright, dark)."""
    a = [x for x in range(len(c) - 5) if c[x + 1] - c[x] >= STEP and c[x + 1] - c[x + 4] >= GLOW]
    b = [x for x in range(5, len(c)) if c[x - 1] - c[x] >= STEP and c[x - 1] - c[x - 4] >= GLOW]
    return a, b


def chain(c, cx):
    """The row of equal tabs centred on cx in one line of column means -> (left, width, pitch, count) or None."""
    a, b = edges(c)
    sa, sb, best = set(a), set(b), None
    near = lambda s, v: any(v + d in s for d in (-1, 0, 1))
    for l in a:
        for r in (r for r in b if 30 <= r - l <= 170):
            w = r - l + 1
            nxt = [x for x in a if 2 <= x - r <= max(4, w // 5)]
            for p in ([nxt[0] - l] if nxt else [0]):
                n = 1
                while p and near(sa, l + n * p) and near(sb, r + n * p):
                    n += 1
                if abs((l + (n - 1) * p + r) / 2.0 - cx) <= 3 and (not best or n > best[3]):
                    best = (l, w, p or round(w * 70 / 65.0), n)
    return best


def find(img, cx):
    """img: grey strip of the screen's lower middle; cx: the screen's centre in it.
    -> (x of tab 1, y of the tabs' top, tab width, pitch, tabs, tab height) or None."""
    W, H = img.size
    seen = {}
    for y in range(0, H - 8, 3):
        got = chain(means(img, (0, y, W, y + 8), False), cx)
        if got:
            seen.setdefault(got, []).append(y)
    # the longest row of tabs that at least two lines agree on (a shorter one is the same row with a border missed)
    for (l, w, p, n), ys in sorted(seen.items(), key=lambda kv: (-kv[0][3], -len(kv[1]))):
        if len(ys) < 2:
            continue
        y0 = max(0, ys[0] - 12)
        rows = means(img, (l + 2, y0, l + w - 2, min(H, ys[-1] + 8 + w // 2)), True)
        top = [t + y0 for t in edges(rows)[0] if t + y0 <= ys[0] + 3]
        # the lower border is softer (two lines): the first clear drop below the tab's middle
        bottom = [t + y0 for t in range(2, len(rows)) if t + y0 >= ys[-1] + 4 and rows[t - 2] - rows[t] >= STEP]
        if top and bottom and 0.28 <= (bottom[0] - top[-1] + 1) / float(w) <= 0.5:
            return l, top[-1], w, p, n, bottom[0] - top[-1] + 1
    return None


def boxes(found, left=0, top=0):
    """find()'s answer -> (x, y of box 1 on the screen, size in % of the standard look).
    Measured: a box starts 1 pixel left of its tab and 23 pixels under the tab's top, at 70 pixels from tab to tab."""
    l, y, w, p, n, h = found
    k = p / 70.0
    return left + l - 1, top + y + int(round(23 * k)), int(round(k * 100))
