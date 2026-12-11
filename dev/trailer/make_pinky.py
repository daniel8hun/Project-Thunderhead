"""Project Thunderhead trailer - 3 cuts to PINKY SMASH - Acidic (Super Slowed), 2 Dec 2026.
Music map (measured): 97.1 BPM, beat 0.618 s on the grid 9.922 + k*0.618 (first hit 9.92, main drop 19.81,
break 38.35, half-time 60-78, lighter 78-98.9, second drop 98.91, silence 116.1-118.5, slam 118.5 = title,
new grid from 118.5, fade 128-137). Every cut lands on a beat; music is spliced at the energy drop-outs
(38.35 / 78.0 -> 116.05) so the silence + slam always carries the title.
Ends on the title (hard cut, music stops). Usage: python3 make_pinky.py [A B C]"""
import os, subprocess, sys

U, AT = "/mnt/user-data/uploads/", "/mnt/user-data/attachments/d0e5bad1-3d19-518b-89a2-9ef219de3817/"
SONG = AT + "12ae3196-PINKY_SMASH_-_Acidic_Super_Slowed.mp3"
SRC = {"I": U + "I_m_back___.mp4", "V": U + "2KE_Velours_-_PSL__Slowed___Reverb_.mp4",
       "H": AT + "67c9fee3-Horten_Ho-229_Edit_War_Thunder_ECLIPSER_-_ULTRA_SLOWED.mp4",
       "C": AT + "96992216-War_Thunder_Test_Drive_Cat__Mouse_Except_the_cats_claws_arent_long_enough.mp4",
       "M": AT + "36ad2ded-MiG-29SMT_Su-30SM_Edit_Blue_Fun_Pattern_2.mp4",
       "A": U + "War_Thunder_2026_11_30_-_19_35_10_03.mp4", "F": U + "Video_Project_16.mp4"}
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf"
FL = "/usr/share/fonts/truetype/dejavu/DejaVuSans-ExtraLight.ttf"
GRADE = "eq=contrast=1.12:saturation=1.08:gamma=0.97,vignette=PI/5"
P = 0.618
B = lambda k: 9.922 + k * P      # beat grid, song time
S = lambda k: 118.5 + k * P      # grid after the silence
FPS = 30
END = S(6)  # 2 Dec (Dani): hard cut once the name is shown - title held 6 beats, then nothing

# shot pools (no nuke shots: "I" only after 144 s; A / F timestamps from draft 4)
MONT = [("A", 25.0), ("M", 8), ("V", 60), ("M", 16), ("F", 489.5), ("V", 32), ("M", 52), ("A", 89.5), ("V", 64),
        ("M", 40), ("A", 140.2), ("M", 84), ("F", 181), ("V", 96), ("I", 144), ("M", 92), ("A", 101), ("F", 769.5),
        ("V", 108), ("M", 120), ("V", 72), ("M", 104), ("M", 100), ("A", 122), ("H", 84), ("V", 4), ("M", 24),
        ("V", 44), ("M", 12), ("V", 56), ("M", 36), ("I", 152), ("V", 88), ("M", 64), ("H", 60), ("V", 116),
        ("M", 76), ("V", 124), ("M", 132), ("I", 184), ("V", 20), ("M", 48), ("H", 36), ("V", 100), ("M", 56),
        ("V", 76), ("M", 112), ("I", 160), ("V", 132), ("M", 136)]
SLOW = [("V", 84), ("F", 370), ("V", 63.5), ("M", 132), ("H", 88), ("M", 108), ("V", 112), ("C", 136)]
OPEN = [("C", 52), ("H", 84), ("C", 136), ("I", 156), ("H", 64), ("C", 24)]


