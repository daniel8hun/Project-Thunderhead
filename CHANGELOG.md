# Changelog

## v0.4.1-alpha

Tested with War Thunder 2.63 and Ask3lad Test Drive 3.0.0-alpha.26 (database 3.16). Build it the same way as
before: get the files, then run `Build EXE.bat`. Create your ground battles again after updating.

**New**

- **Ground Battle preview shows where the AI tanks start and respawn.** Dots are start spots (zoom in for
  the slot numbers), rings are respawn spots, each in its team's colour. A yellow outline means the spot is
  next to a wall because nothing better was near; the text under the preview counts those. The **Spawn
  spots** tick box hides them.

**Fixed**

- **Advance to the Rhine**: battles were set down about 2 km west of the city, where the tool knows no
  buildings. AI tanks could start inside houses and outside the real battle area. The battle is now in the
  city. Stalingrad Factory and Guadalcanal had a wrong battle area too and are corrected.
- AI tanks no longer start or respawn inside or against buildings. Every spot now needs clear ground around
  it, or a street in a town, and tanks keep 14 m from each other.
- Dark roofs were read as water on some maps (Advance to the Rhine, Sun City, Western Europe). Good spots
  beside houses were refused and base lines showed orange. Thin dark lines along roads were read as water
  too. Both fixed.
- The ticket bar stayed away when you played a battle other than the one you created last. It now finds
  the battle you are playing.
- On small maps the two teams no longer start on the very edge of the battle area.
- Some Ground maps listed another map's capture points and spawns on the Map Writer page (Finland,
  Normandy, Guadalcanal, Stalingrad Factory and a few more). They now list their own.

## v0.4.0-alpha

Tested with War Thunder 2.63 and Ask3lad Test Drive 3.0.0-alpha.26 (database 3.16). Build it the same way as
before: get the files, then run `Build EXE.bat`.

**If you used v0.3.0-alpha, read this first**

- With Real modules on, v0.3.0 made the game lock the ground test drives and the Map Writer's battles: it
  showed "Purchase ask3lad_ground_player". This version switches Real modules **off for everybody** and
  fixes the lock for Map Writer battles.
- After updating: open the Map Writer, press **Apply** in Customization, restart War Thunder. Everything is
  open again. Nothing was broken and nothing has to be bought.

**Changed**

- **Real modules is off by default.** Switch it on in Customization > Modules if you want it. While it is on:
  - Map Writer battles work, and your vehicle has its real modules in them.
  - Ask3lad's own test drive ground missions are locked by the game. Switch Real modules off, press Apply
    and restart War Thunder to open them again.
  - Air and naval test drives are not affected.
  - The Modules page says this in a red box, and its tab has a flashing red dot.
- Why the lock: the game locks a user mission when it knows the player's vehicle by name and you don't own
  it, and Real modules works by making the test drive tank known by name. In the Map Writer's battles the
  tank is now loaded from a small file next to the mission (`<mission>.player`), which gets round it.
  Ask3lad's app needs the tank inside its own missions, so those stay locked while Real modules is on.

**New**

- **Ground Battle preview shows the edge of the battle area**: a white line, darker outside it. The mouse
  wheel now zooms out until the whole area fits.
- **Sun City** is up to date with the game's reworked map: new picture and heights.

**Fixed**

- Ground Battle preview: a base on a spot it can't stand on was filled red, the same red as the enemy
  base. It is now crossed out with a yellow ring and says "can't go here".
- Ground Battle preview: dropping a base on such a spot emptied the preview until Reset. The base now goes
  back where it was, and a line says why.
- With Real modules on, changing shells or the gun while the game was open made the next battle drop back
  to the hangar without a message. Fixed. If a battle still does that right after updating, restart the
  game once.

**Good to know**

- With Real modules on, the game's mission list shows no "Vehicle:" line for Map Writer battles.
- Real modules has now been used with the game started normally from Steam and the anti-cheat on, without
  any problem. No online matches were played with it on, so that is untested.

## v0.3.0-alpha

Tested with War Thunder 2.63 and Ask3lad Test Drive 3.0.0-alpha.26 (database 3.16). Build it the same way as
before: get the files, then run `Build EXE.bat`.

**New**

- **Customization > Modules: your ground vehicle gets its real modules.** Until now the test drive tank had
  nothing a vehicle only gets from a module. With **Real modules** on (the default) it has them, as far as
  the real vehicle does: laser rangefinder and fire control (the gun lays itself on the measured range),
  smoke launchers, artillery, fire extinguisher, scout drone, laser warning, active protection, and repairs
  like in the game. The game also draws its own ammo icons with their stat cards, so the Shell icon overlay
  switches itself off while this is on. "Research modules" in Ask3lad's app now really decides between the
  fully upgraded and the stock vehicle.
  - Press **Apply**, then **restart War Thunder once**. After that it just works; a restart is only needed
    again when you switch Real modules off or on.
  - Your camo, radar, weapon, ammo and crew voice picks keep working with it.
