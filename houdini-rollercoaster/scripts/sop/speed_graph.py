"""SOP: speed-vs-distance graph as real Houdini geometry.

Input 0 is the validated track. Output is a polyline (x = distance in metres,
y = speed * scale), axes, and an orange marker driven by the cart motion model.
The input centreline is discarded so only the graph is drawn.
"""

import os
import sys

import hou

_root = os.environ.get("RC_PROJECT_ROOT") or os.path.dirname(hou.expandString("$HIP"))
_scripts = os.path.join(_root, "scripts").replace("\\", "/")
if _scripts not in sys.path:
    sys.path.insert(0, _scripts)
import rc_config  # noqa: E402
import cart_motion  # noqa: E402

cfg = rc_config.load()
graph_cfg = cfg["graph"]
scale = float(graph_cfg["speed_scale"])
tick = float(graph_cfg["axis_tick"])
geo = hou.pwd().geometry()
track = hou.pwd().inputs()[0].geometry()

samples = []
for point in sorted(track.points(), key=lambda p: p.attribValue("dist")):
    samples.append((point.attribValue("dist"), point.attribValue("speed") * scale, 0.0))
length = track.floatAttribValue("L")
y_max = max(s[1] for s in samples) * 1.1
marker_dist = cart_motion.distance_at_frame(
    track, int(round(hou.frame())), float(cfg["constants"]["fps"])
)

geo.clear()
a_cd = geo.addAttrib(hou.attribType.Point, "Cd", (0.0, 0.0, 0.0))
a_material = geo.addAttrib(hou.attribType.Prim, "shop_materialpath", "")


def add_polyline(coords, color):
    points = []
    for xyz in coords:
        point = geo.createPoint()
        point.setPosition(xyz)
        point.setAttribValue(a_cd, color)
        points.append(point)
    line = geo.createPolygon()
    line.setIsClosed(False)
    for point in points:
        line.addVertex(point)
    line.setAttribValue(a_material, "/obj/materials/graph")


add_polyline(samples, (0.2, 0.8, 1.0))
add_polyline([(0.0, 0.0, 0.0), (length, 0.0, 0.0)], (0.7, 0.7, 0.7))
add_polyline([(0.0, 0.0, 0.0), (0.0, y_max, 0.0)], (0.7, 0.7, 0.7))
for value in [i * tick for i in range(1, int(length / tick) + 1)]:
    add_polyline([(value, -1.0, 0.0), (value, 1.0, 0.0)], (0.7, 0.7, 0.7))
add_polyline([(marker_dist, 0.0, 0.0), (marker_dist, y_max, 0.0)], (1.0, 0.55, 0.1))

geo.addAttrib(hou.attribType.Global, "marker_dist", marker_dist)
geo.addAttrib(hou.attribType.Global, "speed_scale", scale)
geo.addAttrib(hou.attribType.Global, "sample_count", len(samples))
geo.addAttrib(hou.attribType.Global, "x_units", "metres along track")
geo.addAttrib(hou.attribType.Global, "y_units", "m/s * speed_scale")
