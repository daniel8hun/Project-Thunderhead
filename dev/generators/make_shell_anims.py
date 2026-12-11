"""Usage: make_shell_anims.py <War Thunder\\video\\shells_animations> <out folder (data\\shell_anims)>

The game's shell clips (*.ivf: AV1 video, 800x200, 3-12 s) as GIFs for the Ammo page's hover card (shell_card.py):
320 px wide, 12 pictures a second, 96 colours. About 32 MB for the 78 clips of game 2.61.
Needs ffmpeg with an AV1 decoder: pip install imageio-ffmpeg (used here), or put ffmpeg on the PATH.
"""
import glob, os, subprocess, sys

SRC, OUT = sys.argv[1:3]
try:
    import imageio_ffmpeg
    FF = imageio_ffmpeg.get_ffmpeg_exe()
except ImportError:
    FF = "ffmpeg"
os.makedirs(OUT, exist_ok=True)
LOOK = ("fps=12,scale=320:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=96[p];"
        "[b][p]paletteuse=dither=bayer:bayer_scale=4")
for f in sorted(glob.glob(os.path.join(SRC, "*.ivf"))):
    out = os.path.join(OUT, os.path.splitext(os.path.basename(f))[0] + ".gif")
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", f, "-vf", LOOK, out], check=True)
print(len(glob.glob(os.path.join(OUT, "*.gif"))), "clips")