class Cut:
    def __init__(self, pieces):
        self.pieces, self.items = pieces, []  # music pieces [(a, b)] in song time

    def out(self, t):
        """Song time -> output time (t must fall inside a piece)."""
        o = 0.0
        for a, b in self.pieces:
            if a - 1e-6 <= t <= b + 1e-6:
                return o + t - a
            o += b - a
        raise ValueError(t)

    def shot(self, t0, t1, src, slow=1.0, flash=False, text=None, fade_out=False):
        self.items.append((self.out(t0), self.out(t1) if t1 is not None else None, ("shot", src, slow, flash, text, fade_out)))

    def card(self, t0, t1, l1, l2=None, size=110, o1=None):
        self.items.append((self.out(t0) if o1 is None else o1[0], self.out(t1) if o1 is None else o1[1], ("card", l1, l2, size)))

    def montage(self, t0, beats, pool, start, grid=B, base=None):
        """Cuts on the beat: beats = list of beat counts; grid index base so t0 = grid(base)."""
        k, i = base, start
        for n in beats:
            src = pool[i % len(pool)]
            self.shot(grid(k), grid(k + n), src, flash=(i == start))
            k, i = k + n, i + 1
        return i


def closing(c, mi):
    """Silence -> 'storm' card, slam -> title held 6 beats, hard cut (the video ends on the name)."""
    c.card(116.05, 118.5, "THE STORM IS COMING.", size=90)
    c.card(S(0), END, "PROJECT THUNDERHEAD", "ground battles for War Thunder test drives  -  offline, solo", size=120)


def build(name):
    if name == "A":  # Full Send ~53 s: build, first hit, drop, splice to the silence, title on the slam
        c = Cut([(0.0, B(46)), (116.05, END)])
        c.shot(0.0, B(-11), OPEN[0], text="SOMEWHERE ABOVE THE FRONT")
        c.shot(B(-11), B(-6), OPEN[1]); c.shot(B(-6), B(0), OPEN[3])
        i = c.montage(B(0), [2] * 8, MONT, 0, base=0)                       # 9.92 - 19.81: 2-beat cuts
        c.montage(B(16), [1, 1, 2] * 6 + [1, 1, 2, 1, 1], MONT, i, base=16)  # 19.81 - 38.35 (30 beats), splice
        closing(c, 0)
    elif name == "B":  # Extended ~94 s: first half incl. break + half-time slow-mo feature words
        c = Cut([(0.0, 78.0), (116.05, END)])
        c.shot(0.0, B(-11), OPEN[0], text="SOMEWHERE ABOVE THE FRONT")
        c.shot(B(-11), B(-6), OPEN[1]); c.shot(B(-6), B(0), OPEN[2])
        i = c.montage(B(0), [2] * 8, MONT, 10, base=0)
        i = c.montage(B(16), [2, 1, 1] * 7 + [1, 1], MONT, i, base=16)      # to the break at B(46) = 38.35
        c.card(B(46), B(48), "GROUND BATTLES.")                            # break 38.35 - 39.59
        i = c.montage(B(48), [1, 1, 2] * 4, MONT, i, base=48)               # 39.59 - 49.48
        c.card(B(64), B(65), "LOW PASSES.", size=120)
        i = c.montage(B(65), [1, 1, 2] * 2 + [2], MONT, i, base=65)         # to B(75)
        c.card(B(75), B(76), "DOGFIGHTS.", size=120)
        i = c.montage(B(76), [1, 1, 2, 1, 1, 1], MONT, i, base=76)          # to B(83) = 61.22
        k, j = 83, 0
        while B(k + 4) < 77.95:                                            # half-time: slow-mo, 4 beats each
            c.shot(B(k), B(k + 4), SLOW[j % len(SLOW)], slow=2.0); k, j = k + 4, j + 1
        c.shot(B(k), 78.0, SLOW[j % len(SLOW)], slow=2.0)
        closing(c, 2)
    else:  # C Teaser ~38 s: quiet part, second drop with 1-beat cuts, silence, title
        c = Cut([(B(134), END)])
        c.shot(B(134), B(139), OPEN[4], text="SOMEWHERE ABOVE THE FRONT")
        c.shot(B(139), B(144), OPEN[5])
        c.montage(B(144), [1] * 27, MONT, 20, base=144)                    # 98.91 - 115.6
        c.shot(B(171), 116.05, MONT[47])
        closing(c, 4)
    return c


