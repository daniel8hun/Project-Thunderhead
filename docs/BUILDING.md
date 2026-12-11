# Running from source and building

Most people only need the release zip. This page is for running or changing the code.

## Run from source

1. Install [Python 3](https://www.python.org/downloads/) (the releases are built with 3.14) and the two
   libraries the tool uses:

   ```
   py -3 -m pip install pillow zstandard
   ```

2. Clone or download this repository into a folder that sits next to your `Ask3lad Test Drive 3.0`
   folder.
3. Start it:

   ```
   py -3 map_writer.py
   ```

## How the code is laid out

- `map_writer.py` is the main program. It adds `data/` to Python's module path, so every `data/*.py`
  is imported by its plain name.
- Each page or feature is one module in `data/`, for example `ground_battle.py`, `air_battle.py`,
  `skins.py` (the Customization tab), `support_loadout.py`, `support_tuning.py`, `ammo_swap.py`,
  `ammo_overlay.py`, `loadout_fixer.py` and `damage.py`.
- In the packaged EXE, a module in `data/` takes priority over the copy built into the EXE. That means
  a changed `data/*.py` takes effect without rebuilding the EXE. Only a change to `map_writer.py` itself
  needs a rebuild.

## Build the EXE

The EXE is a PyInstaller one-file build:

```
py -3 -m pip install pyinstaller pillow zstandard
py -3 -m PyInstaller --noconfirm --onefile --windowed --name "Project Thunderhead" ^
  --icon data\app.ico --collect-all zstandard --paths data ^
  --hidden-import loadout_fixer --hidden-import air_battle --hidden-import damage ^
  --hidden-import ground_battle --hidden-import skins map_writer.py
```

Keep the finished EXE next to the `data` folder.

## After a War Thunder update

The lookup tables in `data/*.json` and the packs are made from the game's own files, so new vehicles
and weapons need them rebuilt. The tool warns when its data is older than your game; missions and
vehicles that existed before keep working. The steps are in `dev/REFRESH AFTER GAME UPDATE.txt`; the
scripts it uses are in `dev/generators/`.

## Contributing

Bug reports and ideas are welcome as [issues](https://github.com/daniel8hun/Project-Thunderhead/issues). For code changes, open a pull
request and say what you tested in the game: most of this tool can only be checked by loading a mission.
Contributions are accepted under the same [licence](../LICENSE.md).