- **Module picker.** The Modules page lists your vehicle's modules the way the game's Modifications window
  does: four tiers, three columns (Mobility, Protection, Firepower), with the game's pictures. Click a
  module to take it off, click again to put it back, then Apply. Off means the stock part: no laser
  rangefinder, the slower stock turret drive, no add-on armour, and so on.

**Fixed**

- Ammo page: on a belt-fed gun (most anti-air vehicles) the rounds you set per slot are belts, but the gun
  was only made to hold that many rounds, so you got one belt. It now holds the belts you asked for, on
  both barrels of a twin gun.
- A battle made earlier could keep the shells of the vehicle you drove before: "Cannot find modification
  block" and an empty main gun. Apply now takes your current loadout from Ask3lad's app first. And when
  the tool sees an Apply in Ask3lad's app, it brings its battles in line by itself.
- The Shell icon overlay only shows while War Thunder is the window in front. It used to stay on top of
  other programs.
- Ammo page: a slot that holds another weapon's ammo (a missile launcher's, for example) no longer takes a
  shell, which left that weapon empty. A line says why; press **Empty slot** first if you mean it.

**Good to know**

- **A new file in the game folder.** For Real modules the tool writes a small file,
  `War Thunder\config\unittags_ext.blk`, with one entry: the name of Ask3lad's copy of your vehicle. The
  game reads it at every start. None of the game's own files is changed, and switching Real modules off
  and pressing Apply takes the entry out again. We have only used it in single-player user missions.
  **It has not been tested in online battles.** If you want to be careful, switch Real modules off and
  press Apply before you play online. More in [docs/SAFETY.md](docs/SAFETY.md).
- The game's ammo icons are read once per game session. If you change your vehicle or its shells while the
  game is running, the shells themselves are right, but an icon can show the old shell or stay empty until
  you restart the game.
- Smoke launchers stay when their module is unticked: Ask3lad's app builds them into the vehicle.
- After an Apply in Ask3lad's app, the Map Writer has to be open (or opened once) before you play, so it
  can put the module list back in order.
- A shell from another gun, carried by a belt-fed main gun, shows its internal name on the game's card and
  counts as a belt there. It fires normally.
- The support aircraft is not covered: the game gives it no modules in these missions.

## v0.2.7-alpha

Tested with War Thunder 2.63 and Ask3lad Test Drive 3.0.0-alpha.26 (database 3.16). Build it the same way as
before: get the files, then run `Build EXE.bat`.

**Changed**

- **Ground Battle: aircraft are matched like in the game.** The game gives many aircraft a battle rating of
  their own for ground battles. The tool now uses it: close air support, air cover and the helicopters are
  picked within 1.0 of the battle's BR, the same range as the tanks. Before, the tank BR was turned into an
  air BR by era, which was much harsher: a BR 8.7 tank could meet A-10A Lates and AH-64s. Now it meets
  aircraft like the F-8E, MiG-21SMT and Su-25, and helicopters like the UH-1 and Mi-24A.
  Historical matching (by service year) is unchanged.
- **BR and preset are two separate switches** on the Teams page of Ground Battle and Air Battle, in place
  of the shared "Preset and BR" row. Both are used when "Match my tank / aircraft" is off:
  - **Pick the BR myself**: the battle is 1.0 below to 1.0 above the BR you choose.
  - **Use a preset**: a time and place from history, with its nations and BR range.
  - Both on: the preset's nations at your BR. Only the BR: the nations come from your own vehicle.

**Fixed**

- Ammo page, Custom values: the belts of an autocannon showed "Penetration (x stock)" with a 1 in the box
  although their penetration is known. They now show millimetres like other shells (the 30 mm 2A42's APDS-FS
  belt: 101 mm). A value you had set there as a multiplier is turned into millimetres, with the same effect.

**Good to know**

- A ground battle you made before keeps its aircraft until you create it again.
- Your settings and saved battles from before load as they were.

**Known issues**

- Aircraft the game gives no ground-battle rating of their own (most propeller aircraft, all helicopters)
  are matched by their normal one.

## v0.2.6-alpha

Tested with War Thunder 2.63 and Ask3lad Test Drive 3.0.0-alpha.26 (database 3.16). Build it the same way as
before: get the files, then run `Build EXE.bat`.

**New**

- **Shell icons follow the game's ammo bar.** A new tick on the Shell icons row, **Follow the game's ammo bar**:
  the overlay finds the ammo boxes on the screen by itself, takes their place and size, and moves along when
  the bar shifts (in the sniper view, for one). Off, it stays where you placed it, as before.