def render(c, name):
    d = "seg_" + name; os.makedirs(d, exist_ok=True)
    total = c.out(c.pieces[-1][1])
    items = sorted(c.items, key=lambda x: x[0])
    files = []
    for n, (o0, o1, it) in enumerate(items):
        o1 = o1 if o1 is not None else total
        frames = round(o1 * FPS) - round(o0 * FPS)
        dur = frames / FPS
        f = "%s/%02d.mp4" % (d, n)
        if it[0] == "shot":
            _, (s, st), slow, flash, text, fade_out = it
            vf = "scale=1920:1080:flags=lanczos,unsharp=5:5:0.5"
            if slow > 1:
                vf = "setpts=%.2f*PTS,minterpolate=fps=30:mi_mode=blend," % slow + vf
            vf += ",fps=30," + GRADE
            if flash:
                vf += ",fade=t=in:st=0:d=0.3:color=white"
            if fade_out:
                vf += ",fade=t=out:st=%.2f:d=1.6" % (dur - 1.6)
            if text:
                vf += (",drawtext=fontfile=%s:text='%s':x=(w-tw)/2:y=h*0.78:fontsize=54:fontcolor=white:"
                       "shadowcolor=black@0.7:shadowx=3:shadowy=3:alpha='if(lt(t,0.6),t/0.6,if(gt(t,%.2f),(%.2f-t)/0.6,1))'"
                       % (FB, text, dur - 0.6, dur))
            cmd = ["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % st, "-t", "%.3f" % (dur / slow + 0.5), "-i", SRC[s],
                   "-an", "-vf", vf]
        else:
            _, l1, l2, size = it
            vf = ("drawtext=fontfile=%s:text='%s':x=(w-tw)/2:y=(h-th)/2-%d:fontsize=%d:fontcolor=white:"
                  "alpha='if(lt(t,0.06),t/0.06,if(gt(t,%.2f),(%.2f-t)/0.2,1))'" % (FB, l1, 40 if l2 else 0, size,
                                                                  dur if l2 else dur - 0.2, dur))  # title: hard cut
            if l2:
                vf += (",drawtext=fontfile=%s:text='%s':x=(w-tw)/2:y=h/2+70:fontsize=40:fontcolor=white@0.85:"
                       "alpha='min(1,max(0,(t-0.4)/0.5))'" % (FL, l2))
            cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=1920x1080:r=30:d=%.3f" % (dur + 0.5),
                   "-vf", vf]
        subprocess.run(cmd + ["-frames:v", str(frames), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                              "-pix_fmt", "yuv420p", "-r", "30", f], check=True)
        files.append(f)
    open(d + "/list.txt", "w").write("".join("file '%s'\n" % os.path.basename(f) for f in files))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", d + "/list.txt", "-c", "copy",
                    d + "/video.mp4"], check=True)
    # music: the pieces joined with 40 ms crossfades at the splices, boom under the slam, fade out at the end
    fl, parts = [], []
    for n, (a, b) in enumerate(c.pieces):
        fl.append("[1:a]atrim=%.3f:%.3f,asetpts=PTS-STARTPTS[p%d]" % (a, b + (0.04 if n < len(c.pieces) - 1 else 0), n))
        parts.append("[p%d]" % n)
    chain = parts[0]
    for n in range(1, len(parts)):
        fl.append("%s%sacrossfade=d=0.04[x%d]" % (chain, parts[n], n)); chain = "[x%d]" % n
    slam = c.out(S(0)) * 1000
    fl.append("%safade=t=out:st=%.3f:d=0.06[m]" % (chain, total - 0.06))  # hard stop, no click
    fl.append("[2:a]adelay=%d|%d,apad[b]" % (slam, slam))
    fl.append("[m][b]amix=inputs=2:duration=first:normalize=0[a]")
    out = "thunderhead_pinky_%s.mp4" % name
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", d + "/video.mp4", "-i", SONG,
                    "-f", "lavfi", "-i", "sine=f=42:d=3,volume=1.4,afade=t=out:st=0.2:d=2.8",
                    "-filter_complex", ";".join(fl), "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac",
                    "-b:a", "192k", "-t", "%.3f" % total, out], check=True)
    print(name, "total %.2f s, title at %.2f s, %d cuts" % (total, c.out(S(0)), len(files)))


for v in (sys.argv[1:] or ["A", "B", "C"]):
    render(build(v), v)
