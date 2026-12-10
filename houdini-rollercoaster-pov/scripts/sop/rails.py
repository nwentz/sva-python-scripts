"""SOP: square wooden rails swept along the shared frames.

Each rail is a slim dark timber box, like the running rail and guide rail of
a classic wooden coaster, instead of a round steel tube.
"""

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
gauge = float(geometry["rail_gauge"])
height = float(geometry["rail_height"])
radius = float(geometry["rail_radius"])
color = tuple(geometry["rail_color"])

geo = hou.pwd().geometry()
track = hou.pwd().inputs()[0].geometry()
geo.clear()  # drop the merged reference polyline; keep only the timber rails
material = fg.material_attrib(geo)
a_color = fg.color_attrib(geo)
rail_material = "/obj/materials/rail"

# One continuous swept beam per rail.  The old version laid down a 2 m box at
# every 0.35 m sample; wherever the shared frames twisted through a loop or a
# bank transition the boxes no longer lined up, leaving the jagged "cut off"
# ends that made the ride look broken in the POV.  Stitching a ring-to-ring
# sweep removes those seams entirely.
size = radius * 1.4
for sign in (-1.0, 1.0):
    for lift in (0.0, -0.55):
        centers, ups, sides = [], [], []
        for point in track.points():
            position = fg.v3(point.position())
            up = fg.v3(point.attribValue("up"))
            side = fg.v3(point.attribValue("side"))
            centers.append(position + side * (sign * gauge * 0.5)
                           + up * (height + lift))
            ups.append(up)
            sides.append(side)
        fg.add_rectangular_sweep(geo, centers, ups, sides, size, size,
                                 rail_material, material, color, a_color)

geo.addAttrib(hou.attribType.Global, "rail_count", 4)
