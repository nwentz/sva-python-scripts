"""SOP: the animated cart, positioned by the same motion model as the graph."""

import bisect
import os
import sys

import hou

_root = os.environ.get("RC_PROJECT_ROOT") or os.path.dirname(hou.expandString("$HIP"))
_scripts = os.path.join(_root, "scripts").replace("\\", "/")
if _scripts not in sys.path:
    sys.path.insert(0, _scripts)
import rc_config  # noqa: E402
import cart_motion  # noqa: E402
import frame_geometry as fg  # noqa: E402

cfg = rc_config.load()
geometry = cfg["geometry"]
fps = float(cfg["constants"]["fps"])

geo = hou.pwd().geometry()
track = hou.pwd().inputs()[0].geometry()
material = fg.material_attrib(geo)
points = track.points()
distances = [point.attribValue("dist") for point in points]

distance = cart_motion.distance_at_frame(track, int(round(hou.frame())), fps)
i = max(0, min(len(points) - 1, bisect.bisect_right(distances, distance) - 1))
point = points[i]
position = fg.v3(point.position())
tangent = fg.v3(point.attribValue("tangent"))
up = fg.v3(point.attribValue("up"))
side = fg.v3(point.attribValue("side"))

body_center = position + up * (
    float(geometry["rail_height"])
    + float(geometry["cart_floor_offset"])
    + float(geometry["cart_height"]) * 0.5
)
fg.add_box(
    geo, body_center, tangent, up, side,
    float(geometry["cart_length"]), float(geometry["cart_width"]),
    float(geometry["cart_height"]), "/obj/materials/cart", material,
)

roof_center = body_center + up * (
    float(geometry["cart_height"]) * 0.5 + float(geometry["cart_roof_height"]) * 0.5
)
fg.add_box(
    geo, roof_center, tangent, up, side,
    float(geometry["cart_length"]) * 0.8, float(geometry["cart_width"]) * 0.9,
    float(geometry["cart_roof_height"]), "/obj/materials/cart_roof", material,
)

wheel_radius = float(geometry["wheel_radius"])
wheel_center = body_center + up * (-float(geometry["cart_height"]) * 0.5 - wheel_radius * 0.3)
for along in (-0.3, 0.3):
    for across in (-0.5, 0.5):
        center = (
            wheel_center
            + tangent * (float(geometry["cart_length"]) * along)
            + side * (float(geometry["cart_width"]) * across)
        )
        fg.add_cylinder(
            geo, center, side, tangent, up, wheel_radius,
            float(geometry["wheel_half_width"]), "/obj/materials/wheel", material,
        )

geo.addAttrib(hou.attribType.Global, "cart_dist", distance)
geo.addAttrib(hou.attribType.Global, "cart_speed", point.attribValue("speed"))
