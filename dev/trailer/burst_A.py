"""Full Send + rapid-fire image bursts (2 Dec, Dani): three 2-beat drop shots become 8 flashes each (1/4 beat),
everything else is the exact same segment files + the same audio.
Usage: python3 burst_A.py <tool_dir> <vehicle_dir> <out.mp4>"""
import glob, os, subprocess, sys

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "make_pinky.py")).read().split("\nfor v in (sys.argv")[0])
TOOL, VEH, OUT = sys.argv[1:4]
tool = sorted(glob.glob(os.path.join(TOOL, "*.png")))
veh = sorted(glob.glob(os.path.join(VEH, "*.png")) + glob.glob(os.path.join(VEH, "*.jpg")))
c = build("A")
items = sorted(c.items, key=lambda x: x[0])
V = {os.path.basename(v)[:3]: v for v in veh}   # v00 burning tank, v01 dogfight, v02 Zero, v03 bomber + SPAA,
T = {os.path.basename(t)[:3]: t for t in tool}  # v04 Vulcan, v05 Stuka + tank, v06 air battle, v07 tank + fighters,
# v08 tank + bomber, v09 Hind + tank, v11 Cobras + Abrams; t00 MW map, t01 GB, t02 MW, t03 AB, t04 Damage,
# t05 GB preview, t06 Loadout Fixer, t08 Customization
BURSTS = {12: [T[k] for k in ("t00", "t02", "t05", "t01", "t03", "t04", "t06", "t08")],
          26: [V[k] for k in ("v05", "v01", "v07", "v04", "v02", "v08", "v03", "v06")],
          42: [T["t05"], V["v09"], T["t00"], V["v11"], T["t01"], V["v00"], T["t03"], V["v09"]]}
assert all(len(b) == 8 for b in BURSTS.values())

files = [l.split("'")[1] for l in open("seg_A/list.txt")]
for k, imgs in BURSTS.items():
    o0 = c.out(B(k))
    n = next(i for i, it in enumerate(items) if abs(it[0] - o0) < 1e-6)
    f0 = round(o0 * FPS)
    parts = []
    for j, img in enumerate(imgs):  # flash j covers [B(k) + j*P/4, B(k) + (j+1)*P/4], frame-rounded on the global grid
        a, b = round(c.out(B(k) + j * P / 4) * FPS), round(c.out(B(k) + (j + 1) * P / 4) * FPS)
        p = "seg_A/burst%d_%d.mp4" % (k, j)
        # quick punch-in (6% -> 0%) on each flash, same grade as the footage
        vf = ("scale=2036:1145,crop=1920:1080:'(iw-1920)/2':'(ih-1080)/2',zoompan=z='1.06-0.06*on/%d':d=%d:s=1920x1080:fps=30,%s"
              % (b - a, b - a, GRADE))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-i", img, "-vf", vf, "-frames:v", str(b - a),
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-r", "30", p], check=True)
        parts.append(p)
    open("seg_A/burst%d.txt" % k, "w").write("".join("file '%s'\n" % os.path.basename(p) for p in parts))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "seg_A/burst%d.txt" % k, "-c", "copy",
                    "seg_A/burst%d.mp4" % k], check=True)
    print("burst at %.2f s replaces %s (%d frames)" % (o0, files[n], round(c.out(B(k + 2)) * FPS) - f0))
    files[n] = "burst%d.mp4" % k
open("seg_A/list_burst.txt", "w").write("".join("file '%s'\n" % f for f in files))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "seg_A/list_burst.txt", "-c", "copy",
                "seg_A/video_burst.mp4"], check=True)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "seg_A/video_burst.mp4", "-i", "thunderhead_pinky_A_comingsoon.mp4",
                "-map", "0:v", "-map", "1:a", "-c", "copy", OUT], check=True)
