"""data\\ammo_role.json: what the game's own shell card says about a shell's role ("Recommended - most effective
anti-tank shell available", "Anti-tank - inferior to ...", "Special", "Anti-infantry" ...), for shell_card.role().

  make_ammo_role.py <aces\\config\\ammo_role.blk> <lang\\units_weaponry.csv> <data\\ammo_role.json>

ammo_role.blk (aces.vromfs.bin): per vehicle, per gun file, per shell "rank, flags" (rank 1 = the best anti-tank
shell, flag 1 = special). The rule that turns it into words is the game's gui\\scripts\\weaponry\\ammoRoleTooltip.nut
(gui.vromfs.bin), the words are lang\\menu.csv "weaponry/ammoRole/..." - both copied into shell_card.py by hand.
units_weaponry.csv gives a bullet type's names ("ap_tank": "AP", "Armor-piercing shell")."""
import csv, json, re, sys


def main(blk, lang, out):
    roles, veh, gun = {}, None, None
    for line in open(blk, encoding="utf-8", errors="replace"):
        s = line.strip()
        m = re.match(r"([\w\-]+)\{$", s)
        if m:
            if veh is None:
                veh = m.group(1)
            else:
                gun = m.group(1).lower()
        elif s == "}":
            veh, gun = (veh, None) if gun else (None, None)
        elif gun:
            m = re.match(r"([\w\-]+):ip2=(-?\d+), *(-?\d+)$", s)
            if m:
                roles.setdefault(veh, {}).setdefault(gun, {})[m.group(1).lower()] = [int(m.group(2)), int(m.group(3))]
    names = {}
    with open(lang, encoding="utf-8", errors="replace", newline="") as f:
        for row in csv.reader(f, delimiter=";"):
            if len(row) > 1 and row[0].endswith(("/name", "/name/short")):
                names[row[0]] = row[1]
    types = {k[:-5]: [names[k + "/short"], v] for k, v in names.items() if k.endswith("/name") and k + "/short" in names}
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"roles": roles, "types": types}, f, separators=(",", ":"), sort_keys=True)
    print("%d vehicles, %d guns, %d shells with a rank; %d bullet types named" % (
        len(roles), sum(len(v) for v in roles.values()), sum(len(g) for v in roles.values() for g in v.values()), len(types)))


if __name__ == "__main__":
    main(*sys.argv[1:4])
