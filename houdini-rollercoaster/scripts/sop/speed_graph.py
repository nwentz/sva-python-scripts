"""SOP: speed-vs-distance graph as real Houdini geometry.

Input 0 is the validated track. Output is a polyline (x = distance in metres,
y = speed * scale), axes, and an orange marker driven by the cart motion model.
The plot sits on a dark panel with a bright border so it reads as a self-contained
inset and never blends into the coaster behind it. The input centreline is
discarded so only the graph is drawn.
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
length = samples[-1][0] if samples else track.floatAttribValue("L")
y_max = max(s[1] for s in samples) * 1.1
marker_dist = cart_motion.distance_at_frame(
    track, int(round(hou.frame())), float(cfg["constants"]["fps"])
)

geo.clear()
a_cd = geo.addAttrib(hou.attribType.Point, "Cd", (0.0, 0.0, 0.0))
a_material = geo.addAttrib(hou.attribType.Prim, "shop_materialpath", "")


def add_quad(coords, color, z, material):
    """A filled panel behind the graph (local Z points toward the camera)."""
    points = []
    for x, y in coords:
        point = geo.createPoint()
        point.setPosition((x, y, z))
        point.setAttribValue(a_cd, color)
        points.append(point)
    face = geo.createPolygon()
    face.setIsClosed(True)
    for point in points:
        face.addVertex(point)
    face.setAttribValue(a_material, material)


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


# Inset panel: generous padding so the axes, ticks and the full speed trace
# all sit comfortably inside the frame (not on its edge).
pad_x = length * 0.09
pad_y = y_max * 0.30
x0, x1 = -pad_x, length + pad_x
y0, y1 = -pad_y, y_max + pad_y
# Keep the fill, frame and all plot elements at the SAME local z. A z gap
# makes a perspective camera see them at different scales (parallax), which
# pushed the trace outside the box in the close-up POV inset. Positive z is
# toward the camera, so a small shared offset still renders the lines on top.
plane_z = 0.01
line_z = plane_z + 0.001  # just enough for depth sorting, no visible parallax
add_quad([(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
         (0.035, 0.075, 0.13), plane_z, "/obj/materials/graph_panel")
# Lines share the fill's z to within a millimetre: a large z gap creates
# perspective parallax in the close POV inset and the plot drifts outside.
add_polyline([(x0, y0, line_z), (x1, y0, line_z), (x1, y1, line_z),
              (x0, y1, line_z), (x0, y0, line_z)], (0.45, 0.72, 0.92))

add_polyline([(x, y, line_z) for x, y, _ in samples], (0.2, 0.8, 1.0))
add_polyline([(0.0, 0.0, line_z), (length, 0.0, line_z)], (0.7, 0.7, 0.7))
add_polyline([(0.0, 0.0, line_z), (0.0, y_max, line_z)], (0.7, 0.7, 0.7))
for value in [i * tick for i in range(1, int(length / tick) + 1)]:
    add_polyline([(value, y0 + pad_y * 0.25, line_z),
                  (value, y0 + pad_y * 0.75, line_z)], (0.7, 0.7, 0.7))
add_polyline([(marker_dist, 0.0, line_z), (marker_dist, y_max, line_z)],
             (1.0, 0.55, 0.1))

geo.addAttrib(hou.attribType.Global, "marker_dist", marker_dist)
geo.addAttrib(hou.attribType.Global, "speed_scale", scale)
geo.addAttrib(hou.attribType.Global, "sample_count", len(samples))
geo.addAttrib(hou.attribType.Global, "x_units", "metres along track")
geo.addAttrib(hou.attribType.Global, "y_units", "m/s * speed_scale")
geo.addAttrib(hou.attribType.Global, "panel_x0", x0)
geo.addAttrib(hou.attribType.Global, "panel_x1", x1)
geo.addAttrib(hou.attribType.Global, "panel_y0", y0)
geo.addAttrib(hou.attribType.Global, "panel_y1", y1)
