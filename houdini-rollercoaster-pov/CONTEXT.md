# Session context — Rollercoaster POV

Use this file to continue work on the POV project on a different PC. The
overview project has its own `CONTEXT.md` in `../houdini-rollercoaster`.

## 1. Where things live

| Item | Value |
|---|---|
| POV project | `C:\Users\nwentz\Downloads\houdini-rollercoaster-pov` |
| Base overview project | `C:\Users\nwentz\Downloads\houdini-rollercoaster` |
| Git repo | `C:\Users\nwentz\Documents\sva-python-scripts` |
| Branch | `A8-Research-Project-2` |
| Houdini | 22.0.368, `C:\Program Files\Side Effects Software\Houdini 22.0.368\bin\hython.exe` |
| ffmpeg | `C:\Program Files\Adobe\Adobe Substance 3D Stager\ffmpeg.exe` (`libopenh264`; no `libx264`) |

Set `RC_PROJECT_ROOT` to this folder when loading a `.hip` from a new hython
process so the Python SOPs find `config/track.json` relative to the project.

## 2. What the POV scene is

`hip/rollercoaster_pov.hip` is built by `scripts/build.py` (base scene, copied
from the overview project, with the SOPs shared byte-for-byte) followed by
`scripts/build_pov.py`, which adds `pov_camera` keyframed on every frame.
The camera samples the same centreline, shared frames and motion model as the
train: it sits at the rider's eye height (`position + up*1.10 + tangent*0.25`)
and rolls with the track, including both vertical loops. The train, speed
graph, track centreline and HUD objects are excluded from both renderers so
nothing floats in front of the lens.

Reproduction:

```powershell
$PY = "C:\Program Files\Side Effects Software\Houdini 22.0.368\bin\hython.exe"
& $PY scripts/build.py
& $PY scripts/build_pov.py            # POV_TEST_FRAMES=n for a short test
& $PY scripts/render_pov.py --all --encode
```

`build_pov.py` unwraps Euler angles across frames to avoid 360 deg jumps;
a reported 90 deg step at gimbal lock (ry ~ -90) is only a representation
change -- the rendered orientation is continuous.

## 3. Shared model (identical in both projects)

- Route from `config/track.json`: straights, two horizontal turns, two
  vertical loops, then a powered underground `return` segment that closes
  the circuit at the exact first control point (0, 28.8, 0).
- `control_points.py` carries `in_loop` and `in_return` flags; the spline is
  resampled at 0.35 m (2016 points, 705.384 m total).
- `speed_model.py` integrates `E = 0.5*(1+k)v² + gh` with rolling resistance
  and quadratic drag; the powered return is driven at a constant 28 m/s,
  eased to v0 = 4 m/s over the last 12 m so the seam gap is one frame.
- `frames.py` parallel-transports `up`, blends the loop curvature normal and
  bank over metres, and spreads a tangent/roll correction across the return
  so first and last poses match (seam error 0 m position, 0.12 deg up).
- `cart_motion.py` snaps one physical lap to exactly 831 frames at 24 fps
  (34.625 s) and wraps time/distance forever. `validate.py` treats powered
  return points separately so they do not count as stalls or energy errors.
- `tunnel.py` sweeps a dark tube around the return: invisible in the overview
  shot, a brief tunnel ride in the POV.

Validation (both projects): PASS — 0 stalls, 16 clamped bank points, max bank
57.76 deg, energy error 2.0e-05. Peak g 20.62 occurs only inside the hidden
return, never in the visible ride.

## 4. Camera-specific facts

- The overview project's camera is locked to fixed values; the POV base
  scene's overview camera uses a computed framing (rendered with `pov_camera`
  instead). Do not try to make them match -- the POV hip only renders the POV
  camera.
- The last POV keyframe (831) is one frame before the wrap; the wrap to frame
  1 is one normal frame step at launch speed, so the seam diff is ~7-9 (same
  as any other frame), not a teleport.
- The rails are stitched ring-to-ring (`add_rectangular_sweep`) so there are
  no exposed box ends at loop/bank transitions. `poly.setIsClosed(True)` is
  essential: open polygons render as wire cages.

## 5. Match cut and render hygiene

The dark middle of the return is skipped in the *presented* video via
`render_common.py` (shared with the overview project):

- `presentation_frames()` keeps source frames 1-493 (ride up to the tunnel
  entrance) then jumps to 810-831 (tunnel exit climb): 515 frames, 21.46 s.
- The 493 -> 810 pair was chosen by pixel diff (POV ~4.4, essentially the
  same dark tunnel view), so the cut reads as continuous motion.
- The `.hip` is untouched; only the presented sequence changes.
- `render_common.render_chunks()` renders the full source range in one pass
  (a second `rop.render()` call in the same hython process segfaults), then
  `assemble()` selects the 515 presented frames into `render_cut/` for
  encoding. `render_pov.py --full` bypasses the cut for debugging.
- `render_common.cleanup()` deletes all `frame.*.png` from `render/` after
  encoding (only with `--encode`; single stills are kept), so the folder never
  accumulates PNGs.
- The speed graph is back in the POV as a camera-locked HUD: `build_pov.py`
  keyframes its world transform every frame from the same camera basis, 2 m
  in front of the lens, scaled to 30% of the frame width with the panel centre
  at 82%/10% of the frame -- tucked into the **upper-right corner**, clear of
  the rails below. The fit MUST use the camera's real aperture (41.42 mm) and
  the vertical half-angle (aperture/2 * resy/resx / focal); hardcoded 36 mm or
  horizontal tan misplaces/mis-sizes the inset. Panel spans x 849-1218, y
  28-138; data spans x 887-1212, y 43-116 (fully inside). `speed_graph.py`
  uses 9%/30% padding with in-panel ticks so the trace fits its box. Fill,
  frame and plot share almost the same local z (0.01/0.011); the old 0.1 m gap
  caused perspective parallax that pushed the trace outside the box. The panel
  keeps its original dark colour (0.04/0.09/0.15, emit 0.7). Only the train and
  diagnostic centreline are hidden now.
- `frames.py` keeps the track upright outside loops/return, restoring supports
  after the second loop (36 towers) in the overview scene.

Current video: `rollercoaster_pov.mp4`, 515 frames, 24 fps, 1280x720, 21.46 s.

## 6. Mistakes not to repeat

- `add_poly()` must use closed polygons; open ones render as wireframe.
- The OpenGL ROP `picture` parameter must not be set manually in one-off
  scripts (`$F4` is eaten); call `rop.render(frame_range=...)` and leave it.
- Mantra camera background images render white in Houdini 22; use the OpenGL
  `bgimage` (overview) or a plain background.
- Bundled ffmpeg builds cannot decode mp4; use the Substance 3D Stager build
  for encoding and OpenCV for inspection.
- The return's tight curvature produces ~20 g, but only underground; do not
  "fix" it by changing the visible ride.
