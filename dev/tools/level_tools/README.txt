LEVEL TOOLS (13 Dec 2026) - what stands on each Ground map, for dev\generators\make_obstacles.py
Two small Rust programs on the published wt-unpack 0.5.1 library (crates.io, MIT OR Apache-2.0).
They run in Claude's Linux cloud workspace (cargo), not on Windows.

objdump  <levels\<map>.bin> <out.csv>
  Every placed object of a level (RIGz block): layer, model name, x, y, z, x axis (x, y, z),
  z axis (x, y, z), scale. Sweden: 84,923 objects; all 60 Ground maps: 3,829,751.
  Build: put objdump_Cargo.toml as Cargo.toml and objdump_main.rs as src/main.rs, cargo build --release.

risize  <names.txt> <out.tsv> <pack.grp>...
  Size of each wanted model: name, pack, bounding box min x y z, max x y z (model space, metres).
  Packs come from content\base\res (and patch\content\base\res; later packs on the command line win).
  Which pack holds a model: grp_hdr.vromfs.bin (headers of every pack) - 253 packs, 2.1 GB for the
  60 Ground maps.

texdump  <game folder> <out dir> <texture name>...   (16 Dec 2026)
  A texture's top picture as <name>.rgba (8-bit RGBA) + <name>.size ("width height"). For the game's map
  pictures <map>_map and <map>_tankmap: stage content\base\res\locations_maps.dxp.bin into a folder laid out
  like the game's (content/base/res/) and give that folder. dev\generators\make_mapdata.py takes the result.
  Build like the others: texdump_Cargo.toml as Cargo.toml, texdump_main.rs as src/main.rs.

model_sizes.tsv: the result for all 11,672 models used on the 60 Ground maps - 11,530 found; the other 142
  (small stones, bushes, small trees - 3.7 % of the objects) are not in any pack as a placed-object model.
  Rebuild it after a game update that changes buildings. 16 Dec 2026 (game 2.63): + 1,040 models, most of them
  Christmas Cologne's (32 packs, 860 MB; which packs: search the wanted names in grp_hdr.vromfs.bin's files).

An object's footprint = its position + x axis * bbox x + z axis * bbox z (the axes include the scale).
Checked by drawing them over the map pictures (Sweden, Abandoned Factory): they sit on the buildings.
