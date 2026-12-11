ASK3LAD LOADOUT FIXER  (test release)
=====================================

What it does
------------
Ask3lad's Weapon Override hangs any weapon on any aircraft, but guided weapons also need
equipment on the AIRCRAFT: a targeting camera, a laser designator, a working targeting pod,
a datalink pod. Without it they hang there and refuse to lock or fire. This tool adds that
equipment to the aircraft file Ask3lad's app writes, right after every Apply in his app.

  Laser designator ....... Hellfire, Kh-38ML, laser-guided bombs (helis lase from the gunner turret)
  Targeting camera ....... camera-aimed weapons (Kh-38MT, Kh-59M, UMPK, Mavericks...) and
                           Ask3lad's "Fire and Forget" copies, which are camera-aimed too
  Targeting pod fix ...... an injected Damocles / Litening / T-220... becomes a real pod
  APK-9 datalink ......... added next to any Kh-59, for steering it from the missile's camera
  Weapon camera views ..... TV/IR weapons (Kh-59M, Kh-38MT, Kh-29T, Mavericks, KAB-500Kr, GBU-8...)
                           only fire when the aircraft has a camera view with their exact name
                           (e.g. "KH-59"). These are copied from an aircraft that carries the
                           weapon natively. The list is in views.json - keep it next to the app.

  Real weapon names ...... the HUD shows "Kh-38ML" instead of "weapons/ask3lad_light_0/short".
                           The game names weapons by file name, so the fixer puts a copy of each
                           of Ask3lad's Weightless files (same content) under the weapon's real
                           name in content\pkg_local\gameData\Weapons\loadout_fixer.

Each part is only added when a weapon on the aircraft needs it (read from the game files and from
Ask3lad's copies): a guns-only or bombs-only aircraft gets nothing, a Hellfire gets the laser, a Kh-59M
gets the camera and its "KH-59" view. The log says what was skipped and why.

Older aircraft (B-29, Tu-95, most WW2 planes and early jets) list their weapons differently from
modern ones; the fixer handles both (TV missiles confirmed on the P-51).

Aircraft whose 3D model has no camera mount (P-51 and most others without a native camera/pod):
the game would put an added camera at the pilot's eye. The fixer hangs it on a pylon the aircraft
hides when empty instead (the log names it), 3 m out along the look direction. Confirmed on the
P-51H: clean view, LASER, AGM-65E2 lock and hit. Older aircraft get their injected weapons in
Ask3lad's preset file (weaponPresets\ask3lad_air_custom.blk); the fixer reads and patches that too
(confirmed on the Bf 109 F-4: camera on pylon_bomb1, MSL READY). Aircraft with no hidden pylon at
all (mostly WW2 types like the A-20G or A6M) get the log line "no safe point" - their camera view
stays inside the aircraft, but laser weapons still fire from third person. The full list (689,
by nation) is in "No camera mount - aircraft.txt". A Maverick only launches at a target ahead of the
nose - if it says OUTSIDE THE LAUNCH ZONE, point the nose down at the target.

AIM-120D and other radar missiles need a radar: use the Radar option in Ask3lad's app.

How to use
----------
1. Start it: "Start Loadout Fixer.bat" (or build the EXE with "Build EXE.bat").
2. Leave "Re-apply automatically" ticked and keep the window open.
3. Set up your loadout in Ask3lad's app and press Apply. The fixer adds its parts within a
   couple of seconds - the log says exactly what it added.
4. Start a NEW test drive (a mission already running keeps the old aircraft).

Safe by design
--------------
* Every line it adds ends with "// LoadoutFixer". "Remove my changes" deletes exactly those
  lines; the file is then byte-for-byte what Ask3lad's app wrote. His Restore still works.
* Before writing it checks your current game (aces.vromfs.bin) for every file it points to.
  If a game update renamed or removed one, that part is skipped and the log says so.
  If Ask3lad's app changes its file layout, it writes nothing and tells you.
* A copy of his file is saved in "backups" before each change (last 10 kept).
* It only touches content\pkg_local\gameData\flightModels\ask3lad_air_player.blk and its own
  folder content\pkg_local\gameData\Weapons\loadout_fixer (emptied by "Remove my changes").
