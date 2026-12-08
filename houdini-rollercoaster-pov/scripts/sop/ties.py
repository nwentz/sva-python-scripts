"""SOP: cross ties placed at even distances along the shared frames."""

import bisect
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
spacing = float(geometry["tie_spacing"])
color = tuple(geometry["tie_color"])

geo = hou.pwd().geometry()
track = hou.pwd().inputs()[0].geometry()
geo.clear()  # drop the merged reference polyline
material = fg.material_attrib(geo)
a_color = fg.color_attrib(geo)
tie_material = "/obj/materials/tie"
points = track.points()
distances = [point.attribValue("dist") for point in points]
length = track.floatAttribValue("L")

placed = 0
distance = spacing * 0.5
while distance < length:
    i = max(0, bisect.bisect_left(distances, distance) - 1)
    i = min(i, len(points) - 1)
    point = points[i]
    position = fg.v3(point.position())
    tangent = fg.v3(point.attribValue("tangent"))
    up = fg.v3(point.attribValue("up"))
    side = fg.v3(point.attribValue("side"))
    center = position + up * (
        float(geometry["rail_height"]) - float(geometry["tie_thickness"]) * 0.5
    )
    fg.add_box(
        geo, center, tangent, up, side,
        float(geometry["tie_depth"]), float(geometry["tie_width"]),
        float(geometry["tie_thickness"]), tie_material, material,
        color, a_color,
    )
    placed += 1
    distance += spacing

geo.addAttrib(hou.attribType.Global, "tie_count", placed)
