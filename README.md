<p align="center">
  <img src="docs/images/NDX_Map_Writer_Jet_Logo.png#gh-light-mode-only" alt="NDX Map Writer" width="600">
  <img src="docs/images/NDX_Map_Writer_Jet_Logo_white.png#gh-dark-mode-only" alt="NDX Map Writer" width="600">
</p>

# Project Thunderhead (NDX Map Writer)

An add-on for [Ask3lad Test Drive 3.0](https://github.com/ask3lad/wt-testdrive3) that builds
**single-player user missions** for War Thunder: put your test drive on any
map, exactly where you want to spawn, or generate a full ground or air battle against AI teams. It also
lets you customise the vehicle you use in those missions.

Everything it makes is an ordinary user mission that you start from *Single missions > User missions*.
It is for solo, offline play only and has no online functionality.

> Not affiliated with or endorsed by Gaijin Entertainment. War Thunder is a trademark of Gaijin
> Entertainment. This project contains no game code.

## What it does

| Page | What you get |
|---|---|
| **Map Writer** | Your Ground, Air or Naval test drive on any of 168 maps. Click the minimap to place your spawn, drag any unit, pick time of day, weather and respawns. |
| **Ground Battle** | You and AI tanks against an AI team: team deathmatch or point capture, AI lineups with respawns, close air support, SPAA, fair matchmaking by role and battle rating. The AI drives on roads, takes cover, falls back and pushes. |
| **Air Battle** | You and AI allies against an AI air force, 1 to 32 aircraft per side, matched to your aircraft's era, with optional bombers, attackers and ground targets. |
| **Customization** | For the vehicle you drive in these missions: a camo (including other tanks' patterns), any ground radar with tuning and extra sensors, other weapons, and any shell of any gun in your main gun, with a hover card showing each shell's stats and the game's penetration clip. Each gun's fire rate, magazine, spread and tracers can be changed too. Also the language its crew speaks (Hebrew in an Israeli tank, Russian in a Russian one), and the crew announces shells the game leaves silent. One button puts everything back to stock. With **Real modules** it also has the real vehicle's modules: laser rangefinder and fire control, smoke, artillery, drone, add-on armour, each one switchable. |
| **Support Aircraft** | The aircraft you call in from your tank: a station-by-station loadout editor with any weapon of any aircraft, searchable and filterable by type, nation, guidance, features, mass and range. Its own camo too. |
| **Support Tuning** | Flight and equipment options for that aircraft: thrust, launch speed, radar, warning receivers, extra sensors, helmet sight, gun ammunition, countermeasures. |
| **Shell icon overlay** | Optional: draws the right shell pictures, with the game's armour and blast marks, over the empty ammo boxes of the test drive tank. Freely placeable. |
| **Loadout Fixer** | Gives your aircraft the equipment its weapons need (targeting camera, laser designator, datalink) so guided weapons work in test drives. |
| **Damage** | Damage chosen parts of your own aircraft with a key press, to practise flying a crippled plane. |

## Requirements

- Windows 10 or 11
- War Thunder (Steam or the Gaijin launcher)
- **[Ask3lad Test Drive 3.0](https://github.com/ask3lad/wt-testdrive3)**, installed and run at least
  once. This tool builds on the test drive missions and vehicle files that app writes, so it cannot work
  without it.
- **[Python 3.14](https://www.python.org/downloads/windows/)**, to build the program once (see Download
  below). The finished EXE runs without it.

## Download

There is no installer and no ready-made EXE: you build the program yourself from this repository. It
takes a few minutes, and the files you download are always the latest version.

1. Install **Python 3.14** from [python.org](https://www.python.org/downloads/windows/): pick the
   *Windows installer (64-bit)* of the newest 3.14 version and install it with the default options,
   ticking **Add python.exe to PATH**. The tool is developed and tested on 3.14; Python 3.15 should work
   too, but it hasn't been tested yet.
2. On this page, click **Code > Download ZIP** and unzip it into the folder that holds your
   `Ask3lad Test Drive 3.0` folder, so the two sit side by side.
3. In the unzipped folder, double-click `Build EXE.bat`. The first time, it downloads the build tools
   (PyInstaller and Pillow, plus zstandard on Python older than 3.14), so it needs an internet
   connection. When it says *Done*, `Project Thunderhead.exe` is in the folder.
4. Keep the EXE next to the `data` folder.

## Quick start

1. Build the program as described under Download, in a folder next to your `Ask3lad Test Drive 3.0`
   folder.
2. In Ask3lad Test Drive, pick a vehicle and press **Apply** for Ground, Air or Naval.
3. Start `Project Thunderhead.exe`, open **Map Writer**, pick a map, click where you want to spawn and
   press **Create mission**.
4. In War Thunder: *Single missions > User missions > "Map Writer - ..."*.

Full steps are in [docs/INSTALL.md](docs/INSTALL.md); every page is explained in
[docs/USER_GUIDE.md](docs/USER_GUIDE.md).

## Is this safe to use?

The tool writes files into two places War Thunder provides for player-made content, the
`UserMissions` folder and the `content\pkg_local` folder, and, for the Real modules option, one small
file of its own into the game's `config` folder. It does not touch the game's own files, does
not read or change the game's memory and does not send key presses or clicks to the game. Everything
it makes is for single-player user missions.

Missions made with it have been played with the anti-cheat switched on without any problem. If you want
to be extra careful, you can still switch the anti-cheat off in the War Thunder launcher while you play
these missions, and back on before you play online. The Real modules file is read by the game at every
start and has not been tested in online battles; switch the option off and press Apply before you play
online if you want to be careful. The details, including exactly which files are
written and what we do not know, are in [docs/SAFETY.md](docs/SAFETY.md).

## Documentation

- [Installation and updating](docs/INSTALL.md)
- [User guide](docs/USER_GUIDE.md)
- [Safety, anti-cheat and what the tool touches](docs/SAFETY.md)
- [FAQ and troubleshooting](docs/FAQ.md)
- [Running from source, building the EXE and refreshing the data](docs/BUILDING.md)
- [Changelog](CHANGELOG.md)

## What is in this repository

| Path | What it is |
|---|---|
| `map_writer.py` | The main program: window, map page, mission writer |
| `data/*.py` | One module per page or feature (ground battle, air battle, customization, support aircraft...) |
| `data/*.json`, `data/shell_icons/`, `data/flags/` | Lookup tables and small pictures the pages use |
| `data/*.pack`, `data/shell_anims/` | The map data, shell data and penetration clips |
| `dev/` | Tools for maintaining the project: data generators, the after-update guide, the EXE patcher, tests |
| `docs/` | The documentation |

## Bugs and ideas

Open an [issue](https://github.com/daniel8hun/Project-Thunderhead/issues). Say what you did, what you expected and what happened, and
add a screenshot. Attach `app log.txt` from the folder next to the EXE; for a Ground Battle, also attach
the newest file from the `Battle logs` folder there.

## Status

Tested with War Thunder 2.63 ("Spectre 35") and Ask3lad Test Drive 3.0.0-alpha.26. After a game update some vehicle data can be out of date until
this repository is updated; the tool tells you when its data is older than your game. Create your battles
again after a game update: a saved battle keeps the routes and vehicle data of the day it was made.

Creating a battle takes a while, depending on the mode and the map: usually 5 to 15 seconds, on a few maps
with a lot of water up to two minutes.

## Licence

[PolyForm Noncommercial 1.0.0](LICENSE.md). In short: you may use, change and share this tool and its
code for any noncommercial purpose, as long as you keep the licence and the copyright notice, which
credits this project as the source. You may not sell it, or sell a modified copy, or charge for access
to one. The licence text is what counts, not this summary.

## Disclaimer

This is a fan-made tool provided as is, without warranty. You use it at your own risk and are
responsible for following Gaijin's terms for your account.
