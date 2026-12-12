"""Render the rider POV scene and encode its video.

Examples:
    hython scripts/render_pov.py --frame 100
    hython scripts/render_pov.py --all --encode
"""

import argparse
import json
import os
import shutil
import subprocess
import time

import hou

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\", "/")
HIP_PATH = os.path.join(ROOT, "hip", "rollercoaster_pov.hip").replace("\\", "/")
os.environ["RC_PROJECT_ROOT"] = ROOT
import render_common  # noqa: E402

with open(os.path.join(ROOT, "config", "track.json"), "r", encoding="utf-8") as handle:
    cfg = json.load(handle)

parser = argparse.ArgumentParser()
parser.add_argument("--frame", type=int, help="render one frame only")
parser.add_argument("--start", type=int, default=1)
parser.add_argument("--end", type=int, default=0)
parser.add_argument("--all", action="store_true")
parser.add_argument("--encode", action="store_true")
parser.add_argument("--full", action="store_true",
                    help="render every frame instead of applying the tunnel match cut")
args = parser.parse_args()

hou.hipFile.load(HIP_PATH, suppress_save_prompt=True)
rop = hou.node("/out/opengl")
if rop is None:
    raise RuntimeError("no /out/opengl in %s" % HIP_PATH)

render_dir = os.path.join(ROOT, cfg["render"]["output_dir"]).replace("\\", "/")
os.makedirs(render_dir, exist_ok=True)
final = os.path.join(ROOT, "rollercoaster_pov.mp4").replace("\\", "/")
temp = os.path.join(ROOT, "rollercoaster_pov_tmp.mp4").replace("\\", "/")

if args.frame is not None:
    start = end = args.frame
elif args.all:
    start, end = 1, int(rop.parm("f2").eval())
else:
    start, end = args.start, args.end or int(rop.parm("f2").eval())

use_cut = args.all and args.encode and not args.full
frames = render_common.presentation_frames(end) if use_cut else list(range(start, end + 1))

if use_cut:
    print("MATCH CUT: presenting %d of %d frames (%d -> %d)" %
          (len(frames), end, render_common.CUT_BEFORE, render_common.CUT_AFTER))
    render_common.render_chunks(rop, end)
else:
    print("RENDER POV frames %d-%d" % (start, end))
    t0 = time.time()
    rop.render(frame_range=(start, end), verbose=True)
    print("RENDER DONE in %.1f s" % (time.time() - t0))

if args.encode:
    if use_cut:
        temp_dir = os.path.join(ROOT, "render_cut").replace("\\", "/")
        render_common.assemble(render_dir, frames, temp_dir)
        render_common.encode(temp_dir, final, cfg["constants"]["fps"])
        shutil.rmtree(temp_dir, ignore_errors=True)
    else:
        candidates = [
            os.environ.get("FFMPEG"),
            "C:/Program Files/Adobe/Adobe Substance 3D Stager/ffmpeg.exe",
            "C:/Program Files/Adobe/Adobe Dimension/ffmpeg.exe",
            "ffmpeg",
        ]
        ffmpeg = next((path for path in candidates if path and os.path.isfile(path)), "ffmpeg")
        encoders = subprocess.run([ffmpeg, "-hide_banner", "-encoders"],
                                  capture_output=True).stdout
        video_args = (["-c:v", "libx264", "-crf", "20"] if b"libx264" in encoders
                      else ["-c:v", "libopenh264", "-b:v", "3M"])
        command = [
            ffmpeg, "-y", "-framerate", str(cfg["constants"]["fps"]),
            "-start_number", str(start),
            "-i", os.path.join(render_dir, "frame.%04d.png").replace("\\", "/"),
            "-frames:v", str(end - start + 1),
        ] + video_args + ["-pix_fmt", "yuv420p", temp]
        subprocess.run(command, check=True)
        os.replace(temp, final)
        print("VIDEO -> %s" % final)

# Generated frames are never needed after the mp4 is encoded, but a single
# still render is kept for inspection.
if args.encode:
    render_common.cleanup(render_dir)
