# User guide

Every page works the same way: set up your vehicle in Ask3lad Test Drive and press **Apply** there
first, then use this tool. Missions appear in War Thunder under *Single missions > User missions*.

- [Map Writer](#map-writer)
- [Ground Battle](#ground-battle)
- [Air Battle](#air-battle)
- [Customization](#customization)
- [Support Aircraft and Support Tuning](#support-aircraft-and-support-tuning)
- [Loadout Fixer](#loadout-fixer)
- [Damage](#damage)
- [Good to know](#good-to-know)

## Map Writer

Puts your Ground, Air or Naval test drive on another map.

1. Pick the mission type and a map. The map's in-game minimap appears with the battle areas, capture
   points and spawns drawn on it.
2. Left-click where you want to spawn. The whole layout (targets, ships, aircraft) follows you.
3. Press **Create mission**.

**Controls on the map**

| Action | How |
|---|---|
| Place your spawn | Left-click on empty map |
| Move one unit | Drag it. The ring is green where it can go, red where it can't |
| Rotate the layout | `Q` / `E` (15 degrees), `Ctrl` + wheel (5 degrees), or **Best rotation here** |
| Find a good spot | **Auto** |
| Zoom and pan | Mouse wheel, right-drag |

- Units you dragged stay where you put them when you move your own spawn. **Reset units I dragged**
  puts them back.
- Ships are checked with their real size and draft, so a carrier is never placed in a pond.
- The Air mission's airfield can be dragged. It is raised above the terrain under it instead of
  reshaping the ground.
- **Time** and **Weather** can be set per mission.
- **Respawns**: the game allows four tries in a single mission. The tool adds a respawn trigger so you
  can have 10, 25, 50 or unlimited.
- **Load a mission I made...** puts an earlier mission back in the editor exactly as you left it.
- Missions rebuild themselves when you change your vehicle or loadout in Ask3lad Test Drive.

**Maps**: Ground works on all 168 maps, Air on 152, Naval on the 79 with real open sea. The list only
shows maps that suit the mission unless you tick the box to show the rest.

## Ground Battle

You and AI tanks against an AI tank team, 1 to 24 vehicles per side.

1. Apply the Ground mission in Ask3lad Test Drive once.
2. Pick a Ground map on the Map Writer page.
3. On the Ground Battle page leave **Match my tank** on, or untick it and use **Pick the BR myself**
   and / or **Use a preset**. Then the nations, team sizes, tank
   destroyers, SPAA, aircraft, the distance between the teams and the game mode.
4. Drag the two bases on the preview if you like, then press **Create ground battle**. Creating takes
   5 to 15 seconds on most maps and up to two minutes on a few with a lot of water; a circle spins on the
   preview meanwhile. After a game update, create your battles again. The preview can be zoomed and popped out into
   its own window.
   Dots on the preview are where the AI tanks start, rings are where they respawn. A yellow one is next to a
   wall: move that base if tanks get stuck there.

**Game modes**

- **Team deathmatch**: until one side has no vehicles left. The teams take up positions on their own
  half first, then push forward in steps, so nobody drives straight into the enemy spawn.
- **Point capture**: 1 to 5 points and tickets per side. A held point drains the other side's tickets,
  and repairs and rearms your side's tanks once per visit. AI tanks capture points too.

**What the AI does**

- Each AI player has a lineup of up to five vehicles and comes back in the next one, like the live game.
- Tanks plan their routes on the game's own navigation mesh and around buildings, walls and trees, keep
  out of lakes and rivers, spread over several routes and set off staggered. Replacement tanks drive in over
  the same roads.
- Wheeled vehicles scout: they drive rounds of their own instead of holding a point. Untick **Wheeled
  scouts** to have them behave like the other tanks.
- They react to what happens to them: hit by something they can't see, they take cover or fall back;
  left alone in contact, they fall back to their team; when a teammate dies nearby, they pick a move;
  some pop smoke.
- **Fair match** gives every enemy vehicle a counterpart on your team with the same role and a close
  battle rating.
- Close air support uses bombs and rockets only. The game's AI cannot use guided air-to-ground weapons.
- **Ambience** adds aircraft that are only there for the look of it: low passes over you and duels over the
  middle of the battle. They don't attack the ground or your support aircraft, and SAM sites mostly leave them
  alone.
- **Patrol helicopters** adds 4 to 16 helicopters that fly rounds and fight each other with their guns:
  between the capture points in Point capture, over each side's own half in Team deathmatch. The game has no
  real AI for helicopters, so now and then one dips or flies off; it comes back with its next respawn.

**Extras**

- **Repair key**: a full repair on a key you choose, with a cooldown. With **Realistic repair** it takes
  7 seconds instead of working at once.
- **Battle recorder**: saves the game's own read-only telemetry once a second while you play, so you
  can see afterwards what happened.

## Air Battle

You and AI allies against an AI enemy team, 1 to 32 aircraft per side.

1. Apply the Air mission in Ask3lad Test Drive.
2. Pick a map on the Map Writer page.
3. On the Air Battle page leave **Match my aircraft automatically** on, or untick it and use **Pick the BR
   myself** and / or **Use a preset** (Battle of Britain, Eastern Front, Pacific, Korea, Vietnam, Cold War,
   Modern and more), and the nations.
4. Optionally add attackers and bombers, ground targets, and choose AI skill, weapons, respawns, a
   repair key and whether the battle runs until one side is wiped out or for a set time with
   reinforcements.
5. Press **Create air battle**.

Each Create picks a new random mix of real aircraft for the era.

## Customization

Extras for the vehicle you use in these missions. Pick, then press **Apply**.

Pressing Apply in Ask3lad Test Drive is a clean reset: it rewrites your vehicle from scratch, and the
picks for that vehicle are cleared here. A warning window names the vehicle and what was cleared. Pick
them again and press Apply.

- **Camo**: one of the game's own camos on your Ground, Air or Naval vehicle. It is applied to the
  missions you already built as well. Ground vehicles can also borrow any other tank's camo pattern.
  Camos that the game downloads on demand cannot show on the vehicle you drive yourself and are not
  listed. That affects nearly all aircraft camos; for your own aircraft, use a user skin in Ask3lad
  Test Drive instead.
- **Support aircraft camo**: any game camo on the aircraft you call in from your tank, including the
  ones the game downloads on demand. The first time you use a camo the game has never loaded on this PC,
  it can show "Skin texture ... not found" once; press Apply again after that battle.
- **Radar**: any ground radar set on your ground vehicle, even one that has none, with tuning in real
  values (detection range in km, angles in degrees, scan time in seconds) and extra sensors (radar
  warning, missile approach warning, laser warning, IRST, optical trackers).
  - **Radar control screen** adds the target list, turret view and vertical view that modern anti-air
    vehicles have.
  - **Count as an anti-air vehicle**: a tank needs this for the control screen to open and for
    radar-guided missiles to fire.
- **Weapons**: other weapons on your ground vehicle, slot by slot, or added on the main gun.
  - Cannons and machine guns keep the key of the mount you put them in.
  - A missile or rocket launcher keeps the mount but fires on the ATGM key; a second launcher fires on
    the secondary-weapon key. Give "fire secondary weapon" its own key in the game's controls, or it
    fires together with the main gun. A third launcher has no key left.
  - A radar-guided missile fires with the main gun's key. It needs a radar set and **Count as an
    anti-air vehicle** on the Radar page; lock the target with the radar, then fire.
  - **Gun values**: select a weapon in the list and change its shots per minute, magazine reload time,
    rounds per magazine, spread and how often a tracer round comes; your tank's own coax and roof
    guns also get **Total rounds**. Only the values that gun really has are shown. Changed values are
    orange; **Stock values** puts them back. A cannon that loads one shell at a time has no magazine:
    its shots per minute is its reload (12 = 5 s). A fire rate set here wins over Ask3lad's Quick
    Reload. A magazine-fed gun beside the main gun gets as many magazines as your main gun has
    rounds in its first ammo slot, whatever its total says; the box shows a note when that applies.
    Added launchers and aircraft weapons use Weapon Tuning instead.
- **Ammo**: the test drive loads four ammo slots. Select a slot on the left, then put in a shell from
  the list on the right: the gun's own shells are the first tab, the others sort real shells of other
  guns into same calibre, tank guns, autocannons and ship guns. Double-click a shell, or press **Put in
  the selected slot**. A shell keeps its own power and fuzes, and the gun is made to hold what you load.
  Rest the mouse on any shell for its card, laid out like the game's own: the penetration clip, muzzle
  velocity, penetration, explosive, fuze, ricochet angles and guidance. For the gun's own shells the
  card and the list also show the game's role for your vehicle (Recommended, Anti-tank, Special,
  Anti-infantry, Anti-air).
  - **Custom values** shows the numbers of the shell you selected and lets you change them:
    penetration, muzzle velocity, mass, calibre, explosive filler and type, fuze delay, drag and range,
    for gun-launched missiles the motor's thrust, burn time and flight time, and the tracer (red,
    green or white in the size that fits the shell, or none). Only the values that
    shell really has are shown. Changed values are orange; **Stock values** puts the shell back. The
    game's own stat card keeps showing the stock numbers.
  - **Add an explosive filler and fuze** gives a shell that never had a filler one, for example a
    long-rod penetrator that explodes after it goes through.
  - A slot that holds another weapon's ammo (a missile launcher's, for example) does not take a shell;
    press **Empty slot** first if you want it for the main gun.
  - On a belt-fed gun the rounds of a slot are belts.
  - **Other weapons**: machine guns and weapons you swapped in on the Weapons page carry one kind of
    ammo. Pick the weapon, then the ammo it should carry.
- **Crew voice**: the language your ground vehicle's crew speaks. Without a pick the crew speaks British
  English whatever you drive, because the game doesn't know the test drive vehicle. **Auto** picks the
  language of the country that operates the vehicle (an Israeli tank speaks Hebrew, a Hungarian Leopard
  Hungarian); below it are the game's 30 crew languages to pick by hand. Vehicles of a country the game
  has no crew for speak the language of their tech tree. If a language stays silent or British, the game
  hasn't downloaded that crew yet: set Options > Sound > Crew language to "Crew country" in the game once
  and accept the download.
  - **Loading announcements**: the game has no "loaded" line for some kinds of shell (tandem and
    anti-air missiles, proximity HE, some APFSDS, semi-armour-piercing, multi-purpose HEAT). Apply
    gives those the line of their plain kind; they fly and hit as before, and their icon in the game
    is the plain kind's. This is always on, and the page lists what it fixed on your vehicle.
- **Modules**: gives the test drive copy of your ground vehicle the modules of the real one: laser
  rangefinder and fire control, smoke launchers, artillery, fire extinguisher, scout drone, laser
  warning, active protection, whatever the vehicle has in the game. Switch **Real modules** on (it is
  off by default), press **Apply**, then restart War Thunder once. "Research modules" in Ask3lad's app
  then decides between the fully upgraded and the stock vehicle.
  - **While it is on, the game locks Ask3lad's own test drive ground missions** (it shows "Purchase
    ask3lad_ground_player"). Map Writer battles work. Switch it off, press Apply and restart War Thunder
    to open them again. Air and naval test drives are not affected.
  - **Modules of your vehicle** is laid out like the game's Modifications window. Click a module to
    take it off your vehicle, click again to put it back, then Apply. Off means the stock part, as in
    the game before you research it. Shells are not listed and always stay. Smoke launchers stay too:
    Ask3lad's app builds them into the vehicle.
  - The game then draws its own ammo icons, and the Shell icons overlay stays out of the way. The
    game reads those icons once per session: after you change vehicle or shells, an icon can be wrong
    or empty until you restart the game.
  - After an Apply in Ask3lad's app, have the Map Writer open (or open it once) before you play.
  - The tool writes one small file for this, `War Thunder\config\unittags_ext.blk`. Read
    [SAFETY.md](SAFETY.md) before you play online with it.
- **Shell icons**: an optional overlay that draws the shell pictures over the empty ammo boxes of the
  test drive tank, with the armour plate and blast marks the game draws behind each shell. It needs the
  tool left open and the game in fullscreen-window mode. **Follow the game's ammo bar** finds the
  boxes on the screen by itself (place and size) and moves along when the bar shifts, as in the
  sniper view. A picture fills its box like the game's, the shell count stays readable through it,
  and another cannon you put on the tank gets a picture in its own box. To place it by hand
  instead, **Place it** puts yellow boxes on screen to drag onto the game's ammo boxes. **Fine tuning** sets the spacing between boxes, the picture's size
  and its position inside the box, and can stack the boxes in a column; **Standard look** undoes it.
- **Reset to stock...**: removes everything on this page from your ground vehicle and its support
  aircraft in one go and clears those picks.

## Support Aircraft and Support Tuning

For the aircraft you call in as ground support from your tank.

- **Support Aircraft**: a station-by-station loadout editor. Each station can take one of the
  aircraft's own options or, with Weapon Override, any weapon of any aircraft. The list has a search
  box and filters that all combine:

  | Filter | Choices |
  |---|---|
  | Type | missiles by role, bombs, guided bombs, rockets, torpedoes, gun pods, fuel tanks, pods, boosters |
  | Nation | the nation that carries the weapon |
  | Guidance | infrared, TV, laser, crosshair-guided, active radar, semi-active radar, anti-radiation, GPS, unguided |
  | Features | fire and forget, all-aspect, IRCCM, datalink, inertial midcourse, proximity fuse |
  | Mass | classes from under 100 kg to over 2,000 kg |
  | Launch range | classes from under 5 km to over 100 km |

  Sorting goes by name, mass, nation, type, guidance, launch range, lock range, speed, max G, guidance
  time, TNT equivalent or calibre. Hover a weapon for its details; click it for how to use it.
  Not checked: weapon mass and pylon limits. Guided weapons that need a camera, a laser or a datalink
  only work if the aircraft has that gear.
- **Support Tuning**: flight and equipment options such as engine thrust, fuel load, launch speed, radar
  (with tuning in real values), missile warning, extra sensors, helmet sight, gun ammunition and
  countermeasures.

## Loadout Fixer

Gives your test drive aircraft the equipment its weapons need: targeting camera, laser designator,
working targeting pods, datalink, and the camera views TV and IR weapons ask for. It also shows real
weapon names on the HUD. **Remove my changes** puts the file back exactly as Ask3lad Test Drive wrote it.

## Damage

Damage your own aircraft or helicopter with a key press, to practise flying it damaged.

1. In the game's Controls, bind "Radio message 1" to "Radio message 8" to free keys. Those controls do
   nothing in single-player.
2. On the Damage page, pick a part and an effect for each key (light damage, heavy damage, destroyed,
   on fire, exploding, or repair everything) and press **Save and update my missions**.

The part list comes from your aircraft's own damage model.

## Good to know

- One mission per mission type and map. Creating it again replaces the previous one.
- The tool keeps a log, `app log.txt`, next to itself: every start, every mission it creates and every
  error. Attach it when you report a bug.
- When a newer release is out, the tool asks once whether to open the download page.
- When Ask3lad Test Drive is newer than the version this tool was tested with, the tool says so once.
- **Delete my Map Writer missions** removes only files this tool made.
- Units that would land in water or on a cliff are moved to the nearest good spot.
- Big air maps only have coarse terrain data, so tanks there start slightly high and drop onto the
  ground.
