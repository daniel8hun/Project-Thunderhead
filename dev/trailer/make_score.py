"""Full Send (final cut: shots, bursts, cards, COMING SOON) re-timed to another song (2 Dec 2026).
Same shot list as thunderhead_pinky_A_burst.mp4; every cut sits on the new song's grid  B(k) = DROP + (k-16)*U.
Music: one continuous stretch [B(-8), B(46)] (cold open 8 units, build 16, drop 30; 2 s fade-in), a beat-aligned
0.3 s crossfade into the 3 units before SLAM (storm card over music), then SLAM (title + COMING SOON) to END.
Usage: python3 make_score.py <name>   (songs in SONGS below)"""
import glob, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "make_pinky.py")).read().split("\nclass Cut")[0])  # SRC, fonts, GRADE, pools, FPS
AT = "/mnt/user-data/attachments/d0e5bad1-3d19-518b-89a2-9ef219de3817/"
SONGS = {  # unit (s), final-chorus/drop downbeat, title hit, end (measured)
    "phoenix": (AT + "7006188a-The_Phoenix_-_Fall_Out_Boy.mp3", 0.870, 193.731, 239.406, 243.33),
    "skillet": (AT + "e07dadc7-Not_Gonna_Die_-_Skillet.mp3", 0.6975, 119.38, 213.11, 213.11 + 6 * 0.6975),
    "track3": (AT + "65fc1b52-_.mp4", 0.743, 102.85, 140.78, 140.78 + 6 * 0.743),
}
name = sys.argv[1]
SONG, U, DROP, SLAM, END = SONGS[name]
# 2 Dec 17:17 (Dani): no mutes - the storm card runs over music: the drop crossfades (on the beat) into the
# stretch that leads to the title hit; the start fades in instead of cutting in mid-bar
GAP, XF, FIN = 3 * U, 0.30, 2.0
B = lambda k: DROP + (k - 16) * U
A0, A1 = B(-8), B(46)                   # first music stretch
L1 = A1 - A0
o = lambda t: t - A0                    # song time -> output time (first stretch)
os_ = lambda t: L1 + GAP + (t - SLAM)   # song time -> output time (after the silence)
TOTAL = os_(END)
TOOL = sorted(glob.glob(HERE + "/../shots/tool/*.png")); VEH = sorted(glob.glob(HERE + "/../img/veh/*.png"))
T = {os.path.basename(p)[:3]: p for p in TOOL}; V = {os.path.basename(p)[:3]: p for p in VEH}
BURST = {12: [T[k] for k in ("t00", "t02", "t05", "t01", "t03", "t04", "t06", "t08")],
         26: [V[k] for k in ("v05", "v01", "v07", "v04", "v02", "v08", "v03", "v06")],
         42: [T["t05"], V["v09"], T["t00"], V["v11"], T["t01"], V["v00"], T["t03"], V["v09"]]}

items = []  # (out0, out1, kind, data)
def shot(k0, k1, src, **kw):
    items.append((o(B(k0)), o(B(k1)), "shot", dict(src=src, **kw)))
# cold open 8 units (3/2/3), same three shots + caption
shot(-8, -5, OPEN[0], text="SOMEWHERE ABOVE THE FRONT"); shot(-5, -3, OPEN[1]); shot(-3, 0, OPEN[3])
# build: 2-unit cuts, drop: 1-1-2 ... - the exact shot order of Full Send; bursts replace units 12, 26, 42
i, k = 0, 0
for n in [2] * 8 + [1, 1, 2] * 6 + [1, 1, 2, 1, 1]:
    if k in BURST:
        items.append((o(B(k)), o(B(k + n)), "burst", dict(imgs=BURST[k], k=k)))
    else:
        shot(k, k + n, MONT[i % len(MONT)], flash=(i in (0, 8)))
    k, i = k + n, i + 1
items.append((L1, L1 + GAP, "card", dict(l1="THE STORM IS COMING.", size=90)))
items.append((os_(SLAM), TOTAL, "title", {}))

