"""Plain-language help for the Support Aircraft tab: what each weapon type and guidance means, and how to use
it in game, and whether a plane can aim it. support_loadout.py shows it (the "?" badges, "How to use" steps and
"On your planes"). Designation data: designation.json (dev/generators/make_designation.py)."""
import json, os, re

# weapon type (the list's Type column) -> what it is
TYPE = {
    "Air-to-Air Missile": "A guided missile for shooting down planes and helicopters.",
    "Air-to-Ground Missile": "A guided missile for vehicles and buildings on the ground.",
    "Anti-Ship Missile": "A heavy, long-range missile that skims the sea and finds ships with its own radar. "
                         "It won't lock tanks or other land targets - it's for naval maps.",
    "Anti-Radiation Missile": "Hunts radars: it homes on the radar of anti-air vehicles (Gepard, Tunguska, "
                              "ZSU-23-4...), SAM sites and ships. Great for knocking out radar anti-air.",
    "Bomb": "An unguided free-fall bomb.",
    "Guided Bomb": "A bomb with a seeker and steering fins: it glides to the target after release.",
    "Nuclear Bomb": "A tactical nuclear bomb. Wipes out everything in a huge radius - friendly units and you "
                    "too, if you're close.",
    "Rockets": "Unguided rockets fired straight ahead, usually in salvos. Fast, short range.",
    "Torpedo": "An air-dropped torpedo against ships.",
    "Gun Pod": "An extra cannon or machine gun under the wing.",
    "Fuel Tank": "Extra fuel: longer flight time, more weight.",
    "Targeting Pod": "A stabilised zoom camera with a laser: find, lock and laser-mark targets.",
    "Booster": "Rocket boosters for extra thrust at take-off.",
    "Ground SAM": "A ground vehicle's surface-to-air missile fitted to your plane (Ask3lad's trick). It's "
                  "fired like an air-to-air missile.",
}

# guidance -> (short, full name, what it means)
GUIDANCE = {
    "ir": ("IR", "Infrared",
           "Homes on heat. Air-to-air: locks the engine heat of planes - flares can fool it. Air-to-ground: an "
           "imaging-infrared camera that locks the heat picture of a vehicle, day or night."),
    "tv": ("TV", "TV camera",
           "A daylight camera in the nose. You lock the target through it before launch and it flies to what "
           "it saw. Needs daylight and a clear view - poor at night and in fog."),
    "salh": ("SALH", "Semi-active laser homing",
             "Homes on a laser spot. You keep the laser on the target from your targeting camera until "
             "impact. The laser goes off, the weapon misses."),
    "saclos": ("SACLOS", "Semi-automatic command to line of sight",
               "You fly it: the missile goes wherever your crosshair points. Keep the crosshair on the target "
               "until it hits."),
    "arh": ("ARH", "Active radar homing",
            "Has its own radar in the nose. It flies the first part on its own navigation, then switches its "
            "radar on and finds the target by itself - fire and forget."),
    "sarh": ("SARH", "Semi-active radar homing",
             "Homes on the reflections of YOUR radar. Your radar must keep the target locked the whole flight, "
             "or the missile goes dumb."),
    "prh": ("PRH", "Passive radar homing",
            "Listens for enemy radar and flies down its beam. Only finds targets whose radar is switched on."),
    "gnss": ("GNSS", "Satellite (GPS) guidance",
             "Flies to fixed coordinates you mark before release. Precise on things that stand still; anything "
             "that moves after you mark it is missed."),
}

