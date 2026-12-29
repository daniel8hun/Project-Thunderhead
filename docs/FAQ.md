# FAQ and troubleshooting

**Windows says "Windows protected your PC" when I start the EXE.**
That is SmartScreen reacting to an EXE that has no code-signing certificate. It is expected for a small
unsigned tool. Click *More info > Run anyway*. Some antivirus programs also take a moment to scan it on
the first start.

**Nothing happens when I start the EXE, or it closes at once.**
An antivirus program is the usual cause: some (Avast, for example) stop or sandbox an unsigned EXE they
have not seen before, without a clear message. Check the antivirus's history or quarantine, and add an
exception for the `Project Thunderhead` folder. If the program itself fails, it writes the reason to
`crash log.txt` next to the EXE; attach that file to a bug report.

**Something went wrong while I was using the tool. What do I send?**
`app log.txt` next to the EXE. It lists every start, every mission the tool created and every error with
its details. Attach it to your bug report.

**It says another copy of the tool already looks after my War Thunder folder.**
Each copy of the tool keeps its own settings, so two copies working on the same game would overwrite
each other's changes to your test drive vehicles. The game folder therefore remembers which copy looks
after it. If you start a different copy (a new download in another folder, for example), it asks before
it takes over. Answer **Yes** to use the new copy from now on, and stop using the old one on this game;
answer **No** to close it and change nothing. Updating by copying the new files over the old folder does
not trigger this, and a copy whose folder has been deleted is ignored.

**The tool says it can't find the vehicle database.**
Put its folder next to the `Ask3lad Test Drive 3.0` folder (not inside it). If Ask3lad's app is installed
somewhere else, press **Find Ask3lad's App...** on the Support Loadout page and pick the folder that holds
its `database` folder; the tool remembers it.

**It can't find War Thunder.**
Browse to the folder that contains `UserMissions`. For Steam that is usually
`steamapps\common\War Thunder`.

**My mission isn't in the game's list.**
Look under *Single missions > User missions*. Missions are named "Map Writer - ...". If the list was
open while you created the mission, leave the menu and open it again.

**I changed my vehicle and my Customization picks are gone.**
That is intended. Pressing Apply in Ask3lad Test Drive rewrites your vehicle from scratch, so the tool
clears the picks for it. Pick them again and press Apply.

**A camo I want isn't in the list.**
Camos that the game downloads on demand cannot show on the vehicle you drive or fly yourself, so they
are left out. This affects nearly all aircraft camos. The support aircraft row can use them.

**"Skin texture ... not found" appears when a mission loads.**
The support aircraft has a camo picked, and one of two things happened:

- This mission was not prepared for it. Open **Customization** and press **Apply**; that updates all
  your missions.
- The game had never loaded that camo on this PC. It downloads it during that first battle, so press
  **Apply** once more afterwards and it shows from then on. The Apply message tells you when a camo is
  new to this PC.

To get rid of it entirely, set the support aircraft camo to "no override" and press Apply.

**The shell card on the Ammo page shows numbers but no clip.**
The clips are in `data\shell_anims`. If that folder is missing, download the repository again and
copy it from there. A few shells have no entry in the test drive app's database; their card says so.

**Ask3lad's ground test drives show a padlock: "Purchase ask3lad_ground_player".**
That is Real modules (Customization > Modules). While it is on, the game locks Ask3lad's own test drive
ground missions; Map Writer battles work. Switch Real modules off, press **Apply** and restart War
Thunder. Nothing is broken and nothing has to be bought.

**My tank has no laser rangefinder, smoke or artillery.**
Open Customization > Modules, switch **Real modules** on (it is off by default; read the red box there
first), press **Apply** and restart War Thunder once. This works in Map Writer battles.
Check that "Research modules" is on in Ask3lad's app, and that the module is ticked on the Modules page.
After an Apply in Ask3lad's app, open the Map Writer once before you play.

**The game's ammo icon shows the wrong shell, or none.**
The game reads its ammo icons once per session. After you change your vehicle or its shells, restart the
game; the shells themselves are right either way.

**The shell icons don't show.**
With Real modules on the game draws its own ammo icons and the overlay stays off. Otherwise:
The overlay needs the tool left open and the game in fullscreen-window mode. Tick **Follow the game's
ammo bar** and it finds the boxes by itself, or press **Place it** once to line the boxes up by hand. If they don't line up at your resolution or HUD scale, use
**Fine tuning** (spacing, picture size, picture position) on the same page.

**AI tanks get stuck or take odd routes.**
War Thunder's ground AI has limits. The tool plans routes for the tanks and frees ones that stay stuck,
but it cannot make them drive like players. Routes and orders keep the tanks out of lakes and rivers; if
you still see one under water, say which map and where.

**Creating a battle takes long.**
It depends on the mode and the map: usually 5 to 15 seconds, on maps with a lot of water to route around
(Eastern Europe, Port Novorossiysk) up to two minutes. The circle on the preview turns while it works.

**The tool warns that its data is older than my game.**
A game update added or changed vehicles. Wait for an update of this repository for the new vehicles, then
create your battles again: a saved battle keeps the routes and vehicle data of the day it was made.

**My radar-guided missile will not fire from my tank.**
Three things are needed. Pick a radar set on Customization > Radar. Tick **Count as an anti-air vehicle**
on the same page. Then lock the target with the radar and fire with the main gun's key, not the ATGM key.

**My second missile launcher fires together with the main gun.**
The second launcher is on the secondary-weapon key. Bind "fire secondary weapon" to a key of its own in the
game's controls. A third launcher has no key left and does not fire.

**How do I undo everything?**
See [Uninstalling](INSTALL.md#uninstalling).

**Can I use this in online battles?**
No. It only makes single-player user missions. One thing to know before you play online: with Real
modules on, the tool keeps a small file in the game's `config` folder that the game reads at every
start. No online matches were played with Real modules on, so that is untested. See [SAFETY.md](SAFETY.md).

**Will this get me banned?**
See [SAFETY.md](SAFETY.md). In short: its missions and unit files only use the folders the game provides
for player-made content, and they have been played with the anti-cheat on without any problem. The Real
modules option adds one small file in the game's `config` folder; that part has been used with the
anti-cheat on in user missions without any problem, no online matches were played with it on, and
you can switch it off. If you want to be extra careful, you can also switch
the anti-cheat off in the launcher while you use the tool.
