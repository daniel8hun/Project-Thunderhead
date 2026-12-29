Project Thunderhead  (NDX Map Writer)
=====================================
Puts Ask3lad's Ground, Air and Naval test drives on any War Thunder map (168 maps, solo / offline),
exactly where you want to spawn.

FOLDER LAYOUT
The data files (mapdata*.pack, battle.json, views.json, air_battle.py, ground_battle.py, damage.py,
loadout_fixer.py) can sit next to
map_writer.py / the EXE, or in a subfolder called "data" next to it. Both work.
Ask3lad's app is found when its folder (a name starting with "Ask3lad") sits next to this tool's folder, or one
level further up. If it is somewhere else, the Support Loadout page shows a "Find Ask3lad's App..." button: pick
his app's folder (the one with the "database" folder) once and it is remembered.

HOW TO USE
1. In Ask3lad Test Drive, pick your vehicle and press Apply for the mission you want (Ground, Air or Naval).
2. Double-click "Start Map Writer.bat" (first run installs Pillow and zstandard automatically).
3. Pick the mission and a map. The map's real in-game minimap appears with the official
   tank / air / naval battle areas, capture points and spawns drawn on it.
4. Left-click where you want to spawn. The whole layout (targets, shooters, ships, aircraft) follows you.
   Q / E or the buttons rotate it, "Best rotation here" picks the rotation that fits the terrain best,
   "Auto" finds the best spot on the whole map.
5. Press "Create mission". In War Thunder: Single missions > User missions > "Map Writer - <mission> (<map>)".

CONTROLS ON THE MAP
- Left-click on empty map: put your spawn (and the whole layout) there
- Drag any unit (target, shooter, ship, carrier, aircraft): put it exactly where you want.
  While dragging the ring is green where it can go, red where it can't (tank in water, ship on land).
  Drop it somewhere unsuitable and it is moved to the nearest good spot.
  Green ring = placed by you. Your placed units stay put when you move/rotate your own spawn.
  "Reset units I dragged" puts them back into the layout.
- Ships are checked with their real size: the whole hull must be in water deeper than the ship's draft
  (a 300 m carrier won't be put in a pond any more - that's what made it fly).
- The Air mission's airfield is drawn on the map (runway + the area it covers). Drag the grey square to
  move it; parked planes and lights come along.
  The game can't reshape terrain, so instead the airfield is RAISED: its deck goes 1 m above the
  highest ground under it, including a 300 m buffer past both runway ends (for overshoots/undershoots).
  Over water it floats 4 m above the waterline. It's only refused (red) if it would hang more than
  40 m above the low side.
- The tool reads which start you picked in Ask3lad's editor (Air mission):
    runway  -> airfield is placed/raised as above
    in air  -> airfield is just scenery, not checked (a note says so); your air-spawn height now
               follows the terrain (Ask3lad's fixed 128 m would be underground on mountain maps)
    carrier -> the carrier gets priority and needs open water
  It re-reads Ask3lad's file every time you pick a map, so changes in his editor show up.
- "Ships stay where I put them" (on by default) adds a trigger that keeps the AI ships from sailing
  off into the rocks. The moving-target ship still moves - that's its job.
- "Names" shows each unit's vehicle (the ones you picked in Ask3lad's app); hover a unit for its full name.
- Mouse wheel: zoom      - Right-drag: pan
- Q / E: rotate 15 degrees                - Ctrl + wheel: rotate 5 degrees
- "View": switch between the zoomed battle area and the full map
- Tick boxes: show/hide battle areas, capture points, spawns, airfields
- The window title shows the ground height / water depth under the mouse

ANY VEHICLE, ANY MAP (WITHIN REASON)
- The vehicle comes from the mission: Ground = your tank, Air = your plane/heli, Naval = your ship.
  Any mission can go on any map where it makes sense:
    Ground: all 168 maps.   Air: 152 maps (not the tiny ones like Hangar Field).
    Naval: 79 maps with real open sea (naval maps, coastal tank/air maps).
- The list only shows maps that suit the chosen mission. Tick "Also show maps that don't suit this
  mission" to see the rest anyway (marked "unsuitable", with the reason shown when you pick one).
- Tank maps include the terrain around the battle area too, so planes can fly the whole map.
  Out there the terrain data is coarser: tanks placed outside the detailed area start a little high.

