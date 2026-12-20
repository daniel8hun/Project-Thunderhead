"""Customization > Crew voice (19 Dec 2026): the language your ground vehicle's crew speaks.

Ask3lad's copy of your tank is a vehicle the game doesn't know, so its crew speaks the game's default (British
English) whatever the vehicle is. One line in the tank file names the language instead:
specialSpeechLanguage:t = "Hebrew" - the game's own event tanks use the same line. Tested in game 19 Dec.
"Auto" takes the language of the country that operates the vehicle (crew_voice.json, from the game's vehicle list)."""
import json, os
import re
import tkinter as tk
from tkinter import ttk

HERE = os.path.dirname(os.path.abspath(__file__))
NONE = "(no override - the game's default crew)"
MARK = "  // NDX-voice"
# (name shown, the game's name for it, its voice file: sound\_crew_dialogs_ground_<this>.assets.bank)
LANGS = [("English (British)", "English", "en"), ("English (American)", "USA", "en_us"),
         ("English (Australian)", "Australian", "en_au"), ("English (South African)", "SouthAfrican", "en_za"),
         ("Russian", "Russian", "ru"), ("German", "German", "de"), ("French", "French", "fr"),
         ("Italian", "Italian", "it"), ("Japanese", "Japanese", "jp"), ("Chinese", "Chinese", "zh"),
         ("Swedish", "Swedish", "sv"), ("Hebrew", "Hebrew", "he"), ("Hungarian", "Hungarian", "hu"),
         ("Finnish", "Finnish", "fi"), ("Norwegian", "Norwegian", "nw"), ("Dutch", "Netherlands", "nl"),
         ("Polish", "Polish", "pl"), ("Czech", "Czech", "cz"), ("Serbian", "Serbian", "sr"),
         ("Greek", "Greek", "el"), ("Lithuanian", "Lithuania", "lt"), ("Turkish", "Turkish", "tr"),
         ("Spanish", "Spanish", "sp"), ("Spanish (Argentine)", "Argentine", "ar"), ("Portuguese", "Portuguese", "pt"),
         ("Hindi", "Hindi", "hi"), ("Thai", "Thailand", "th"), ("Indonesian", "Indonesian", "id"),
         ("Vietnamese", "Vietnamese", "vi"), ("Korean", "Korean", "ko")]
NAME = {key: label for label, key, _ in LANGS}
_table = []


def auto(vehicle):
    """The language of the vehicle's operator country (the game's name for it), None if the vehicle isn't listed."""
    if not _table:
        try:
            with open(os.path.join(HERE, "crew_voice.json"), encoding="utf-8") as f:
                _table.append(json.load(f))
        except (OSError, ValueError):
            _table.append({})
    return _table[0].get((vehicle or "").lower())


def installed(wt, key):
    """Is this language's ground crew on the disk? (the game downloads the other nations' crews on request)"""
    loc = {k: f for _, k, f in LANGS}.get(key)
    return bool(loc) and os.path.isfile(os.path.join(wt, "sound", "_crew_dialogs_ground_%s.assets.bank" % loc))


def language(mw, vehicle):
    """The language picked for this vehicle (the game's name), None for no override."""
    pick = mw.load_app_settings().get("crew_voice", {}).get(vehicle)
    return auto(vehicle) if pick == "auto" else pick if pick in NAME else None


# 20 Dec (Dani: "the 'x loaded' voiceline does not play when a missile is loaded"): the game picks the line by the
# shell's TYPE from a table of its own (sound_studio.blk, bulletTypeToEvent) and these types are not in it - so in
# OUR copies of the guns (ammo_swap.patch_tank, tank_weapons.weapon_ref) they get a type that is. Each pair is in
# the same hit-effect group of damagemodel.blk; what else differs by type there: the flying shell's 3D model, and
# the HUD icon (gui.blk). fix_on: Reset to stock switches it off for its own run.
FIX = {"atgm_tandem_tank": "atgm_tank",
       "sam_tank": "rocket_tank", "aam": "rocket_tank", "atgm_he_tank": "rocket_tank", "atgm_vt_fuze_tank": "rocket_tank",
       "he_frag_radio_fuse": "he_frag_dist_fuse",
       "apds_fs_tungsten_caliber_fins_tank": "apds_fs_long_tank",
       "sapcbc_tank": "apcbc_tank", "sap_tank": "apcbc_tank", "sap_hei_tank": "apcbc_tank",
       "sapbc_flat_nose_tank": "apcbc_tank",
       "heat_mp_vt_tank": "heat_fs_tank", "he_or_tank": "heat_fs_tank"}
fix_on = [True]


def silent(bullets):
    """The types of a shell's bullets (shell_edit.pack) the crew has no line for."""
    return sorted({v[-1].strip('"') for b in bullets for p, v in b.items()
                   if p.split("/")[-1] == "bulletType" and v[-1].strip('"') in FIX})


def fix_lines(name, bullets):
    """Lines for our copy of a gun that give one of its own shells a type the crew announces."""
    import shell_edit
    if not fix_on[0]:
        return []
    return shell_edit.change_lines(name, bullets, [
        [(p, "t", '"%s"' % FIX[v[-1].strip('"')], False) for p, v in b.items()
         if p.split("/")[-1] == "bulletType" and v[-1].strip('"') in FIX] for b in bullets])


def fix_text(body):
    """The same for a shell we write out in full (one from another gun)."""
    if not fix_on[0]:
        return body
    return re.sub(r'(bulletType:t\s*=\s*")([^"]+)"', lambda m: m.group(1) + FIX.get(m.group(2), m.group(2)) + '"', body)