- **Shell pictures like the game's.** A picture now fills its whole box, with the armour plate and blast behind
  it as the game draws them, also for your tank's stock shells. The game's shell count stays readable: only
  the spot under the digits is left free.
- **A picture for another cannon.** A second cannon you put on the tank has an ammo box of its own in the game;
  it now gets the picture of its stock ammo, or of the ammo you picked for it on the Ammo page.

**Changed**

- Gun values: "Magazine reload (s)" is now called **Magazine reload time (s)** - it is the time a reload takes,
  not a number of magazines.
- Gun values shows a note for a magazine-fed gun beside the main gun (see below).

**Good to know**

- Magazines of a side gun: the game gives a magazine-fed gun beside the main gun as many magazines as your main
  gun has rounds in its first ammo slot (Ammo page), whatever the side gun's total rounds say - the total only
  has to be enough to fill them. Seen in game with 5-round clips: 16 in slot 1 gives 1 loaded + 15 spare.
- Putting a shell from another gun into the main gun can leave such a side gun without ammo.

**Known issues**

- Following the ammo bar was worked out and tested at 1920x1080 with the compact HUD. At other resolutions or
  HUD scales it may not find the bar; untick it and use **Place it** then.
- The magazine rule is not worked out for every setup (two of the main gun's own shells loaded gave a different
  count), and belt-fed guns were not checked.
- The picture for another cannon was checked with one added cannon; two added cannons, or one with several
  kinds of ammo loaded, may not line up.

## v0.2.5-alpha

Tested with War Thunder 2.63 and Ask3lad Test Drive 3.0.0-alpha.26 (database 3.16). Build it the same way as
before: get the files, then run `Build EXE.bat`.

**New**

- **Gun values.** A new box on Customization > Weapons. Select any weapon of your ground vehicle (main gun,
  coax, roof gun, a gun you swapped in) and change its shots per minute, magazine reload, rounds per magazine,
  spread and how often a tracer round comes. Your tank's own coax and roof guns also get **Total rounds**.
  Only the values that gun really has are shown; changed values are orange, **Stock values** puts them back.
- **Tracer.** Custom values on the Ammo page has a **Tracer** pick: red, green or white in the size that fits
  the shell, or none. Useful for shells you can't see in flight.
- **The crew announces more shells.** The game has no "loaded" line for some kinds of shell, so the crew said
  nothing after loading a tandem or anti-air missile, a proximity HE shell, some APFSDS, semi-armour-piercing
  shells and multi-purpose HEAT. Apply now gives those the line of their plain kind (missile, high explosive,
  sabot, AP, HEAT). This is always on; the Crew voice page lists what it fixed on your vehicle.

**Fixed**

- The ammo list of Other weapons showed a gun's stock ammo twice, once marked "(stock)". It is listed once.

**Good to know**

- A cannon that loads one shell at a time has no magazine: its shots per minute is its reload (12 = 5 s).
- A fire rate set in Gun values wins over Ask3lad's Quick Reload for that gun.
- Gun values are cleared by an Apply in Ask3lad's app and by Reset to stock, like the other picks.
- Added launchers and aircraft weapons keep Weapon Tuning; Gun values is for guns.
- A shell that got its "loaded" line flies and hits as before. In the game its icon is the plain kind's.
- Machine guns and autocannons announce nothing in the game; that stays.

## v0.2.4-alpha

Tested with War Thunder 2.63 and Ask3lad Test Drive 3.0.0-alpha.26 (database 3.16). Build it the same way as
before: get the files, then run `Build EXE.bat`.

**New**

- **Crew voice.** A new page on Customization sets the language your ground vehicle's crew speaks. Until now
  the crew of the test drive vehicle spoke British English whatever you drove. **Auto** picks the language of
  the country that operates the vehicle: an Israeli tank speaks Hebrew, a Russian one Russian, a Hungarian
  Leopard Hungarian. You can also pick any of the game's 30 crew languages by hand. Press Apply on the page
  as with the other picks; an Apply in Ask3lad's app or Reset to stock clears it.

**Good to know**

- Only the crew of your own vehicle changes.
- The game has no crew for every country. Those vehicles speak the language of their tech tree.
- If a language stays silent or British, the game hasn't downloaded that crew yet: set Options > Sound > Crew
  language to "Crew country" in the game once and accept the download. The page tells you when a language
  isn't in your game folder.
- Tested in the game with Russian, Hungarian and Hebrew. The other languages work the same way but were not
  each listened to.

## v0.2.3-alpha

Tested with War Thunder 2.63 and Ask3lad Test Drive 3.0.0-alpha.26 (database 3.16). Build it the same way as
before: get the files, then run `Build EXE.bat`. Create your ground battles again to get the changes.

**New**

