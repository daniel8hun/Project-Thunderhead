"""data/shells.json + data/shells.pack: every real vehicle shell (ground + naval guns) for the Ammo page (6 Dec 2026).
argv: config/modifications.blk, gamedata/weapons folder, lang folder (csv), data/ground_weapons.json, out folder.
Names as the game shows them: a shell by its bulletName (3BM60, M829A3), its type by the type's short name
(APFSDS, HE-TF, ATGM (tandem)); a belt by its ammo set's name (.50 API-T, 20 mm HE) and its bullets' types.
Football / event shells left out (Dani). A shell name defined differently by several guns: one row per look."""
import collections, csv, glob, hashlib, json, os, re, sys, zlib
mods_p, wdir, lang, gw, out = sys.argv[1:6]
EN = {}
for f in glob.glob(os.path.join(lang, "*.csv")):
    for r in csv.reader(open(f, encoding="utf-8-sig"), delimiter=";"):
        if len(r) > 1 and r[1]:
            EN.setdefault(r[0].lower(), r[1])
TYPE = [("apds_fs", "APFSDS"), ("apds", "APDS"), ("apcbc", "APCBC"), ("aphebc", "APHEBC"), ("aphe", "APHE"),
        ("apcr", "APCR"), ("apbc", "APBC"), ("apc", "APC"), ("ap_", "AP"), ("sapcbc", "SAPCBC"), ("sap", "SAP"),
        ("heat_fs", "HEAT-FS"), ("heat", "HEAT"), ("hesh", "HESH"), ("he_frag_dist_fuse", "HE-TF"),
        ("he_frag_radio_fuse", "HE-VT"), ("he_frag", "HE"), ("he_", "HE"), ("atgm", "ATGM"), ("sam", "SAM"),
        ("smoke", "Smoke"), ("shrapnel", "Shrapnel"), ("canister", "Canister"), ("practice", "Practice")]
SKIP = re.compile(r"football|fake|tutorial|snowball|firework|april|halloween|event|xmas|newyear|_fun_|joke", re.I)
VEH = {k[:-4].lower(): v.get("on", []) for k, v in json.load(open(gw, encoding="utf-8"))["w"].items()}


def short(bt):
    t = bt.lower()
    return EN.get(t + "/name/short") or next((v for k, v in TYPE if (t + "_").startswith(k)), t.replace("_", " "))


def look(text, ind, mod):
    """(name, type, belt?, first bullet type) of a bullet set, the way the game names it."""
    names = re.findall(r'^%sbulletName:t="([^"]+)"' % ind, text, re.M)
    types = re.findall(r'^%sbulletType:t="([^"]+)"' % ind, text, re.M)
    if not names:
        return None
    tl = []
    for t in types:
        if short(t) not in tl:
            tl.append(short(t))
    if len(set(names)) == 1:
        n = names[0].lower()
        nm = EN.get(n) or EN.get(n + "/short")
        return (nm, " / ".join(tl[:3]), False, types[:1]) if nm else None  # no game name: not a shell you can pick
    m = (mod or "").lower()
    nm = EN.get(m + "/name") or ("Universal" if m.endswith("universal") else m.split("_")[-1].upper() + " belt")
    return nm, " / ".join(tl[:4]), True, types[:1]


mods, cur, req = {}, None, {}
for l in open(mods_p, encoding="utf-8"):
    m = re.match(r"^  (\w+)\{", l)
    if m:
        cur = m.group(1)
        continue
    m = re.search(r'reqModification:t="(\w+)"', l)
    if m and cur:
        req[cur] = m.group(1)
    m = re.search(r'additiveBulletMod:t="(\w+)"', l)
    if m and cur:
        mods[cur] = m.group(1)
found, guns = collections.defaultdict(list), {}
for sub in ("groundmodels_weapons", "navalmodels_weapons"):
    for fn in sorted(os.listdir(os.path.join(wdir, sub))):
        L = open(os.path.join(wdir, sub, fn), encoding="utf-8", errors="replace").read().split("\n")
        i, own, dflt = 0, {}, None
        while i < len(L):
            m = re.match(r"^(\w+)\{\s*$", L[i])
            if m:
                j = next(k for k in range(i + 1, len(L)) if L[k].rstrip() == "}")
                body = "\n".join(L[i + 1:j])
                if m.group(1) != "bullet":
                    found[m.group(1)].append((sub + "/" + fn, body))
                    lk = look(body, "    ", m.group(1))
                    if lk and m.group(1) in mods and not SKIP.search(m.group(1)):
                        own[m.group(1)] = list(lk[:2])
                elif not dflt:
                    lk = look("\n".join(L[i:j]), "  ", "")
                    dflt = list(lk[:2]) if lk else None
                i = j
            i += 1
        guns[fn[:-4].lower()] = {"own": own, "def": dflt}
shells, pack = {}, {}
for mod, blk in sorted(mods.items()):
    if blk not in found or mod != blk or SKIP.search(mod):
        continue
    seen = set()
    for text, _ in collections.Counter(t for _, t in found[blk]).most_common():
        lk = look(text, "    ", mod)
        if "bullet{" not in text or not lk or SKIP.search(text.split("bulletName")[1][:80] if "bulletName" in text else ""):
            continue
        if lk[:2] in seen:
            continue
        srcs = [f for f, t in found[blk] if t == text and not SKIP.search(f)]
        if not srcs:
            continue
        stem = srcs[0].split("/")[1][:-4]
        key = mod if not seen else mod + "@" + stem.lower()
        seen.add(lk[:2])
        cal = re.search(r"^    caliber:r=([\d.]+)", text, re.M)
        cal = round(float(cal.group(1)) * 1000) if cal else 0
        naval = srcs[0].startswith("naval")
        on = []
        for f in srcs:
            for v in VEH.get(f.split("/")[1][:-4].lower(), []):
                if v not in on:
                    on.append(v)
        h = hashlib.md5(text.encode()).hexdigest()[:12]
        pack[h] = text
        shells[key] = {"mod": mod, "src": srcs[0], "req": req.get(mod, ""), "h": h, "n": lk[0], "tl": lk[1],
                       "gun": EN.get("weapons/" + stem.lower(), re.sub(r"_(user_)?(cannon|machinegun)$", "", stem).replace("_", " ")),
                       "on": on[:6], "cal": cal, "cat": "naval" if naval else "belt" if lk[2] or cal < 30 else "gun",
                       "bt": lk[3][0] if lk[3] else ""}
json.dump({"shells": shells, "guns": guns}, open(os.path.join(out, "shells.json"), "w"), separators=(",", ":"))
open(os.path.join(out, "shells.pack"), "wb").write(zlib.compress(json.dumps(pack).encode(), 9))
print(len(shells), collections.Counter(s["cat"] for s in shells.values()), os.path.getsize(os.path.join(out, "shells.json")))