LOAD A MISSION YOU MADE
"Load a mission I made..." (next to "Delete all mine") lists your Map Writer missions, newest first.
Picking one puts it back in the editor exactly as you left it - mission type, map, spawn spot and
direction, units you dragged, time, weather, respawns, ship and snap options. Change what you like and
press "Create mission" to update it. (Air battles are recreated from the Air Battle tab instead.)

TIME OF DAY AND WEATHER
Under "Your spawn" pick Time (early dawn ... night) and Weather (clear ... thunderstorm, very low
visibility) before "Create mission". "As in Ask3lad's mission" keeps his setting. Your choice is kept
when auto-sync rebuilds the mission.

RESPAWNS
The game allows only 4 tries in a single mission (its own setting, not the mission's). "Respawns" under
"Your spawn" (default: Unlimited) works around it like Ask3lad's own respawn options do: a trigger brings
you back - Air: on the runway / carrier / in the air, the same way the mission starts you; Ground and
Naval: Ask3lad's own "Infinite Respawns" trigger, switched on. 10 / 25 / 50 limit it; "Game default (4)"
leaves the mission as it was. Auto-sync keeps your choice.

ASK3LAD AIR RESPAWN SPEED FIX (automatic)
Ask3lad's Air Duel respawns you in mid-air at 0 km/h, and his air start / air respawn can be set to 0 too.
While the Map Writer is open it adds flying speed there after every Apply in his app (~210 km/h props,
450 jets, 120 helicopters). Only those lines change, each marked "// MapWriter speed fix"; runway,
carrier and airfield starts keep 0. Your Map Writer Air missions and air battles get it too.

AIR BATTLE TAB
You + AI allies against an AI enemy team (1-32 per side, 15 by default), as a pure air battle.
1. In Ask3lad's app, set up your aircraft and Apply the Air mission (that also writes his Air Duel,
   which the battle is built from).
