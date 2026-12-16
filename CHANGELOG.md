# Changelog

## v0.2.1-alpha

Tested with War Thunder 2.63 ("Spectre 35") and Ask3lad Test Drive 3.0. Build it the same way as before: get
the files, then run `Build EXE.bat`.

**After a game update, create your battles again.** A saved battle keeps the routes and vehicle data of the
day it was made.

**New**

- **Data for War Thunder 2.63 "Spectre 35"**: the new aircraft, tanks, radars, weapons, shells and camos are in
  the tool's lists. Driving a new vehicle yourself still needs it in Ask3lad Test Drive.
- **New maps**: Christmas Cologne (ground) and Northern Islands (air). American Desert follows the game's
  rework of that map.
- **Ground Battle: AI tanks keep out of the water.**
  - Replacement tanks, and tanks put back after getting stuck, drive in over the roads instead of straight
    from their base.
  - In point capture, tanks moving between two points with water in between go round it. The orders at the
    points are given tank by tank, once a tank has arrived.
  - Deathmatch's late hunt and capture's sweep only send a tank where it gets without crossing water.
  - Water is now also read from the map's height data. Lakes, rivers and harbours the map picture did not
    show clearly (on about 15 maps) are known now.
  - Routes no longer wade through a pond or a river to save a detour.

**Fixed**

- Carentan: the eastern half of the map was read with wrong ground heights.
- The Python 3 and Python 4 missiles, whose files the game renamed.
- The tool kept reading the database in Ask3lad's install folder after his app had downloaded a newer one
  with its own update. It now reads the newest one, the same one his app uses.

**Good to know**

- **Creating a battle takes a while**, depending on the mode and the map: usually 5 to 15 seconds, longer on
  maps with a lot of water to route around (Eastern Europe: up to two minutes). The circle on the preview turns
  while it works. Battle files are also about a third bigger than before.
- **Vehicles with no clear service year.** Historical matching needs a year for every vehicle. Where no service
  year could be found, the vehicle is ranked by the equipment it carries, and a battle built around it says so:
  "T-80BV-RM (2023, based on its equipment)". In this release that applies to the T-80BV-RM and the MR-VP. A few
  other new vehicles have an estimated year (prototypes and upgrades without a firm date); the lists in
  `dev\generators` name them.

**Known issues**

- American Desert has lakes above the map's water level; the tool does not see all of them as water yet.
- Creating a ground battle on Eastern Europe or Port Novorossiysk is slow.

## v0.2.0-alpha

Tested with War Thunder 2.61 and Ask3lad Test Drive 3.0. Build it the same way as before: get the files,
then run `Build EXE.bat`.

**New**

- **Program log**: the tool now writes `app log.txt` next to itself: every start (version, Python, game
  folder), every mission it creates and every error with its details. Attach it to bug reports.
- **New-version notice**: when a newer release is out, the tool asks once whether to open the download page.
- **Ground Battle**
  - AI tanks plan their routes on the game's own navigation mesh and around buildings, walls and trees.
  - Wheeled vehicles scout on rounds of their own instead of circling a point (**Wheeled scouts**).
  - First routes and scouting rounds keep off water where a dry way exists.
  - **Realistic repair**: the repair key takes 7 seconds instead of working at once.
  - A larger preview with zoom, a pop-out window and chokepoint markers.
  - A spinning circle on the preview while the battle is created, so the window no longer looks frozen.
- **Air Battle**: an optional repair key, and the same circle while the battle is created.
- **Customization > Ammo**
  - **Custom values**: change a shell's own numbers, such as penetration, muzzle velocity, mass, calibre,
    explosive filler and type, fuze delay, drag and range, and a gun-launched missile's motor and flight time.
  - **Add an explosive filler and fuze** to a shell that never had one.
  - **Other weapons**: choose the kind of ammo a machine gun or a swapped-in weapon carries.
- **Radar tuning in real values**: detection range in km, angles in degrees and scan time in seconds, for
  ground radars and for the support aircraft.
- **Support Tuning**: **Fuel Load** for the support aircraft.

**Fixed**

- The support aircraft page said "no radar" for an aircraft whose radar had been tuned; its weapon notes
  now also say why a weapon will or will not work.
- The ticket bar overlay kept draining while the game was paused.
- Ammo page: values typed without pressing Enter were lost on Apply, and the selected slot jumped back to
  slot 1.

**Known issues**

- In point capture, AI tanks can still drive through water on some maps (Poland, for example).
- Creating a ground battle on Port Novorossiysk takes close to a minute.

## v0.1.0-alpha

First public release. Tested with War Thunder 2.61 and Ask3lad Test Drive 3.0.

- **Map Writer**: Ground, Air and Naval test drives on any of 166 maps, with spawn placement on the
  minimap, time of day, weather and respawns.
- **Ground Battle**: AI teams, team deathmatch or point capture, close air support, SPAA and SAM sites,
  matchmaking by role, battle rating or history.
- **Air Battle**: 1 to 32 aircraft per side, matched to your aircraft's era, optional bombers,
  attackers and ground targets.
- **Customization**: camos, borrowed camo patterns, ground radars with tuning and extra sensors, tank
  weapons, any shell in your main gun with stat cards and penetration clips, reset to stock.
- **Support Aircraft and Support Tuning**: loadout editor with weapon override, filters and sorts;
  camo; flight and equipment options.
- **Loadout Fixer**, **Damage**, the shell icon overlay and the ticket bar overlay.

Known issues are listed in `INSTALL - read me first.txt` inside the release and in the
[FAQ](docs/FAQ.md).
