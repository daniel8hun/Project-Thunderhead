"""Was the Customization > Tuning page (26 Nov: thermal sights + engine power) - removed the same day: Ask3lad's own
Options do both (Gun and Sight > Thermal Sight, Mobility > Engine Override). What's left: apply() takes our old
// NDX-tank lines back off Ask3lad's copy of your tank (skins.apply_all still calls it after each Apply)."""
import os

TANK = os.path.join("content", "pkg_local", "gameData", "units", "tankModels", "ask3lad_ground_player.blk")
MARK, WAS = "  // NDX-tank", "//NDX-tank-was "


def strip(text):
    """Our lines out, changed lines back."""
    out = []
    for line in text.split("\n"):
        if line.lstrip().startswith(WAS):
            out.append(line.lstrip()[len(WAS):])
        elif not line.endswith(MARK.strip()):
            out.append(line)
    return "\n".join(out)


def apply(wt, mw):
    """Clean up: our old tuning lines off your tank file. Returns True if it changed."""
    p = os.path.join(wt, TANK)
    if not os.path.isfile(p):
        return False
    with open(p, encoding="utf-8", errors="replace", newline="") as f:
        raw = f.read()
    new = strip(raw.replace("\r\n", "\n"))
    new = new.replace("\n", "\r\n") if "\r\n" in raw else new
    if new == raw:
        return False
    mw.write_atomic(p, new)
    return True
