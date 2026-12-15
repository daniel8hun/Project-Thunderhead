# Installation

## What you need

- Windows 10 or 11
- War Thunder, installed through Steam or the Gaijin launcher
- [Ask3lad Test Drive 3.0](https://github.com/ask3lad/wt-testdrive3), installed and run at least once
- [Python 3.14](https://www.python.org/downloads/windows/), to build the program once, and an internet
  connection for that first build. The finished EXE runs without Python.

## Install

Releases are source only (no installer, no ready-made EXE), so you build the program once from the files.

1. Install **Python 3.14** from [python.org](https://www.python.org/downloads/windows/): pick the
   *Windows installer (64-bit)* of the newest 3.14 version and install it with the default options,
   ticking **Add python.exe to PATH**. The tool is developed and tested on 3.14; Python 3.15 should work
   too, but it hasn't been tested yet.
2. On the repository's page, click **Code > Download ZIP**. Unzip it into the folder that holds your
   `Ask3lad Test Drive 3.0` folder, so the two sit side by side (for example both on your Desktop). The
   tool reads the vehicle database from there and says so if it can't find it. If Ask3lad's app is
   installed somewhere else, use the **Find Ask3lad's App...** button on the Support Loadout page and
   pick its folder once. Don't put it inside `Program Files`.
3. In the unzipped folder, double-click `Build EXE.bat`. The first time, it downloads the build tools
   (PyInstaller and Pillow, plus zstandard on Python older than 3.14). When it says *Done*,
   `Project Thunderhead.exe` is in the folder. If Windows warns before running the .bat file, click
   *More info > Run anyway*.
4. Double-click `Project Thunderhead.exe`, and keep the `data` folder next to it. If nothing happens, your
   antivirus has probably stopped the new EXE: add an exception for the folder.
5. Check the War Thunder folder shown at the top. It is found automatically for the usual Steam and
   Gaijin installs. If not, browse to the folder that contains `UserMissions`.

## First mission

1. In Ask3lad Test Drive, pick a vehicle and press **Apply** for Ground, Air or Naval.
2. In the tool, open **Map Writer**, pick a map, click where you want to spawn, press **Create mission**.
3. In War Thunder: *Single missions > User missions > "Map Writer - ..."*.

## Updating

Download the repository again, copy its files over the old folder (replace the files), and run
`Build EXE.bat` again. Your settings (`mapwriter_settings.json`, `loadout_fixer_settings.json`) and your
missions are kept.

After a War Thunder update, if the tool warns that its data is older than your game, wait for an update
of this repository that says it supports the new game version. Missions you already built keep working.

## Uninstalling

1. In the tool, open **Customization** and press **Reset to stock...** to take its changes off your
   ground vehicle and support aircraft.
2. Delete the tool's folder.
3. Delete `War Thunder\UserMissions\Ask3lad_MapWriter` to remove the missions it made.

Pressing **Apply** in Ask3lad Test Drive also rewrites the vehicle files from scratch, which removes
anything this tool added to them.