2. On the Map Writer tab pick a map (and optionally click your spawn spot; enemies come from the
   map's middle). Time and Weather there apply to the battle too.
3. On the Air Battle tab:
   - "Match my aircraft automatically": your era (props / late-war / jets), your side and its usual
     opponents (WW2 sides below BR 7.7, post-war blocs above); a helicopter gets a helicopter battle.
     Or untick it and tick "Use a preset": Early war, Battle of Britain, Mediterranean, Eastern Front,
     Pacific, Western Front 1944-45, Korea, Vietnam, Cold War, Gulf War, Modern, Helicopter war.
     "Pick the BR myself" sets the battle rating (1.0 below to 1.0 above it, like the game): with a
     preset it keeps the preset's nations, without one the nations come from your aircraft.
   - "Choose the nations myself": tick the nations for each team (the era still comes from above).
   - Besides fighters: attack aircraft (~20%) and/or bombers (~25%). With "hit ground targets"
     each side gets a tank column and trucks on its own ground, and the other side's bombers and
     attackers go for them; otherwise they join the air fight.
   - AI skill, fighter weapons (all missiles / IR only / guns only), whether you respawn (you come back
     already flying: ~210 km/h in props, 450 in jets, 120 in helicopters), and
     "fight until one side is wiped out" or reinforcements for N minutes.
4. "Create air battle". In game: Single missions > User missions > "Map Writer - Air Battle (map)".
Each Create picks a new random mix of real aircraft. Eras are matched by battle rating and jet/prop:
WW2 settings only allow the jets that flew then (Me 262, Me 163, He 162, Ar 234, Ho 229, Meteor F.3,
Kikka); captured / foreign-operated aircraft only appear when you choose the nations yourself.
The aircraft list is battle.json, made from the game files.

GROUND BATTLE TAB
You + AI tanks against an AI enemy tank team (1-24 per side, 8 by default), on Ground maps.
1. In Ask3lad Test Drive, pick your tank and Apply the Ground mission once.
2. On the Map Writer tab pick a Ground map, and click your spawn spot if you like (no spot = the two teams
   either side of the middle of the map's own tank battle area). The enemy starts towards the middle.
3. On the Ground Battle tab: "Match my tank", or a BR of your own ("Pick the BR myself") and / or a
   preset ("Use a preset"); nations, team sizes, tank destroyers / SPAA,
   aircraft per side (close air support and interceptors), distance between the teams, game mode.
   The preview shows both bases: drag them anywhere (kept per map, and they win over the Map Writer
   spot until you press Reset).
   AI lineup (1-5 vehicles each, 4 by default), like the live game: a lost AI comes back 20 s later in
   the next vehicle of its lineup (same nation, up to 1.0 BR lower) at one of 10+ respawn spots spread
   around its base (a different one each time); when its lineup is used up it's out.
   The side with no vehicles left loses (you count once if you don't respawn). Game modes:
   - Team deathmatch: until one side has no vehicles left. No beelining to the enemy spawn: each side
     first takes up fighting positions on its own half (about 42 % of the way); from 1:30, every 75 s
     another third (random) pushes past the middle (about 60 %), and from about 5 minutes everyone moves
     up to about 78 %. Every tank gets its own random spot across the front for each step (on the
     highest good ground nearby), so positions and routes differ every match. Respawned tanks go to their own half's position first.
   - Point capture: 1-5 points (A-E) and tickets per side. A held point drains the other side 1 ticket
     every 4 s, a lost AI tank costs 5 (hints at half and a quarter). First side at 0 tickets loses -
     or with no vehicles left. AI tanks drive along the map's navigation mesh (roads, passable ground).
     The points start on the map's own capture points where it has them; drag them on the preview
     (red = water, too steep, or inside a town block the AI can't drive into), "Reset" puts them back. AI tanks can capture points too.
     A point your side holds repairs and rearms your side's tanks once per visit (drive out and back
     in for another).
   Fair match (on by default): the enemy's first tank is the closest match to yours, and every other enemy
   tank gets a counterpart on your team, lineup vehicle for lineup vehicle - same role, same kind of special
   weapon (ATGM, SAM; for SPAA also radar or not), similar gun calibre, BR within 1.7 (the closer the better;
   e.g. their M163 VADS -> your ZSU-23-4). Aircraft are mirrored the same way (role, jet or not, BR within 2).
   Ambience (Off / Light / Busy) adds aircraft for the look of it: low passes over you and duels over the
   middle of the battle, both sides. They don't attack the ground or your support aircraft. "Patrol
   helicopters" adds 4 to 16 helicopters that fly rounds and fight each other with their guns (between the
   capture points in Point capture, over each side's own half in Team deathmatch). SAM sites mostly leave
   all of these alone. The game has no real AI for helicopters: now and then one dips or flies off.
4. "Create ground battle". In game: Single missions > User missions > "Map Writer - Ground Battle (map)".
   Creating takes 5 to 15 seconds on most maps, up to two minutes on a few with a lot of water (Eastern Europe,
   Port Novorossiysk); a circle turns on the preview meanwhile. After a game update, create your battles again:
   a saved battle keeps the routes and vehicle data of the day it was made.
   "Load a ground battle I made…" (next to Create) puts a battle back in the tab - its settings, bases
   and points, and its map, spot and sky on the Map Writer tab. Create then updates it (one per map).
The AI always plays on Ace: 4x accuracy, 0.5 s between shots, it stops to aim and its aim doesn't stray.
The AI tanks load their best anti-tank shell (out of what that tank really has). They collide with
buildings like you do; one that stays stuck for a while is let through (without that, most of them got
stuck for good). Every 5 s each AI tank looks around (1000 m): an enemy in range comes first - you, then
tanks and tank destroyers, then SPAA - and only then its point or its position. Tank destroyers (0-30 %) and SPAA
(0-2 per side) vary from match to match. SPAA work from the three highest open
spots within 300 m of their own base (never more than 50 m towards the enemy) and move to another one
every 90 s; spawns and points avoid lakes and rivers (off the roads AI tanks drive
straight at their target, so every order is planned round the water; the preview shows a route through water in orange); SAM systems split over two vehicles (TEL + TADS) are left out, the AI
can't use them. Close air support: attackers, fighter-bombers and light bombers picked by the battle
rating the game gives them in ground battles, within 1.0 of the battle's BR like the tanks (helicopters
from the Cold War on), each with a random bomb / rocket loadout of that aircraft,
rearmed in the air every 2.5 minutes so they keep making runs; they only shoot at the ground, each
plane watching some of the enemy's tanks that are actually on the field.
Interceptors (0 by default) start further back, fight the other side's interceptors first and then
its close air support - that's when the air war starts. Shot-down CAS returns after 90 s, interceptors
after 3 minutes.
Tanks and aircraft come from battle.json, made from the game files.
Close air support only gets bombs and rockets: tested in game, the AI can't use guided air-to-ground
weapons (guided-only CAS just strafed with guns). Any aircraft with such a loadout can fly it, strategic
bombers too.
Repair key: a full repair (fire out, parts, ammo) on the key bound to "Radio message N" (default 8;
0 = off), then 60 s cooldown. Ask3lad's player tank gets no modifications (no extinguisher), so this
stands in for them. In the game's Controls a control can take more than one key, e.g. Numpad 0 as well.
Battle recorder ("Start recording" under Create): while it runs it saves the game's own read-only
telemetry (localhost:8111 - the data the in-browser map uses; works offline) once a second: kill /
damage messages, every unit's position and type, mission status. Start it, play, press Stop; the log
is in "Battle logs" next to the Map Writer. Attach it when you report a bug - it shows what the AI really did.
Program log: the tool writes "app log.txt" next to itself - every start (version, Python, game folder), every
mission it creates and every error with its details. Attach it to a bug report too.

DAMAGE TAB
Damage your own aircraft / helicopter with a key press in game. The game's "Radio message 1" ... "Radio
message 8" controls do nothing offline, so each can be set to one part of your aircraft (engines, fuel
tanks, transmission, tail, rotor shafts, gear, pilot, gunners, guns ...) and what happens to it: light
(30%), heavy (70%), destroyed, set on fire or exploding - or to "Repair everything".
1. In the game's Controls, search "Radio message" and bind 1-8 to free keys (e.g. Numpad 1-8).
2. On the Damage tab pick parts for the buttons you want and press "Save and update my missions".
The part list comes from your aircraft's own damage model (Ask3lad's player file), so it always matches
what you fly; the setup is saved per aircraft. Works in Map Writer Air missions and air battles.
"Destroy" and "Explode" hit the part 4 times in quick succession, so wings (which have root, middle
and tip sections) come off with one press. The tab shows a sketch of your aircraft or helicopter with
the part you're picking highlighted - a schematic, not the real 3D model.
Tanks and ships: not yet.

