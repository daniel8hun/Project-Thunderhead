"""Tidy leftovers (8 Dec 2026): moves Map Writer side files that nothing uses any more out of the game folder.
Only looks inside our own folders (Weapons\\ndx_*, sensors\\ndx_tuning, sensors\\ndx_ground). A file stays if any file in pkg_local
or UserMissions names it, directly or through another file that stays. Nothing is deleted: files are moved to
"Tidy backup\\<date time>\\" next to the Map Writer, in the same folder layout, so copying that folder's contents
back into the War Thunder folder undoes it. Press Apply in the Map Writer afterwards and it rebuilds what it needs."""
import os, re, shutil, sys, time

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # the Map Writer folder
GUESSES = [r"D:\SteamLibrary\steamapps\common\War Thunder", r"C:\Program Files (x86)\Steam\steamapps\common\War Thunder",
           os.path.expandvars(r"%LOCALAPPDATA%\WarThunder")]
GUESSES += [d + r":\SteamLibrary\steamapps\common\War Thunder" for d in "CEFG"] + [d + r":\Games\War Thunder" for d in "CDEF"]
OURS = [("Weapons", "ndx_tuning"), ("Weapons", "ndx_support"), ("Weapons", "ndx_tankweapons"), ("Weapons", "ndx_belts"),
        ("Weapons", "ndx_test"), ("sensors", "ndx_tuning"), ("sensors", "ndx_ground")]
MUST = [("units", "tankModels", "ask3lad_ground_player.blk"), ("flightModels", "ask3lad_ground_support.blk")]


def text(p):
    try:
        return open(p, encoding="utf-8", errors="replace").read().replace("\\", "/").lower()
    except OSError:
        return None


def main():
    wt = sys.argv[1] if len(sys.argv) > 1 else next((d for d in GUESSES if os.path.isdir(os.path.join(d, "UserMissions"))), "")
    gd = os.path.join(wt, "content", "pkg_local", "gameData")
    if not os.path.isdir(gd):
        return print("War Thunder folder not found. Drag it onto the .bat, or run: tidy_leftovers.py \"<War Thunder folder>\"")
    print("War Thunder folder:", wt)
    for m in MUST:  # Ask3lad's files must be there and readable, or a half-written file could hide what's in use
        if text(os.path.join(gd, *m)) is None:
            return print("Stopped: %s is missing or locked. Close Ask3lad's app / the game and try again." % "\\".join(m))
    ours, roots = {}, []
    for top, sub in OURS:
        d = os.path.join(gd, top, sub)
        if os.path.isdir(d):
            for f in os.listdir(d):
                if os.path.isfile(os.path.join(d, f)):
                    ours[os.path.join(d, f)] = (sub + "/" + f).lower()
    for base in (os.path.join(wt, "content", "pkg_local"), os.path.join(wt, "UserMissions")):
        for r, _, fs in os.walk(base):
            for f in fs:
                p = os.path.join(r, f)
                if p not in ours and f.lower().endswith((".blk", ".txt", ".json")):
                    roots.append(text(p) or "")
    seen = "\n".join(roots)
    keep, grew = set(), True
    while grew:  # a kept file can name another one of ours (wrapper -> tuned weapon)
        grew = False
        for p, key in ours.items():
            if p not in keep and key in seen:
                keep.add(p)
                seen += "\n" + (text(p) or key)  # unreadable: keep it and stop there
                grew = True
    move = sorted(p for p in ours if p not in keep)
    print("Our files: %d, in use: %d, unused: %d" % (len(ours), len(keep), len(move)))
    if not move:
        return print("Nothing to tidy.")
    for p in move:
        print("  ", os.path.relpath(p, gd))
    if input("\nMove these %d files to the Tidy backup folder? (y/n) " % len(move)).strip().lower() != "y":
        return print("Nothing moved.")
    dst = os.path.join(HERE, "Tidy backup", time.strftime("%Y-%m-%d %H%M%S"))
    n = 0
    for p in move:
        rel = os.path.relpath(p, wt)
        assert rel.lower().startswith(os.path.join("content", "pkg_local", "gamedata").lower()) and \
            os.path.basename(os.path.dirname(p)).lower().startswith("ndx_"), p  # never anything outside our folders
        os.makedirs(os.path.dirname(os.path.join(dst, rel)), exist_ok=True)
        shutil.move(p, os.path.join(dst, rel))
        n += 1
    print("Moved %d files to:\n  %s\nTo undo, copy what's inside that folder back into the War Thunder folder." % (n, dst))


if __name__ == "__main__":
    main()