d = "seg_" + name; os.makedirs(d, exist_ok=True)
files = []
for n, (a, b, kind, it) in enumerate(items):
    fa, fb = round(a * FPS), round(b * FPS); frames = fb - fa; dur = frames / FPS
    f = "%s/%02d.mp4" % (d, n)
    enc = ["-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-r", "30"]
    if kind == "shot":
        s, st = it["src"]
        vf = "scale=1920:1080:flags=lanczos,unsharp=5:5:0.5,fps=30," + GRADE
        if it.get("flash"):
            vf += ",fade=t=in:st=0:d=0.3:color=white"
        if it.get("text"):
            vf += (",drawtext=fontfile=%s:text='%s':x=(w-tw)/2:y=h*0.78:fontsize=54:fontcolor=white:shadowcolor=black@0.7:"
                   "shadowx=3:shadowy=3:alpha='if(lt(t,0.6),t/0.6,if(gt(t,%.2f),(%.2f-t)/0.6,1))'" % (FB, it["text"], dur - 0.6, dur))
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", "%.3f" % st, "-t", "%.3f" % (dur + 0.5), "-i", SRC[s],
                        "-an", "-vf", vf] + enc + [f], check=True)
    elif kind == "burst":  # 8 flashes, 1/4 unit each, frame-rounded on the global grid, quick punch-in
        parts = []
        for j, img in enumerate(it["imgs"]):
            x0, x1 = round(o(B(it["k"]) + j * U / 4) * FPS), round(o(B(it["k"]) + (j + 1) * U / 4) * FPS)
            p = "%s/b%02d_%d.mp4" % (d, n, j)
            vf = ("scale=2036:1145,crop=1920:1080,zoompan=z='1.06-0.06*on/%d':d=%d:s=1920x1080:fps=30,%s"
                  % (x1 - x0, x1 - x0, GRADE))
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-loop", "1", "-i", img, "-vf", vf] + enc[2:]
                           + ["-frames:v", str(x1 - x0), p], check=True)
            parts.append(p)
        open(f + ".txt", "w").write("".join("file '%s'\n" % os.path.basename(p) for p in parts))
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f + ".txt", "-c", "copy", f],
                       check=True)
    else:
        if kind == "card":
            vf = ("drawtext=fontfile=%s:text='%s':x=(w-tw)/2:y=(h-th)/2:fontsize=%d:fontcolor=white:"
                  "alpha='if(lt(t,0.06),t/0.06,if(gt(t,%.2f),(%.2f-t)/0.2,1))'" % (FB, it["l1"], it["size"], dur - 0.2, dur))
        else:  # title: slams in, subtitle fades in, COMING SOON on the 2nd unit, hard cut
            vf = ("drawtext=fontfile=%s:text='PROJECT THUNDERHEAD':x=(w-tw)/2:y=(h-th)/2-40:fontsize=120:fontcolor=white:"
                  "alpha='min(1,t/0.06)',drawtext=fontfile=%s:text='ground battles for War Thunder test drives  -  offline, solo':"
                  "x=(w-tw)/2:y=h/2+70:fontsize=40:fontcolor=white@0.85:alpha='min(1,max(0,(t-0.4)/0.5))',"
                  "drawtext=fontfile=%s:text='COMING SOON':x=(w-tw)/2:y=h/2+170:fontsize=58:fontcolor=white:"
                  "alpha='min(1,max(0,(t-%.3f)/0.15))'" % (FB, FL, FB, 2 * U))
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=1920x1080:r=30:d=%.3f" % (dur + 0.5),
                        "-vf", vf] + enc + [f], check=True)
    files.append(f)
open(d + "/list.txt", "w").write("".join("file '%s'\n" % os.path.basename(f) for f in files))
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", d + "/list.txt", "-c", "copy", d + "/video.mp4"],
               check=True)
# audio: stretch 1 (fade 0.35 s into silence) + 2.45 s silence + slam .. end (6 ms fade at the cut), boom under the slam
fl = ("[1:a]atrim=%.3f:%.3f,asetpts=PTS-STARTPTS,afade=t=in:st=0:d=%.2f:curve=qsin,aresample=48000,aformat=channel_layouts=stereo[p1];"
      "[1:a]atrim=%.3f:%.3f,asetpts=PTS-STARTPTS,afade=t=out:st=%.3f:d=0.06,aresample=48000,aformat=channel_layouts=stereo[p2];"
      "[p1][p2]acrossfade=d=%.2f:c1=qsin:c2=qsin[m];[2:a]adelay=%d|%d,apad[b];[m][b]amix=inputs=2:duration=first:normalize=0[a]"
      % (A0, A1 + XF, FIN, SLAM - GAP, END, END - SLAM + GAP - 0.06, XF, os_(SLAM) * 1000, os_(SLAM) * 1000))
out = "thunderhead_%s.mp4" % name
subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", d + "/video.mp4", "-i", SONG,
                "-f", "lavfi", "-i", "sine=f=42:d=3,volume=1.4,afade=t=out:st=0.2:d=2.8", "-filter_complex", fl,
                "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", "%.3f" % TOTAL, out], check=True)
print(name, "total %.2f s, drop at %.2f, title at %.2f" % (TOTAL, o(DROP), os_(SLAM)))
