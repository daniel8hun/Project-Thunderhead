# Safety, anti-cheat and what the tool touches

Short version: the tool makes single-player user missions and custom unit files, both of which War
Thunder provides folders for. It does not modify the game, its memory or your account. Missions made
with it have been played with the anti-cheat switched on without any problem. Nobody outside Gaijin can
promise how their systems treat any third-party tool, so if you want to be extra careful, you can switch
the anti-cheat off in the launcher while you use these missions.

## What the tool does

**Writes files in two game folders, and one file of its own in a third**

| Folder | What goes there |
|---|---|
| `War Thunder\UserMissions\Ask3lad_MapWriter` | The missions it builds |
| `War Thunder\UserMissions\Ask3lad` | Small edits to the test drive missions, such as your camo or an air-start speed fix |
| `War Thunder\content\pkg_local\gameData` | The custom copies of your vehicle that the missions use, and small weapon and sensor files they point to |
| `War Thunder\config\unittags_ext.blk` | Only with **Real modules** on (Customization > Modules): one entry with the name of the test drive copy of your ground vehicle |

Gaijin's own wiki documents both mechanisms: user missions in the `UserMissions` folder, and custom
units for single-player missions in `content\pkg_local\gameData` (see [References](#references)).

**The Real modules file**

The game only gives a mission vehicle its modules (laser rangefinder, smoke launchers and so on) when it
knows the vehicle's name. At start it reads an optional file, `config\unittags_ext.blk`, and treats every
entry in it as one more known vehicle. With Real modules on, the tool puts one entry there: the name of
the test drive copy of your ground vehicle. The file does not ship with the game, so nothing of the
game's is replaced; if you already have such a file, your entries are kept. Switch Real modules off and
press Apply, and the entry is taken out again (the file is deleted when nothing else is in it).

Real modules is off by default. While it is on, the game locks Ask3lad's own test drive ground missions
("Purchase ask3lad_ground_player"), because it now knows that vehicle by name and you don't own it. The
Map Writer's battles are not locked: there the tank is loaded from a small file next to the mission
(`<mission>.player` in `UserMissions\Ask3lad_MapWriter`).

Unlike the mission and unit files, the game reads this file at every start, whatever you play
afterwards. Unlike the two folders above, we know of no official documentation for it.

**Reads, never writes**

- The game's local telemetry page at `http://127.0.0.1:8111`, the same data the game's own browser map
  uses. The battle recorder and the two optional overlays read it.

**Draws two optional overlays**

- The shell icon overlay and the ticket bar are separate, click-through windows that sit on top of the
  game window, like a chat or performance overlay. They are off unless you switch them on.

## What the tool does not do

- It does not change, replace or patch any file that ships with the game.
- It does not read or write the game's memory and does not inject anything into the game.
- It does not send key presses or mouse input to the game.
- It does not connect to Gaijin's servers or to any other server.
- It does not change your account, your progress or anything you own.
- Its missions and unit files have no effect on online battles; the missions are started from
  *Single missions > User missions*. The Real modules file is the one thing the game also reads before
  an online battle; see [What we do not know](#what-we-do-not-know).

## Anti-cheat

War Thunder uses BattlEye, and the launcher has a switch for it. With it off you cannot join the modes
that require it, but single-player missions work.

**Tested with the anti-cheat on**: missions made with this tool were played with BattlEye switched on
(War Thunder 2.61, December 2026). The game started, the missions ran and the anti-cheat did not react.

**Optional precaution**: if you want to be extra careful, switch the anti-cheat off in the launcher
before you play these missions, and switch it back on before you play online. Most of the development
was done that way. This is a precaution, not a requirement: one clean test is evidence, not a guarantee,
and it cannot cover every future game or anti-cheat update.

## Rules of use

- Use it for single-player user missions only.
- Never try to use its files or missions to gain an advantage over other players.
- Follow Gaijin's terms for your account. They prohibit unauthorised modifications of the game client
  and cheating software. This tool does not modify the game client, but you are responsible for how
  you use it.

## What we do not know

- **What happens in online matches with Real modules on.** No online matches were played with it on. In
  user missions it has been used with the game started normally from Steam and the anti-cheat on, without
  any problem. Online is untested. Real modules can be switched off at any time (Apply, then one game
  restart).
- Whether every part of the tool behaves the same with the anti-cheat on. The test covered playing its
  missions; the optional overlay windows were not tested separately.
- Whether a future game or anti-cheat update changes any of the above.

## References

- War Thunder Wiki, anti-cheat: <https://wiki.warthunder.com/mechanics/anticheat>
- War Thunder Wiki, custom units for single-player missions: <https://wiki.warthunder.com/cdk/1212-custom-units-creation>
- War Thunder Wiki, launching a custom mission: <https://wiki.warthunder.com/How_to_launch_a_custom_mission_in_the_game>
- Gaijin game rules for War Thunder: <https://legal.gaijin.net/gamerules-wt>
