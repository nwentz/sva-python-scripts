# Rollercoaster POV

A rider's-eye-view version of the procedural rollercoaster. This is a **separate project folder**: the overview scene, its `.hip` and `rollercoaster.mp4` in `../houdini-rollercoaster` are unchanged.

`hip/rollercoaster_pov.hip` contains a `pov_camera` keyframed on every frame (1–831). It samples the same centreline, shared frames and motion model as the train, so the camera sits at the lead rider's eye height and rolls with the track — including through both loops. The train and speed-graph objects are hidden in this scene so nothing floats in front of the lens. Bank and loop-frame transitions are blended over a few metres, so the camera moves smoothly instead of snapping at turn and loop exits.

**Video:** [rollercoaster_pov.mp4](rollercoaster_pov.mp4) — 21.46 s, 1280×720, 24 fps, 515 frames. The track is a **closed circuit**: a powered, underground return runs from the last visible straight back to the station. A match cut skips the long black middle of its tunnel (source frame 493 → 810: the same dark tunnel view, pixel diff ~4), so only a couple of seconds of tunnel remain. The final sample is exactly the first sample in position, tangent and up vector, so the camera arrives back at the station with the launch speed and the video repeats with no visible teleport at the seam.

The rails are continuous swept beams from the shared frames, so there are no exposed box ends at loop and bank transitions; loop and turn frames are blended over roughly 8 m to keep the camera roll smooth. The motion graph is back as a camera-locked HUD tucked into the **upper-right corner**, clear of the rails; its axes, ticks and speed trace all sit inside the framed panel.

## Reproduce

```powershell
$PY = "C:\Program Files\Side Effects Software\Houdini 22.0.368\bin\hython.exe"

& $PY scripts/build.py        # base scene, copied from the overview project
& $PY scripts/build_pov.py    # adds the keyframed POV camera -> hip/rollercoaster_pov.hip
& $PY scripts/render_pov.py --all --encode   # match-cut render + encode
                                             # (also deletes render/ PNGs afterwards)
```

`build_pov.py` accepts `POV_TEST_FRAMES=n` to build a short camera animation for quick still tests. `render_pov.py` accepts `--frame N`, `--start`, `--end`, `--all`, `--encode` and `--full` (bypass the match cut). See `CONTEXT.md` for the full project context.

The ffmpeg encode uses `libopenh264` because the available bundled builds have no `libx264`.