def fixed(wt, mw):
    """What the page says: the main gun's own shells that got a line, and how many other weapons."""
    import ammo_swap, shell_edit
    try:
        raw, text = ammo_swap.read(os.path.join(wt, ammo_swap.TANK))
        lines = ammo_swap.strip(text).split("\n")
        wb, stem, _ = ammo_swap.main_gun(wt, lines)
        own = ammo_swap.data()["guns"].get(stem, {}).get("own", {}) if wb else {}
        names = [own[n][0] for n in own if silent(shell_edit.own(stem, n))]
        if wb and silent(shell_edit.own(stem, "")) and not names:
            names = ["its stock shell"]
        tw = __import__("tank_weapons")
        other = sum(1 for n, s in enumerate(tw.slots(lines)[1]) if n and silent(shell_edit.own(s[4][:-4], "")))
        return names, other
    except Exception:
        return [], 0


def set_voice(text, key):
    """Our line out; with a language: in again, above the vehicle's first own line (the game takes the first one)."""
    lines = [x for x in text.split("\n") if not x.endswith(MARK.strip())]
    if key:
        at = next((i for i, x in enumerate(lines) if x.strip() and not x.startswith("//")), len(lines))
        lines.insert(at, 'specialSpeechLanguage:t = "%s"%s' % (key, MARK))
    return "\n".join(lines)


def apply(wt, mw):
    """Put the picked crew language on your ground vehicle. Returns True if the file changed."""
    import skins
    return skins._patch_tank(wt, mw, lambda text, v: set_voice(text, language(mw, v)))


def build_section(page, wt, mw):
    """The page. -> (refresh, save): save only remembers the pick, the Customization page's Apply writes it."""
    import ui
    ui.hint(page, "The language your ground vehicle's crew speaks. Ask3lad's copy of your vehicle is unknown to the "
            "game, so its crew speaks British English whatever you drive. 'Auto' picks the language of the country "
            "that operates the vehicle (an Israeli tank speaks Hebrew, a Hungarian Leopard Hungarian). The game "
            "has no crew for every country: those vehicles speak the language of their tech tree."
            ).pack(anchor="w", pady=(0, 6))
    ui.section(page, "Crew voice (ground vehicle)", first=True)
    name, note = tk.StringVar(), tk.StringVar()
    cb = ttk.Combobox(ui.row(page, "Ground", var=name), state="readonly", width=48); cb.pack()
    cb.vehicle, cb.keys = None, {}
    ttk.Label(page, textvariable=note, justify="left", wraplength=900, foreground="#f0a030").pack(anchor="w", pady=(6, 0))
    ttk.Label(page, justify="left", wraplength=900, foreground="#8d9099", text=(
        "Only the crew of your own vehicle changes. If a language stays silent or British, the game hasn't downloaded "
        "that crew yet: in the game set Options > Sound > Crew language to 'Crew country' once and accept the "
        "download.")).pack(anchor="w", pady=(6, 0))

    # 20 Dec: the "... loaded" line the game leaves out for some shell types - always on, see FIX
    ui.section(page, "Loading announcements")
    said = tk.StringVar()
    ttk.Label(page, textvariable=said, justify="left", wraplength=900).pack(anchor="w")
    ttk.Label(page, justify="left", wraplength=900, foreground="#8d9099", text=(
        "The game has no \"loaded\" line for some kinds of shell (tandem and anti-air missiles, proximity HE, some "
        "APFSDS, semi-armour-piercing, multi-purpose HEAT). Apply gives those the line of their plain kind (missile, "
        "high explosive, sabot, AP, HEAT); they fly and hit as before. In the game their icon is the plain kind's. "
        "Machine guns and autocannons announce nothing in the game.")).pack(anchor="w", pady=(6, 0))

    def show(*_):
        key = cb.keys.get(cb.get())
        key = auto(cb.vehicle) if key == "auto" else key
        note.set("" if not key or installed(wt.get(), key) else
                 "The %s crew isn't in your game folder yet - the game has to download it first (see below)." % NAME[key])
    cb.bind("<<ComboboxSelected>>", show)

    def refresh():
        import skins
        v = mw.player_vehicle(wt.get(), skins.GROUND)
        found = v != skins.GROUND
        name.set(skins.nice(v) if found else "(not set in Ask3lad's app)")
        cb.vehicle = v if found else None
        a = auto(v) if found else None
        first = [("Auto: %s (the vehicle's country)" % NAME[a], "auto")] if a in NAME else []
        cb.keys = dict(first + [(label, key) for label, key, _ in LANGS])
        cb["values"] = [NONE] + list(cb.keys)
        pick = mw.load_app_settings().get("crew_voice", {}).get(v) if found else None
        cb.set(next((label for label, key in cb.keys.items() if key == pick), NONE))
        show()
        names, other = fixed(wt.get(), mw) if found else ([], 0)
        said.set("Nothing to fix on this vehicle: the crew announces all its shells." if not names and not other else
                 "Fixed on Apply: " + ", ".join(names[:8] + (["%d more" % (len(names) - 8)] if len(names) > 8 else []) +
                                                (["%d other weapon(s)" % other] if other else [])) + ".")

    def save():
        if not cb.vehicle:
            return
        picks = mw.load_app_settings().get("crew_voice", {})
        picks.pop(cb.vehicle, None)
        if cb.get() in cb.keys:
            picks[cb.vehicle] = cb.keys[cb.get()]
        mw.save_app_settings(crew_voice=picks)
    return refresh, save
