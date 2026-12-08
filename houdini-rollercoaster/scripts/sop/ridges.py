"""SOP: layered distant forested ridges for aerial perspective.

Three static ridge walls sit far behind the ride.  Each layer is a solid strip
of quads whose top edge is a multi-octave noise silhouette, coloured with an
increasing amount of atmospheric haze toward the back.  In the OpenGL render
these read as the forested horizon behind the coaster, matching the ridges in
config/sky.png and giving the biome a sense of depth.
"""

import math
import os
import sys

import hou

_root = os.environ.get("RC_PROJECT_ROOT") or os.path.dirname(hou.expandString("$HIP"))
_scripts = os.path.join(_root, "scripts").replace("\\", "/")
if _scripts not in sys.path:
    sys.path.insert(0, _scripts)
import rc_config  # noqa: E402
import frame_geometry as fg  # noqa: E402

geometry = rc_config.load()["geometry"]
layers = int(geometry["ridge_layers"])
distance = float(geometry["ridge_distance"])
base_color = tuple(geometry["ridge_color"])

geo = hou.pwd().geometry()
geo.clear()
a_material = fg.material_attrib(geo)
a_color = fg.color_attrib(geo)
material = "/obj/materials/ground"

# The camera sits at negative Z and looks toward +Z (see build.py), so the
# distant ridges are placed on the far (+Z) side of the scene.
span = 900.0
width_samples = 96
segments = 5


def ridge_height(x, phase, amplitude):
    return (amplitude * (
        0.55 * math.sin(x * 0.011 + phase)
        + 0.28 * math.sin(x * 0.027 - phase * 1.7)
        + 0.12 * math.sin(x * 0.061 + phase * 0.6)
        + 0.05 * math.sin(x * 0.13 - phase * 2.1)
    ))


for layer in range(layers):
    depth = distance + layer * 95.0
    amplitude = 14.0 + layer * 7.0
    phase = 1.7 + layer * 2.3
    haze = 0.22 + layer * 0.20
    color = tuple(min(1.0, c * (1.0 - haze) + 0.62 * haze) for c in base_color)
    # The camera looks down from above, so a fixed world height would put the
    # far ridges above the frame. Drop each layer as it recedes to keep the
    # treeline near the horizon instead of turning into a dark ceiling.
    base_y = -18.5 - layer * 14.0
    top = []
    bottom = []
    for i in range(width_samples + 1):
        x = (i / float(width_samples) - 0.5) * span
        y = base_y + 0.25 * ridge_height(x, phase, amplitude)
        top.append(fg.add_point(geo, (x, y, depth), color, a_color))
        bottom.append(fg.add_point(geo, (x, y - 14.0, depth), color, a_color))
    for i in range(width_samples):
        fg.add_poly(geo, [top[i], top[i + 1], bottom[i + 1], bottom[i]], material, a_material)

geo.addAttrib(hou.attribType.Global, "ridge_layers", layers)
