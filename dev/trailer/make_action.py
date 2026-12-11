"""Project Thunderhead - action trailer draft 4 (1 Dec, no nuke shots - Thunderhead has no nukes). Cut to 2KE Velours - PSL (slowed + reverb), Dani's pick.
Music map (measured): quiet build 0-19.07, drop 19.07 (beat 1.184 s), breakdown 57-75.3 with hits 61.09 / 66.13 /
71.15, second drop 75.3 = title slam."""
import subprocess, os
U, AT = "/mnt/user-data/uploads/", "/mnt/user-data/attachments/d0e5bad1-3d19-518b-89a2-9ef219de3817/"
SRC = {"I": U + "I_m_back___.mp4", "V": U + "2KE_Velours_-_PSL__Slowed___Reverb_.mp4",
       "H": AT + "67c9fee3-Horten_Ho-229_Edit_War_Thunder_ECLIPSER_-_ULTRA_SLOWED.mp4",
       "C": AT + "96992216-War_Thunder_Test_Drive_Cat__Mouse_Except_the_cats_claws_arent_long_enough.mp4",
       "M": AT + "36ad2ded-MiG-29SMT_Su-30SM_Edit_Blue_Fun_Pattern_2.mp4",
       "A": U + "War_Thunder_2026_11_30_-_19_35_10_03.mp4", "F": U + "Video_Project_16.mp4"}
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf"
FL = "/usr/share/fonts/truetype/dejavu/DejaVuSans-ExtraLight.ttf"
B, DROP, DROP2 = 1.184, 19.07, 75.3
GRADE = "eq=contrast=1.12:saturation=1.08:gamma=0.97,vignette=PI/5"
segs = []  # (kind, ...)


def shot(src, start, dur, slow=1.0, flash=False, text=None):
    segs.append(("shot", src, start, dur, slow, flash, text))


def card(dur, line1, line2=None, size=110):
    segs.append(("card", dur, line1, line2, size))


# --- cold open (quiet build, 0 - 19.07)
shot("C", 1.0, 5.0, text="SOMEWHERE ABOVE THE FRONT")
shot("V", 4.0, 4.5)
shot("H", 84.0, 3.6)
shot("I", 152.0, 3.4)
card(DROP - 16.5, "THE STORM IS COMING.", size=90)
# --- drop: beat-cut montage (19.07 - 56.96 = 32 beats)
mont = [("A", 25.0, 2), ("M", 8.0, 1), ("M", 16.0, 1), ("V", 60.0, 2), ("F", 489.5, 2), ("V", 32.0, 1), ("V", 64.0, 1),
        ("A", 89.5, 1), ("M", 52.0, 1), ("M", 40.0, 2), ("A", 140.2, 2), ("M", 84.0, 1), ("F", 181.0, 2), ("V", 96.0, 1),
        ("I", 144.0, 2), ("M", 92.0, 1), ("A", 101.0, 1), ("F", 769.5, 2), ("V", 108.0, 1), ("M", 120.0, 1), ("V", 72.0, 1),
        ("M", 104.0, 1), ("M", 100.0, 1), ("A", 122.0, 1)]
assert sum(b for *_, b in mont) == 32, sum(b for *_, b in mont)
for k, (s, st, beats) in enumerate(mont):
    shot(s, st, beats * B, flash=(k == 0))
# --- breakdown (56.96 - 75.3): slow motion, word slams on the hits
shot("V", 84.0, 61.09 - (DROP + 32 * B), slow=2.0)
card(1.2, "GROUND BATTLES.")
shot("F", 370.0, 66.13 - 61.09 - 1.2, slow=2.0)
card(1.2, "LOW PASSES.")
shot("V", 63.5, 71.15 - 66.13 - 1.2, slow=2.0)
card(1.2, "DOGFIGHTS.")
shot("M", 132.0, DROP2 - 71.15 - 1.2, slow=2.0)
# --- title slam + button
card(4.8, "PROJECT THUNDERHEAD", "ground battles for War Thunder test drives  -  offline, solo", size=120)
shot("H", 88.0, 3.5)
END = 1.0  # black tail

out = []
for i, sg in enumerate(segs):
    o = "seg/%02d.mp4" % i
    if sg[0] == "shot":
        _, s, st, d, slow, flash, text = sg
        vf = "scale=1920:1080:flags=lanczos,unsharp=5:5:0.5"
        if slow > 1:
            vf = "setpts=%.2f*PTS,minterpolate=fps=30:mi_mode=blend," % slow + vf
        vf += ",fps=30," + GRADE
        if flash:
            vf += ",fade=t=in:st=0:d=0.35:color=white"
        if text:
            vf += (",drawtext=fontfile=%s:text='%s':x=(w-tw)/2:y=h*0.78:fontsize=54:fontcolor=white:shadowcolor=black@0.7:"
                   "shadowx=3:shadowy=3:alpha='if(lt(t,0.6),t/0.6,if(gt(t,%.2f),(%.2f-t)/0.6,1))'" % (FB, text, d - 0.6, d))
        cmd = ["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % st, "-t", "%.3f" % (d / slow + 0.1), "-i", SRC[s], "-an",
               "-vf", vf, "-t", "%.3f" % d]
    else:
        _, d, l1, l2, size = sg
        vf = ("drawtext=fontfile=%s:text='%s':x=(w-tw)/2:y=(h-th)/2-%d:fontsize=%d:fontcolor=white:"
              "alpha='if(lt(t,0.08),t/0.08,if(gt(t,%.2f),(%.2f-t)/0.25,1))'" % (FB, l1, 40 if l2 else 0, size, d - 0.25, d))
        if l2:
            vf += (",drawtext=fontfile=%s:text='%s':x=(w-tw)/2:y=h/2+70:fontsize=40:fontcolor=white@0.85:"
                   "alpha='min(1,max(0,(t-0.5)/0.6))'" % (FL, l2))
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=1920x1080:r=30:d=%.3f" % d, "-vf", vf]
    subprocess.run(cmd + ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-r", "30", o],
                   check=True)
    out.append(o)
open("seg/list.txt", "w").write("".join("file '%s'\n" % os.path.basename(o) for o in out))
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "seg/list.txt", "-c", "copy", "video.mp4"], check=True)
total = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", "video.mp4"],
                             capture_output=True, text=True).stdout)
# music + a deep boom under the title slam
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "video.mp4", "-i", SRC["V"],
                "-f", "lavfi", "-i", "sine=f=42:d=3,volume=1.6,afade=t=out:st=0.2:d=2.8",
                "-filter_complex",
                "[1:a]atrim=0:%.2f,afade=t=out:st=%.2f:d=3[m];[2:a]adelay=%d|%d,apad[b];[m][b]amix=inputs=2:duration=first:normalize=0[a]"
                % (total, total - 3, DROP2 * 1000, DROP2 * 1000),
                "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", "%.2f" % total,
                "thunderhead_trailer_v4.mp4"], check=True)
print("total", round(total, 2), "title at", round(sum(s[3] if s[0] == "shot" else s[1] for s in segs[:-2]), 2))
