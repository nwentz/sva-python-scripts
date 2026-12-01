"""SOP: arc length + energy-based speed at every point.

    v^2 = v0^2 + 2*g*(h0 - h) - 2*c*d

d is the real cumulative distance along the resampled centreline. A point with
v^2 <= 0 is a stall and is painted red by the validation SOP.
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

constants = rc_config.load()["constants"]
geo = hou.pwd().geometry()
points = geo.points()

# Cumulative arc length of the resampled polyline.
distances = []
total = 0.0
previous = None
for point in points:
    position = point.position()
    if previous is not None:
        total += (position - previous).length()
    distances.append(total)
    previous = position

a_dist = geo.addAttrib(hou.attribType.Point, "dist", 0.0)
a_height = geo.addAttrib(hou.attribType.Point, "height", 0.0)
a_v2 = geo.addAttrib(hou.attribType.Point, "v2", 0.0)
a_speed = geo.addAttrib(hou.attribType.Point, "speed", 0.0)

for point, distance in zip(points, distances):
    height = point.position().y()
    v2 = (
        constants["v0"] ** 2
        + 2.0 * constants["g"] * (constants["h0"] - height)
        - 2.0 * constants["friction"] * distance
    )
    point.setAttribValue(a_dist, distance)
    point.setAttribValue(a_height, height)
    point.setAttribValue(a_v2, v2)
    point.setAttribValue(a_speed, math.sqrt(v2) if v2 > 0.0 else 0.0)

geo.addAttrib(hou.attribType.Global, "L", total)
geo.addAttrib(hou.attribType.Global, "g", float(constants["g"]))
geo.addAttrib(hou.attribType.Global, "v0", float(constants["v0"]))
geo.addAttrib(hou.attribType.Global, "h0", float(constants["h0"]))
geo.addAttrib(hou.attribType.Global, "friction", float(constants["friction"]))