# hover-card / panel facts (label in support_loadout.facts) -> what it means
FACT = {
    "Guidance": "How the weapon finds its target - hover the guidance badge above for the details.",
    "Aspect": "All aspect: the seeker can lock a plane from any angle, head-on too - not only from behind "
              "where the engine is hottest.",
    "IRCCM": "Infrared counter-countermeasures: the seeker tells flares from the target, so flares work "
             "much less against it.",
    "Lock range": "The farthest the seeker can lock a target before launch (in the best case).",
    "Lock rear": "Lock range from behind the target, with its hot exhaust in view.",
    "Lock all aspect": "Lock range from the front or the side.",
    "Max speed": "Top speed. Faster = less time for the target to react.",
    "Launch range": "The farthest it can fly. The range it actually hits from is shorter, most of all "
                    "against moving or fleeing targets.",
    "Max G": "How hard it can turn. A target that turns harder than this can dodge it.",
    "Guidance time": "How long it keeps steering after launch. After that it flies on blindly.",
    "Proximity fuse": "It goes off when it passes this close to the target - no direct hit needed.",
    "Datalink": "Gets updates from your plane after launch: target position for radar missiles, or you "
                "steer it through its camera (TV/IR weapons).",
    "Midcourse": "Flies the first part on its own navigation towards where the target is, then the "
                 "seeker takes over.",
    "Seeker bands": "The radar frequency bands the seeker hears. It only finds radars working in these.",
    "Mass (each)": "Weight of one weapon.",
    "Caliber": "Body diameter.",
    "Explosive": "Type of explosive filler.",
    "Explosive mass": "Weight of the explosive filler.",
    "TNT equivalent": "The blast power, as kilograms of TNT. The higher, the bigger the boom.",
    "On the pylon": "How many hang on this station.",
    "Loaded mass": "Total weight on the station.",
}

CAM = "Open the targeting camera (the Loadout Fixer adds one if the plane has none)."
HOW = {
    # air-to-air
    ("aam", "ir"): ["Select the missile and point the nose at the target until the seeker tone turns into the "
                    "lock growl.",
                    "Fire. It's fire and forget - you can turn away right after.",
                    "Best from behind, close, and not towards the sun. Flares can pull it off."],
    ("aam", "sarh"): ["Lock the target with your radar.",
                      "Fire inside the launch range.",
                      "Keep the target locked and in front of you until impact - lose the lock and it goes dumb.",
                      "Chaff and targets flying sideways to you (notching) can break it."],
    ("aam", "arh"): ["Lock the target with your radar and fire.",
                     "Keep the lock for the first part if you can: it gets updates until its own radar is close "
                     "enough to take over.",
                     "Once its radar is on, it's fire and forget. Chaff and notching can still break it."],
    ("aam", "saclos"): ["Put the crosshair on the target and fire.",
                        "Keep the crosshair on the target until it hits - the missile follows your aim."],
    # air-to-ground
    ("agm", "ir"): [CAM, "Put the crosshair on a vehicle and lock it - the seeker locks the vehicle itself.",
                    "Fire. Fire and forget: you can turn away right after.",
                    "Works at night too. It needs a vehicle to lock, not empty ground."],
    ("agm", "tv"): [CAM, "Lock the target in the camera.", "Fire. Fire and forget: it flies to what it locked.",
                    "Needs daylight and a clear view."],
    ("agm", "salh"): [CAM, "Lock the target (or a point) and fire.",
                      "Keep the target locked in the camera until impact. If the camera hits its turn limit or "
                      "the lock drops, the missile misses.",
                      "Circle around the target instead of flying away from it."],
    ("agm", "saclos"): ["Open the targeting camera or sight.",
                        "Fire, then keep the crosshair on the target until impact - the missile flies where "
                        "you aim.",
                        "Keep facing the target: these are slow, so start from long range."],
    ("agm", "arh"): ["Only for ships (naval maps) - it ignores anything smaller than a ship, tanks included.",
                     "Give it the target before launch: lock the ship with your radar in sea-search mode, or mark "
                     "it with the point-of-interest marker. 'On your planes' below says which your plane can do.",
                     "Launch from long range: it flies there on its own navigation, skims the sea and switches its "
                     "radar on near the target - fire and forget."],
    ("agm", "prh"): ["Needs an enemy radar that's switched on: radar anti-air (Gepard, Tunguska, ZSU-23-4...), "
                     "SAM sites, ships.",
                     "Point the nose roughly at the radar until the seeker locks it, then fire.",
                     "It homes on the radar beam. If the enemy switches the radar off early, it can miss."],
    ("agm", "gnss"): [CAM, "Lock the target point and launch inside the range.",
                      "Fire and forget: it flies to the marked spot. Moving targets will be missed."],
    # guided bombs
    ("bomb", "salh"): [CAM, "Lock the target and release inside the range - higher and faster = farther glide.",
                       "Keep the target locked in the camera until impact."],
    ("bomb", "tv"): [CAM, "Lock the target before release.",
                     "Release: fire and forget, it glides to what it locked. Higher and faster = farther.",
                     "Needs daylight and a clear view."],
    ("bomb", "ir"): [CAM, "Lock the target before release.",
                     "Release: fire and forget, it glides to what it locked. Higher and faster = farther."],
    ("bomb", "gnss"): [CAM, "Lock the target point, then release inside the range - higher and faster = "
                            "farther glide.",
                       "Fire and forget: it flies to the marked spot. Moving targets will be missed."],
    # unguided and the rest (by type)
    "Bomb": ["Simply drop it on the target: line up the bomb sight (or dive at the target) and release.",
             "Release high enough not to fly through your own blast."],
    "Guided Bomb": [CAM, "Lock the target, then release inside the range - higher and faster = farther glide."],
    "Nuclear Bomb": ["Drop it from high up, then fly away at full speed.",
                     "Everything near the blast is destroyed, friendly units included."],
    "Rockets": ["Point the nose at the target and fire - aim with the gun / rocket sight.",
                "Fire in a shallow dive from 1-2 km: they spread out at longer range."],
    "Torpedo": ["Only for ships, over water.",
                "Fly low and slow, aim ahead of the ship and drop - too high or too fast and it breaks up on "
                "the water.",
                "It runs straight on from where it lands."],
    "Gun Pod": ["Fires with your guns (or the additional-guns key, depending on the pod) - aim with the gun "
                "sight.", "Extra firepower for strafing runs; ammo is limited."],
    "Fuel Tank": ["Nothing to do - it's extra fuel. Leave it off if you don't need the range."],
    "Targeting Pod": ["Open the targeting camera to use it: zoom in, lock vehicles or points, and laser-mark "
                      "targets for laser-guided weapons."],
    "Booster": ["Extra thrust for take-off - nothing to aim."],
}
ROLE = {"Air-to-Air Missile": "aam", "Ground SAM": "aam", "Air-to-Ground Missile": "agm", "Anti-Ship Missile": "agm",
        "Anti-Radiation Missile": "agm", "Guided Bomb": "bomb", "Bomb": "bomb"}


