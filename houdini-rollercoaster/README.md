# Procedural Houdini Rollercoaster

A procedural, physics-based rollercoaster built in Houdini 22.0. The rails, cross ties, steel support towers, trees and three-car train are generated from a small JSON description of the route — hill heights, turn radii and two vertical loops — rather than modeled by hand. The cart's speed comes from an energy model, and its banking comes from the physics of a banked turn.

**Video:** [rollercoaster.mp4](rollercoaster.mp4) — 21.46 s, 1280x720, 24 fps, 515 frames (click to play/download). The track is a closed circuit: a powered, underground return brings the train back to the station, so it loops forever with no visible teleport. A match cut skips the dark middle of the tunnel, so there is no long static gap. Plain overview of the whole ride from an elevated three-quarter camera, with the full track supported.

## What it does

1. **Control points → spline.** Each route segment is a straight (length + height knots), a horizontal turn (radius, sweep, direction, height knots) or a vertical loop (radius + bottom height). A Catmull-Rom spline is passed through the sampled control points. Loop samples carry an `in_loop` flag so support towers skip them, a small lateral offset shifts the exit beside the entry so the descending rail does not cross the approach track, and `loop_vertical_scale` makes the loops taller than they are wide ([`scripts/sop/control_points.py`](scripts/sop/control_points.py)).
2. **Even arc length.** A Resample SOP enforces 0.35 m spacing, so "distance along track" is real distance ([`config/track.json`](config/track.json)).
3. **Physics-based speed.** Total energy per unit mass is `E = ½(1+k)v² + gh`, with wheel inertia ratio `k = 0.08`. Energy is integrated along the track with losses from rolling resistance `μ = 0.012` and quadratic air drag `0.00035 v²`, so the launch speed `v₀ = 4 m/s` at `h₀ = 24 m` is the real speed at the first point. The integrator also checks loop contact and peak g-force ([`scripts/sop/speed_model.py`](scripts/sop/speed_model.py), [`scripts/validate.py`](scripts/validate.py)).
4. **One shared frame set.** Parallel transport (minimal rotation) gives a non-flipping `tangent` / `up` / `side` frame at every point. Physics bank `atan(v²/(g·r))` is rolled about the tangent and clamped to ±60° ([`scripts/sop/frames.py`](scripts/sop/frames.py)). Rails, ties and the cart all read these same attributes, so there is only one source of twist.
5. **Validation paint.** Points with `v² <= 0` (stall) or where the bank clamp was active are painted red; everything else is green ([`scripts/sop/validation.py`](scripts/sop/validation.py)).
6. **Speed graph.** Speed vs distance is built as Houdini geometry, with an orange marker driven by the same motion model as the cart. The plot is drawn on a dark, framed panel docked in the lower-right of the camera frame, so it is legible without overlapping the ride ([`scripts/sop/speed_graph.py`](scripts/sop/speed_graph.py), [`scripts/cart_motion.py`](scripts/cart_motion.py)).
7. **Train animation.** Each frame integrates `ds = v·dt` along the track; a three-car train samples the position and frames at that distance and at trailing offsets ([`scripts/sop/cart.py`](scripts/sop/cart.py)).
8. **Structure and biome.** Steel towers with diagonal lattice bracing are placed at even distances under the banked track. The forest is generated with SideFX Labs' Biome toolset: climate and soil attributes are evolved over a heightfield, then three plant species (broadleaf trees, shrubs and ferns) are scattered by viability and competition and instanced onto low-poly prototypes. Plants near the camera are filtered out so tall trees do not hide the ride ([`scripts/sop/supports.py`](scripts/sop/supports.py), [`scripts/sop/biome_points.py`](scripts/sop/biome_points.py), [`scripts/build.py`](scripts/build.py)).

## Results

See [`reports/validation.md`](reports/validation.md) for the full report. Summary:

- Track length: **705.384 m**, 2016 evenly spaced points, physical lap **34.63 s** (831 frames). The presented video is **21.46 s** (515 frames) after a match cut that skips the dark middle of the underground return.
- No stalls; no applied bank exceeds 60°.
- Energy model matches the stored attribute to within float32 precision (1.5e-5).
- 16 points demanded more than 60° of bank and were clamped. They are painted red on purpose: that is the "looks wrong" diagnostic from the plan. The applied geometry stays inside the limit.

## Directory layout

```
config/track.json          route, constants, geometry, colours and render settings
config/sky.png             blue sky with soft clouds used as the render background
hip/rollercoaster.hip      generated Houdini scene (binary)
reports/validation.md      generated validation report
reports/render.log         full animation render log
render/frame.0001.png ...  rendered PNG sequence (not committed)
rollercoaster.mp4          rendered video linked above
scripts/build.py           builds the whole .hip from the config, frames the ride and docks the graph
scripts/make_sky.py        regenerates config/sky.png with clouds (seeded, requires Pillow)
scripts/rc_config.py       shared config loader
scripts/cart_motion.py     shared motion integration
scripts/frame_geometry.py  mesh builders driven by the shared frames
scripts/validate.py        writes reports/validation.md
scripts/render.py          renders frames and encodes the mp4
scripts/sop/               every procedural SOP as readable Python
```

## Reproduce

Requires Houdini 22.0 (tested with 22.0.368). Adjust `PY` below to your `hython` path.

```powershell
$PY = "C:\Program Files\Side Effects Software\Houdini 22.0.368\bin\hython.exe"

& $PY scripts/make_sky.py                    # regenerate config/sky.png (clouds)
& $PY scripts/build.py                       # rebuild hip/rollercoaster.hip
& $PY scripts/validate.py                    # regenerate reports/validation.md
& $PY scripts/render.py --all --encode       # match-cut render + encode rollercoaster.mp4
                                             # (also deletes render/ PNGs afterwards)
```

Other useful commands:

```powershell
& $PY scripts/render.py --frame 100 --engine mantra   # one high-quality still
& $PY scripts/render.py --frame 100                   # one fast OpenGL frame
```

Changing a hill height or a turn radius in `config/track.json` and re-running `build.py` is all that is needed to remodel the ride. Everything downstream — arc length, speed, banking, rails, ties, cart position and the graph — is recomputed from the same data.

## Licence and rendering notes

- Built and rendered with a Houdini **Education** licence, not Apprentice. Resolution was kept conservative at 1280x720 (well inside Apprentice limits), so the files remain usable if the licence is later changed.
- The animation was rendered with the OpenGL ROP for speed; the scene also contains a Mantra ROP for higher-quality stills. The video is a clean stylised render, not a photorealistic film.
- The blue, cloud-dotted sky is `config/sky.png`, regenerated by `scripts/make_sky.py` and used as the OpenGL ROP background image. Mantra is lit by the physical sky environment light; its camera background stays off because it renders white in Houdini 22. The camera uses a low three-quarter framing that fills the shot with the ride and deliberately overscans it: the track continues past the left and right edges, so the train enters from off-screen and leaves the same way instead of appearing inside the frame. The lower-right corner is reserved for the boxed motion graph.
- The motion graph is a boxed inset docked in the lower-right, sized to fit the current 705 m plot so it is never cut off. Supports cover every non-loop section, including the stretch after the second loop.
- The `render/` PNG sequence is generated output, deleted after each encode and not committed to Git; the `.mp4` is committed so the README link works directly on GitHub.
