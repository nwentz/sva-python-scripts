"""Render the rollercoaster hip and encode an mp4.

Examples:
    hython scripts/render.py --frame 1
    hython scripts/render.py --all --encode
"""

import argparse
import json
import os
import subprocess
import sys
import time

import hou

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\", "/")
HIP_PATH = os.path.join(ROOT, "hip", "rollercoaster.hip").replace("\\", "/")
os.environ["RC_PROJECT_ROOT"] = ROOT

with open(os.path.join(ROOT, "config", "track.json"), "r", encoding="utf-8") as handle:
    cfg = json.load(handle)

parser = argparse.ArgumentParser()
parser.add_argument("--frame", type=int, help="render one frame only")
parser.add_argument("--start", type=int, default=1)
parser.add_argument("--end", type=int, default=0)
parser.add_argument("--all", action="store_true")
parser.add_argument("--encode", action="store_true")
parser.add_argument("--engine", choices=("opengl", "mantra"), default="opengl")
args = parser.parse_args()

hou.hipFile.load(HIP_PATH)
rop = hou.node("/out/" + args.engine)
if rop is None:
    raise RuntimeError("no /out/%s in %s" % (args.engine, HIP_PATH))

if args.frame is not None:
    start = end = args.frame
elif args.all:
    start, end = 1, int(rop.parm("f2").eval())
else:
    start, end = args.start, args.end or int(rop.parm("f2").eval())

print("RENDER frames %d-%d" % (start, end))
t0 = time.time()
rop.render(frame_range=(start, end), verbose=True)
print("RENDER DONE in %.1f s" % (time.time() - t0))

if args.encode:
    render_dir = os.path.join(ROOT, cfg["render"]["output_dir"]).replace("\\", "/")
    output = os.path.join(ROOT, "rollercoaster.mp4").replace("\\", "/")
    candidates = [
        os.environ.get("FFMPEG"),
        "C:/Program Files/Adobe/Adobe Dimension/ffmpeg.exe",
        "ffmpeg",
    ]
    ffmpeg = next((path for path in candidates if path and os.path.isfile(path)), "ffmpeg")
    encoders = subprocess.run(
        [ffmpeg, "-hide_banner", "-encoders"], capture_output=True
    ).stdout
    if b"libx264" in encoders:
        video_args = ["-c:v", "libx264", "-crf", "20"]
    else:
        video_args = ["-c:v", "libopenh264", "-b:v", "3M"]
    command = [
        ffmpeg, "-y", "-framerate", str(cfg["constants"]["fps"]),
        "-start_number", str(start),
        "-i", os.path.join(render_dir, "frame.%04d.png").replace("\\", "/"),
        "-frames:v", str(end - start + 1),
    ] + video_args + ["-pix_fmt", "yuv420p", output]
    subprocess.run(command, check=True)
    print("VIDEO -> %s" % output)