def how_to(kind, stats):
    """The "How to use" steps for a weapon of this type (list Type column) with these stats."""
    g = stats.get("guidance")
    steps = list(HOW.get((ROLE.get(kind), g)) or HOW.get(kind) or
                 ["Fire it at the target - no special steps known for this one."])
    if stats.get("datalink") and g in ("tv", "ir"):
        steps.append("Datalink: after launch you can switch to its camera and steer it onto the target (Kh-59s "
                     "need the APK-9 pod - the Loadout Fixer adds it).")
    return steps


# --- can this plane aim it? ---------------------------------------------------------------------------------
# A guided weapon lists the ways a plane may hand it a target ("designation sources"); any one is enough.
SRC = {"radar": "radar lock", "radarSs": "radar in a surface-target mode", "ins": "point-of-interest marker",
       "camera": "targeting camera", "helmet": "helmet sight", "esm": "ESM radar receiver",
       "sensor": "radar or IRST lock", "crosshair": "gunsight", "shellFpv": "missile's own camera"}
ON_PLANES = ("Guided weapons need your plane to hand them a target before launch: a radar lock, the targeting "
             "camera, a point-of-interest marker, the helmet sight... Each weapon accepts only some of these. "
             "This checks the planes picked in Ask3lad's app right now.\n\n"
             "Surface-target mode: the radar mode that locks ground or sea targets - GTM (ground target mode) "
             "or SEA. The names in brackets are that plane's own radar modes, as the game lists them.\n\n"
             "Point-of-interest marker: a spot you mark for the plane's navigation system; weapons that take it "
             "fly there and search with their own seeker. How you mark it depends on the plane (radar, "
             "targeting pod or helmet).")
_DES = {}


def des():
    if not _DES:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "designation.json")) as f:
                _DES.update(json.load(f))
        except (OSError, ValueError):
            _DES.update(version="", weapons={}, sensors={})
    return _DES


