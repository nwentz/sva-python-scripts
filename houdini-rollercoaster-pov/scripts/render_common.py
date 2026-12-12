"""Shared render helpers: match cut, encode, and render-folder cleanup.

The underground return is a long, dark tunnel that adds no useful motion to
either video.  Both projects therefore present a shortened timeline: ride up
to the tunnel entrance, then match-cut straight to the tunnel exit climb.
The two frames at the cut are almost identical (same dark tunnel walls and
direction), so the jump reads as continuous motion.

The .hip motion model is untouched -- only the *presented* frames are chosen.
"""

import os
import shutil
import subprocess

# Source frames: keep 1..CUT_BEFORE, then CUT_AFTER..end.  Chosen by measuring
# the pixel difference between tunnel-entry and tunnel-exit frames in both
# videos; 493 -> 810 is the closest match (POV diff ~4, overview ~1).
CUT_BEFORE = 493
CUT_AFTER = 810


def presentation_frames(end_frame):
    """Source frame numbers to present, in order, with the dark middle cut."""
    if end_frame < CUT_AFTER:
        return list(range(1, end_frame + 1))
    return list(range(1, CUT_BEFORE + 1)) + list(range(CUT_AFTER, end_frame + 1))


def render_chunks(rop, end_frame, verbose=True):
    """Render the source frames in one pass.

    Calling opengl ROP's render() twice in the same hython process segfaults in
    Houdini 22, so render the full source range once and let assemble() select
    the presented frames from the PNG sequence.
    """
    import time
    print("RENDER frames 1-%d" % end_frame)
    t0 = time.time()
    rop.render(frame_range=(1, end_frame), verbose=verbose)
    print("RENDER DONE in %.1f s" % (time.time() - t0))


def assemble(render_dir, frames, temp_dir):
    """Copy selected frames into a sequential frame.%04d.png sequence."""
    if os.path.isdir(temp_dir):
        shutil.rmtree(temp_dir)
    os.makedirs(temp_dir)
    for index, source in enumerate(frames, start=1):
        src = os.path.join(render_dir, "frame.%04d.png" % source)
        dst = os.path.join(temp_dir, "frame.%04d.png" % index)
        shutil.copyfile(src, dst)
    return temp_dir


def encode(temp_dir, output, fps, start=1):
    """Encode the assembled PNG sequence to mp4 (libx264 if available)."""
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
    count = len([f for f in os.listdir(temp_dir) if f.endswith(".png")])
    command = [
        ffmpeg, "-y", "-framerate", str(fps), "-start_number", str(start),
        "-i", os.path.join(temp_dir, "frame.%04d.png").replace("\\", "/"),
        "-frames:v", str(count),
    ] + video_args + ["-pix_fmt", "yuv420p", output]
    subprocess.run(command, check=True)
    print("VIDEO -> %s (%d frames)" % (output, count))


def cleanup(render_dir):
    """Delete generated render frames so the folder never grows."""
    removed = 0
    for name in os.listdir(render_dir):
        if name.startswith("frame.") and name.endswith(".png"):
            os.remove(os.path.join(render_dir, name))
            removed += 1
    print("CLEANUP removed %d frames from %s" % (removed, render_dir))