LOADOUT FIXER TAB
The second tab gives your Ask3lad aircraft the equipment its weapons need (targeting camera, laser
designator, working targeting pods, APK-9 datalink, the camera views TV/IR weapons ask for) and shows
real weapon names on the HUD. It re-applies automatically after every Apply in Ask3lad's app while
this window is open, on either tab. Every line it adds ends with "// LoadoutFixer"; "Remove my
changes" puts Ask3lad's file back exactly as his app wrote it. Keep loadout_fixer.py and views.json
next to the Map Writer. Details: the Loadout Fixer README.

GOOD TO KNOW
- "Move units that don't fit to the nearest good spot" (on by default): tanks that would land in water
  or on a cliff, and ships that would land on land, are moved to the nearest place where they work.
  Pink = moved, red X = nothing suitable nearby (e.g. ships on a map with no sea).
- Your vehicle comes from Ask3lad's player file, so changing vehicle in Ask3lad's app works right away.
  Changing TARGETS or options in Ask3lad's app needs a new "Create mission" here.
- Maps without an in-game minimap (Hangar Field, Ask3lad's Ground map) show a terrain map drawn from the height data.
- Big air maps only have coarse terrain data: tanks start a bit high there and drop onto the ground.
- One mission per mission type + map: creating it again replaces the previous one.
- Ask3lad's own files are never changed. "Delete my Map Writer missions" removes only files this tool made.
- Building the program needs Python 3.14 from python.org (steps in "INSTALL - read me first.txt").
- Double-click "Build EXE.bat" once: it makes "Project Thunderhead.exe" in this folder (keep it next to the
  "data" folder). After that Python isn't needed to run it.

ADDITIONAL VEHICLE CUSTOMIZATION TAB
------------------------------------
Extras for your own vehicles. Pick, press Apply. Picks are remembered per vehicle. An Apply in Ask3lad's
app is a clean reset: it wipes these changes, the vehicle goes back to stock and its picks here are cleared
(the status bar says so) - pick them again and press Apply.

Camo: one of the game's own camos, listed by in-game name with the internal name in brackets and its
description shown underneath (the game has no preview pictures for camos). Works on your Ground / Air / Naval vehicle - also camos you don't own. It's written into Ask3lad's own test drive missions and
into every Map Writer, Air Battle and Ground Battle mission you already built, so a new pick shows at once -
no rebuild needed. It replaces a user skin picked in Ask3lad's app.

Camos that are not listed: the game downloads some camos on demand (nearly every aircraft camo, and about
190 ground ones such as e-sport patterns and special paint jobs). Those can't show on the vehicle you drive
or fly yourself, so the Ground / Air / Naval lists leave them out. For your own aircraft, use a user skin
in Ask3lad's app instead.

Crew voice: the language your ground vehicle's crew speaks. Without a pick the crew speaks British English
whatever you drive, because the game doesn't know the test drive vehicle. "Auto" picks the language of the
country that operates the vehicle (an Israeli tank speaks Hebrew, a Hungarian Leopard Hungarian); below it are
the game's 30 crew languages to pick by hand. Vehicles of a country the game has no crew for speak the language
of their tech tree. If a language stays silent or British, the game hasn't downloaded that crew yet: set
Options > Sound > Crew language to "Crew country" in the game once and accept the download.
The same page lists the "Loading announcements" fix: the game has no "loaded" line for some kinds of shell
(tandem and anti-air missiles, proximity HE, some APFSDS, semi-armour-piercing, multi-purpose HEAT). Apply gives
those the line of their plain kind; they fly and hit as before. Always on.

Gun values (ground): on the Weapons page, select a weapon and change its shots per minute, magazine reload time,
rounds per magazine, spread and how often a tracer round comes; your tank's own coax and roof guns also get
"Total rounds". A cannon that loads one shell at a time has no magazine: its shots per minute is its reload
(12 = 5 s). A fire rate set here wins over Ask3lad's Quick Reload.
A magazine-fed gun beside the main gun (a coax with 5-round clips, say) gets as many magazines as your main gun
has rounds in its first ammo slot, whatever its total says - the box shows a note when that applies.
Custom values on the Ammo page also has a
"Tracer" pick (red, green, white or none).

Support aircraft camo: the "Support aircraft" row puts any of the game's camos on the aircraft you call in
from your tank - also the downloadable ones. Apply adds one hidden, never-spawned
aircraft of the same type wearing that camo to Ask3lad's ground missions and to your built missions (the
game needs it to load the camo), then points the support aircraft at it. "No override" takes both out again.
A camo the game has never loaded on this PC can show "Skin texture ... not found" once: the game downloads it
during that battle, so start any battle, then press Apply again (the Apply message tells you when this applies).

