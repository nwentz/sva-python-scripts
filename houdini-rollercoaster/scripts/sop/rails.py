"""SOP: two steel rails swept along the shared frames."""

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
segments = int(geometry["rail_segments"])
color = tuple(geometry["rail_color"])

geo = hou.pwd().geometry()
track = hou.pwd().inputs()[0].geometry()
material = fg.material_attrib(geo)
a_color = fg.color_attrib(geo)
rail_material = "/obj/materials/rail"

for sign in (-1.0, 1.0):
    centers, tangents, ups, sides = [], [], [], []
    for point in track.points():
        position = fg.v3(point.position())
        up = fg.v3(point.attribValue("up"))
        side = fg.v3(point.attribValue("side"))
        centers.append(position + side * (sign * gauge * 0.5) + up * height)
        tangents.append(fg.v3(point.attribValue("tangent")))
        ups.append(up)
        sides.append(side)
    fg.add_tube_path(geo, centers, tangents, ups, sides, radius,
                     rail_material, material, color, a_color, segments)

geo.addAttrib(hou.attribType.Global, "rail_count", 2)
