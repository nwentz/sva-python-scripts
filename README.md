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






## WHAT I SET OUT TO DO

I set out to create a procedural rollercoaster made in Houdini which would be showcased as a video of the scene fully rendered out.




## WHAT I MADE


I had my AI agent make a procedural rollercoaster in Houdini and render two videos. One from an overview perspective and one from a rider of the coaster's perspective. This is a change from what I originally thought of doing as I believe having these two versions diversifies the project and gives it added context from the two different ways of experiencing the ride.




## WHAT I LEARNED

I learned to utilize official documentation of the software I'm working in. In this case, Houdini. I also learned the value of reference images for the project and how much time a single issue can affect the progress of a project. My graph issue in the POV version of my project took way too much time to resolve and cost me time I could have spent further refining my project.




## WHAT DOESN'T WORK YET


The tracks are still a bit bumpy, there could be more loops and a cooler structure to the ride overall, and I think that the realism could be pushed a bit more as well.



## WHAT I'D DO NEXT



I would make a GUI in Houdini where anyone could easily create their own rollercoaster designs as well as apply my project fixes relevant to what I have now.






## YOUTUBE LINK

https://www.youtube.com/watch?v=YGTToyw4yJU
