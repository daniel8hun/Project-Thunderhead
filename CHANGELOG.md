# Changelog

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
