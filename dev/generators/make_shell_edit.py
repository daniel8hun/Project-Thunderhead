"""data/shell_edit.pack: the changeable values of every ground gun's own shells, for the Ammo page's custom values
(15 Dec 2026).
argv: the unpacked gamedata/weapons folder, the tool's data folder.
Per gun file: {shell name ("" = the stock shell): [bullet {path: [type, value]}]}; "_types" = every explosive name."""
import json, os, re, sys, zlib
wdir, data = sys.argv[1:3]
sys.path.insert(0, data)
import shell_edit

out, types = {}, set()
folder = os.path.join(wdir, "groundmodels_weapons")
for fn in sorted(os.listdir(folder)):
    L = open(os.path.join(folder, fn), encoding="utf-8", errors="replace").read().replace("\r\n", "\n").split("\n")
    shells, stock, i = {}, [], 0
    while i < len(L):
        m = re.match(r"^(\w+)\{\s*$", L[i])
        if m:
            j = next(k for k in range(i + 1, len(L)) if L[k].rstrip() == "}")
            found = shell_edit.slim(shell_edit.parse("\n".join(L[i:j + 1])))
            if m.group(1) == "bullet":
                stock += found
            elif found:
                shells[m.group(1)] = found
            i = j
        i += 1
    if stock:
        shells[""] = stock
    if shells:
        out[fn[:-4].lower()] = shells
    for bl in shells.values():
        for b in bl:
            types |= {v[1].strip('"') for p, v in b.items() if p.endswith("explosiveType")}
out["_types"] = sorted(types)
raw = json.dumps(out, separators=(",", ":")).encode()
with open(os.path.join(data, "shell_edit.pack"), "wb") as f:
    f.write(zlib.compress(raw, 9))
print("%d guns, %d shells, %d explosive types, %d KB" % (len(out) - 1, sum(len(v) for k, v in out.items() if k != "_types"),
                                                        len(types), os.path.getsize(os.path.join(data, "shell_edit.pack")) // 1024))
