# Installation

## What you need

- Windows 10 or 11
- War Thunder, installed through Steam or the Gaijin launcher
- [Ask3lad Test Drive 3.0](https://github.com/ask3lad/wt-testdrive3), installed and run at least once

## Install

1. Unzip the whole release folder into the folder that holds your `Ask3lad Test Drive 3.0` folder, so
   the two sit side by side (for example both on your Desktop). The tool reads the vehicle database from
   there and says so if it can't find it. If Ask3lad's app is installed somewhere else, use the
   **Find Ask3lad's App...** button on the Support Loadout page and pick its folder once.
2. Don't put it inside `Program Files`, and keep the `data` folder next to the EXE.
3. Double-click `Project Thunderhead.exe`.
   Windows SmartScreen may say "Windows protected your PC" because the EXE is not signed. Click
   *More info > Run anyway*.
4. Check the War Thunder folder shown at the top. It is found automatically for the usual Steam and
   Gaijin installs. If not, browse to the folder that contains `UserMissions`.

## First mission

1. In Ask3lad Test Drive, pick a vehicle and press **Apply** for Ground, Air or Naval.
2. In the tool, open **Map Writer**, pick a map, click where you want to spawn, press **Create mission**.
3. In War Thunder: *Single missions > User missions > "Map Writer - ..."*.

## Updating

Unzip the new release over the old folder and replace the files. Your settings
(`mapwriter_settings.json`, `loadout_fixer_settings.json`) and your missions are kept.

After a War Thunder update, wait for a release that says it supports the new game version if the tool
warns that its data is older than your game. Missions you already built keep working.

## Uninstalling

1. In the tool, open **Customization** and press **Reset to stock...** to take its changes off your
   ground vehicle and support aircraft.
2. Delete the tool's folder.
3. Delete `War Thunder\UserMissions\Ask3lad_MapWriter` to remove the missions it made.

Pressing **Apply** in Ask3lad Test Drive also rewrites the vehicle files from scratch, which removes
anything this tool added to them.