def plane_caps(text):
    """{designation source: detail} a plane's file (Ask3lad's copy) offers; detail names the radar modes that
    give it, e.g. {"radarSs": "CAPTOR-E: GTM standby / TWS GTM search"}. The targeting camera always counts:
    the weapon's own seeker view, or the camera the Loadout Fixer adds."""
    text = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("//"))
    caps = {"camera": "", "crosshair": "", "shellFpv": ""}
    flags = re.findall(r"^\s*(havePointOfInterestDesignator|hasHelmetDesignator)\s*:\s*b\s*=\s*(?:yes|true)", text, re.M | re.I)
    for f in flags:
        caps["ins" if f.lower().startswith("havepoint") else "helmet"] = ""
    gives = {"radar": ("radar", "sensor"), "radarSs": ("radarSs",), "sensor": ("sensor",), "esm": ("esm",),
             "irst": ("sensor",), "tracker": ("sensor",)}
    # 15 Dec: also a file in a subfolder - Support Tuning's tuned radar is gameData/sensors/ndx_tuning/<name>.blk,
    # which was missed, so a tuned MiG-29 "had no radar" (Dani)
    for s in re.findall(r"gamedata/sensors/(?:[^\"/]+/)*([^\"/]+?)\.blk", text, re.I):
        d = des()["sensors"].get(s.lower()) or {}
        for t in d.get("t", []):
            for src in gives.get(t, ()):
                caps.setdefault(src, "")
        if "radar" in d.get("t", []):
            caps["radar name"] = d.get("n", s)  # for the texts below
        for src, modes in d.get("m", {}).items():
            if src != "radar":  # the plain radar lock needs no mode names
                caps[src] = "%s: %s" % (d.get("n", s), " / ".join(modes))
    return caps


def on_plane(caps, blk, stats):
    """(True / False / None = nothing needed, text): can a plane with these caps aim this weapon?"""
    d = des()["weapons"].get(blk.lower())
    g, radar = stats.get("guidance"), "radar" in caps  # caps: plane_caps()
    name = " (%s)" % caps["radar name"] if caps.get("radar name") else ""
    fit = (" To use it, give the plane a radar first: Support Tuning > Sensors > Radar Override for the support "
           "aircraft, the radar option in Ask3lad's app for the test-drive aircraft.")
    if not d and g == "sarh":  # radar air-to-air missiles list no sources: they need the plane's radar
        return radar, ("Yes - lock the target with this plane's radar%s and keep it locked until the hit: the missile "
                       "homes on your radar's reflections." % name if radar else
                       "No - this plane has no radar. The missile has no seeker of its own that finds a target; it only "
                       "follows the reflections of your radar, so without one it flies straight." + fit)
    if not d and g == "arh" and stats.get("kind") == "missile":
        return radar, ("Yes - lock the target with this plane's radar%s and fire. The missile's own radar takes over "
                       "near the target." % name if radar else
                       "Not reliably - this plane has no radar, so the missile gets no target before launch. Fired "
                       "without a lock it flies straight ahead and only hits what happens to cross its own small "
                       "radar's view." + fit)
    if not d:
        return None, "Nothing special needed."
    if g == "ir" and d.get("air"):  # heat-seekers lock by themselves (A-4s carry Sidewinders)
        return True, "Yes - its seeker locks by itself."
    if d["src"] == ["esm"]:  # anti-radar seekers find radars by themselves (A-6E, Jaguar A carry them without ESM)
        return True, "Yes - its own seeker finds the radar."
    use = [s for s in d["src"] if s in caps]
    big = " It only locks targets bigger than %g m (ships)." % d["minSize"] if d.get("minSize", 0) >= 10 else ""
    if use:
        how = " or ".join(SRC.get(s, s) + (" (%s)" % caps[s] if caps.get(s) else "") for s in use)
        return True, "Yes - aim it with the %s.%s" % (how, big)
    return False, ("No - it has to be given its target with a %s before launch, and this plane has none of that, so "
                   "the weapon would leave the rail unguided." % " or ".join(SRC.get(s, s) for s in d["src"]))
