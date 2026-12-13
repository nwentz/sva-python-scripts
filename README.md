# Houdini Rollercoaster

A rollercoaster built by a computer, not modelled by hand. You describe the ride in a text file (hills, turns, loops) and Python builds everything in Houdini: rails, supports, trees, and a train.

- **Plain view:** [`rollercoaster.mp4`](houdini-rollercoaster/rollercoaster.mp4) — a camera watching the whole ride.
- **Rider view:** [`rollercoaster_pov.mp4`](houdini-rollercoaster-pov/rollercoaster_pov.mp4) — the camera sits where a rider's eyes would be, so it feels like you are riding it.

Both are about 21 seconds and loop forever.

## What it does

The train speeds up and slows down from real physics, leans into turns, rides two vertical loops, then returns through an underground tunnel so it never teleports. Trees and grass are scattered around the hillside, cleared near the track. A speed chart sits bottom-right in the plain view, top-right in the rider view.

## Folders

- `houdini-rollercoaster` — plain view: scene, video, scripts.
- `houdini-rollercoaster-pov` — rider view: its own scene and video, same track plus one extra camera script.

Each folder has a `CONTEXT.md` with deeper notes.

## How to run it

You need **Houdini 22** (22.0.368 used). In PowerShell, set the path once (change it if yours differs):

```
$py = "C:\Program Files\Side Effects Software\Houdini 22.0.368\bin\hython.exe"
```

Plain view, then rider view — run each line in order:

```
cd houdini-rollercoaster
& $py scripts\build.py
& $py scripts\validate.py
& $py scripts\render.py --all --encode
cd ..\houdini-rollercoaster-pov
& $py scripts\build.py
& $py scripts\build_pov.py
& $py scripts\render_pov.py --all --encode
```

`build.py` makes the scene, `validate.py` checks it, `render.py` makes the video and cleans up images. For one still frame use `--frame 100` instead of `--all --encode`.

## Changing the ride

Edit `houdini-rollercoaster\config\track.json` (hills, turns, loops as numbers), run `build.py`, and copy the file into the POV folder so both match. Rendering takes a few minutes; videos are 1280x720 at 24 fps.































## YOUTUBE LINK

https://www.youtube.com/watch?v=YGTToyw4yJU