Radar: any ground radar set of the game on your ground vehicle, even one that has no radar (tested: a
ZSU-57-2 with the Shilka's and the Tor's radars - screen, lock, gun lead and target list all work). Gun lead
uses your own gun's ballistics, so every radar works with every calibre; the radars differ in range, in how
precisely they track and in whether they keep searching while locked ("search + track" sets). The vehicle's
other sensors (laser warning etc.) stay. The antenna on the model doesn't change.
"Count as an anti-air vehicle" on the Radar page: a tank needs it for the radar control screen to open and
for radar-guided missiles to fire. Those missiles fire with the main gun's key, once the radar has the target.

Borrowed camos (ground vehicles): the entries starting with "Borrowed:" at the end of the Ground list are
the camo patterns of every other tank in the game, any nation (tested: German CARC on a ZSU-57-2). The
Map Writer adds the pattern to your tank's own camo list in Ask3lad's copy of the tank file. Aircraft can't
borrow: their camos are painted for one model.

"No override" takes the camo / radar out again and the vehicle's own radar comes back. The camo comes off
the battles you already built too; a radar stays in them until you rebuild them.

Ammo (ground): Ask3lad's test drive loads 4 ammo slots. Select a slot, then put in one of your tank's own
shells or any real shell from another gun (tabs: same calibre, tank and artillery guns, autocannons and MGs,
ship guns). A shell keeps its own power and fuzes, and the gun is made to hold what you load. Rest the mouse
on a shell in any of the lists for its card: the game's own penetration clip and its numbers (penetration by
distance, velocity, explosive, fuze, ricochet angles, guidance) from Ask3lad's database. The clips are in
data\shell_anims; without that folder the card shows the numbers only.

"Reset to stock..." (bottom bar, asks first): takes every change of this tab off your ground vehicle and its
support aircraft in one go - camo, radar and radar tuning, weapons, ammo, support loadout, support tuning and
support camo - clears those picks and checks both files afterwards. Air and naval camos and the picks of
your other vehicles stay.