- **Patrol helicopters in Ground Battle.** A new tick box under Ambience adds 4 to 16 helicopters, the same
  number on both sides. They come in over their own base, fly rounds and fight each other with their guns; they
  don't attack ground targets. In Point capture their rounds lie between the capture points, in Team
  deathmatch over each side's own half. None appear in a WW2 battle.
- **Ambience aircraft are closer and busier.** The dogfights now happen over the middle of the battle instead
  of far away, each fighter duels one partner only and leaves your support aircraft alone. Light has 2 low
  passes and 2 dogfighters a side (was 1 and 1), Busy 4 and 4 (was 3 and 2).
- **SAM sites leave the ambience alone.** Patrol helicopters, low passes and dogfighters are only noticed by
  the AI from close up, so SAM sites behind the bases no longer shoot most of them down. SPAA near the fight
  and other aircraft still can.
- **Works with Ask3lad Test Drive 3.0.0-alpha.26.** Your ammo picks and the shell icons follow the mission
  his app wrote last, including missions made in its new Mission Workshop.
- **A notice when Ask3lad Test Drive is newer than the version this tool was tested with.** It shows once per
  version; the program log names both versions at every start.

**Fixed**

- The Customization page did not start ("unsupported operand type(s) for +: 'NoneType' and 'str'") right after
  an update of Ask3lad Test Drive or its "Reset Missions to Default", until a tank was applied there again.

**Known issues**

- The game has no real AI for helicopters in missions. A patrol helicopter can dip after coming in, and now
  and then one flies straight off the map; it comes back with its next respawn.
- Whether the helicopters fly their whole round or mostly hover and fight inside it differs from battle to
  battle.
- The known issues of v0.2.2-alpha are unchanged.

## v0.2.2-alpha

Tested with War Thunder 2.63 and Ask3lad Test Drive 3.0 (database 3.15). Build it the same way as before: get
the files, then run `Build EXE.bat`.

**New**

- **Launchers in coaxial and machine-gun slots.** A missile or rocket launcher can now be swapped into any
  coaxial or machine-gun mount, not only added on the main gun. The game never fires missiles on the coaxial or
  machine-gun key, so the tool moves such a slot to the ATGM key.
- **Two launchers at once.** The first launcher fires on the ATGM key, the second on the secondary-weapon key.
  Bind "fire secondary weapon" to a key of its own in the game's controls, or the second launcher goes off
  together with the main gun. A third launcher has no key left and does not fire; the tool says so.
- **Radar-guided missiles on a tank.** Three things are needed, and the Weapons page names them:
  - a radar set (Customization > Radar);
  - **Count as an anti-air vehicle** ticked on the Radar page. This also makes the radar control screen open
    on a tank;
  - lock the target with the radar, then fire with the main gun's key. Radar-guided missiles are put on that
    key automatically, as on the game's own launchers, so the main gun fires with them.
- **Shell cards as the game shows them.** On the Ammo page, a card now has the shell's full type name, the
  game's own role line for your vehicle ("Recommended - most effective anti-tank shell available", "Anti-tank -
  inferior to ...", "Special", "Anti-infantry", "Anti-air"), and the same layout as the game's card. The list of
  the gun's own shells shows the role in its last column.
- **Ammo page tidied.** Left: what is loaded (the main gun's four slots, then the other weapons). Right: one
  shell list, with the gun's own shells as its first tab. Double-click a shell to put it in the selected slot.
- **A warning window when your picks are cleared.** Pressing Apply in Ask3lad Test Drive still resets the
  vehicle and clears its picks here, but the tool now says so in a window, with the vehicle and what was
  cleared (radar, radar options, weapons, ammo, camo).

**Fixed**

- A new vehicle showed the previous vehicle's ammo on the Ammo page after Apply in Ask3lad Test Drive.
- "Cannot find modification block ... for bullets", with the main gun left without ammo: an ammo slot still
  named a shell of a weapon you had swapped out. Such a slot is now left empty, and the page warns about it.
- The Rounds box: clicking another slot gave the typed number to that slot.
- The Weapons list showed a swapped-in launcher's old key and ammo count instead of the ones it really gets.
- Slots that share a name are told apart ("Machine gun - 12.7 mm", "Coaxial - 7.62 mm").
- Aircraft missiles with an active radar seeker (AIM-120, R-77 and the like) were built as ground weapons with
  the seeker switched off.

**Removed**

- "Lock targets from third person view" on the Radar page. It never worked; the lock works through the sight.

**Known issues**

- A radar-guided missile shares the fire button with the main gun.
- "Count as an anti-air vehicle" changes how the game classes your tank. No side effects were seen in testing,
  but it is new.
- The role line counts every shell of the gun; the game only counts the shells you have researched.
- A shell card's penetration table has the 0 degree row only.
- American Desert's lakes and the long battle creation on Eastern Europe are unchanged from v0.2.1-alpha.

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