Modules (ground): gives Ask3lad's copy of your vehicle the modules of the real one - laser rangefinder and
fire control (the gun lays itself on the measured range), smoke launchers, artillery, extinguisher, drone, laser
warning, active protection - whatever the vehicle has in the game. "Real modules" is off by default: switch it on, press
Apply, then restart War Thunder once (only needed again when you switch it off or on). WHILE IT IS ON the game
locks Ask3lad's own test drive ground missions (it shows "Purchase ask3lad_ground_player"); Map Writer battles
work. Switch it off, press Apply and restart War Thunder to open them again. 'Research modules' in Ask3lad's
app then decides between the fully upgraded and the stock vehicle. "Modules of your vehicle" is laid out like the
game's Modifications window: click a module to take it off (or put it back), then Apply. Off means the stock
part. Shells always stay; smoke launchers stay too (Ask3lad's app builds them into the vehicle). The game then
draws its own ammo icons and the shell icon overlay below stays off; the game reads those icons once per session,
so after a change of vehicle or shells an icon can be wrong or empty until the game is restarted. After an Apply
in Ask3lad's app, have the Map Writer open (or open it once) before you play. How: the game only gives modules to
vehicles it knows by name, and reads extra names from config\unittags_ext.blk in the game folder at start - Apply
puts the name of Ask3lad's copy there (off takes it out again). None of the game's own files is changed. The game
reads that file at every start. No online matches were played with Real modules on, so that is untested.

Shell icons in the game (ground): Ask3lad's copied tank shows empty ammo boxes in game (the game has no ammo
data under its made-up name). Tick "Show shell icons over the game" and the Map Writer draws the right shell
pictures over those boxes - box 1 is the top row of Ask3lad's ammo list. It only shows while you sit in his
tank and hides in menus. The pictures follow the game's own rules (SAM and ATGM pictures, autocannon belts,
proximity HE...), made from the game files - rebuilt with the other data after a game update. Needs: the Map
Writer left open and the game in "fullscreen window" mode. Tick "Follow the game's ammo bar"
and it finds the boxes by itself - place and size - and moves along when the bar shifts (sniper view). Or
place it by hand: press "Place it", drag the yellow boxes onto the game's ammo boxes, set the size, press
"Done". It can't follow which shell is selected -
the game's own highlight shows that.
The pictures carry the game's marks - the piece of armour plate and the blast behind each shell, as the game
picks them per shell and per tank ("Game-style marks" turns them off). A picture fills its box like the game's, the shell count stays readable
through it, and another cannon you put on the tank gets a picture in its own box. "Fine tuning" places it freely:
Spacing % (box to box), Picture % (the picture's size in its box), Picture right / down (moves it inside the
box), "Boxes in a column", and Left / Top below 0 for a second screen. "Standard look" undoes the fine tuning.

SUPPORT AIRCRAFT TAB
--------------------
The loadout of the aircraft you call in as ground support, laid out like Ask3lad's own weapon editor: click a
station, pick from the list (with pictures; hover a weapon for its details). The aircraft and the starting
loadout are the ones you picked in Ask3lad's app; the Preset box loads one of the aircraft's own presets.
Weapon Override lists any weapon of any aircraft for that station - Kh-59s on an F/A-18, say - with search,
type filter (also gun pods, boosters and nuclear bombs), nation filter ("Carried By") and a Filters bar:
guidance (IR, TV, laser, radar kinds, GPS, unguided), features (fire and forget, all-aspect, IRCCM, datalink,
inertial midcourse, proximity fuse), mass class and launch range class. They all combine with the search;
"Clear Filters" resets them. Sorting: name, mass, nation, type, guidance, launch range, lock range, speed,
max G, guidance time, TNT equivalent or calibre - weapons without that value go to the end.
"Override on every station" ticks them all at once. "Apply loadout" writes it; an Apply in Ask3lad's app
wipes it and clears the pick (clean reset, as on the Customization tab); "Back to Ask3lad's loadout" takes it out again. Only aircraft with weapon stations (the
modern kind) can be edited. Not checked: weapon mass and pylon limits. Guided weapons that need a camera, a
laser or a datalink on the aircraft only work if the aircraft already has that gear.

ROADS (Ground Battle)
---------------------
AI tanks drive along the map's roads and valleys instead of straight at their goal: the Map Writer traces
the roads from the map picture and gives each tank up to four waypoints on them. Every tank's route makes
its roads less attractive for the next tank, so a team fans out over several roads instead of queueing on
one, and the tanks set off 1.5 s apart. In team deathmatch the later pushes use road routes too. In the
preview, the blue lines are the three best branches between the bases (or to each point); orange means a
route crosses water. Tanks that join later from a lineup drive direct to their first position.
