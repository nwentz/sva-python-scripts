"""SOP: arc length and physically based speed at every point.

Energy per unit mass includes wheel rotational kinetic energy.  The only
losses are rolling resistance and quadratic aerodynamic drag.  Energy is
integrated along the uniformly resampled centreline with a predictor and
corrector for the drag term, so the work-energy theorem holds as v changes.
A point with v^2 <= 0 is a stall and is painted red by the validation SOP.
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
g = float(constants["g"])
v0 = float(constants["v0"])
h0 = float(constants["h0"])
mu = float(constants["friction"])
inertia = float(constants["wheel_inertia"])
drag = float(constants["air_drag"])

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
a_gforce = geo.addAttrib(hou.attribType.Point, "drag_loss", 0.0)

# The reference height h0 is the START height of the ride, so v0 really is the
# launch speed at the first point (no phantom energy from a drop that never
# happened).
energy = 0.5 * (1.0 + inertia) * v0 * v0 + g * h0
drag_loss_total = 0.0
speeds = []
for index, (point, distance) in enumerate(zip(points, distances)):
    height = point.position().y()
    if index > 0:
        ds = distance - distances[index - 1]
        # Predictor/corrector: drag depends on v^2, which depends on the loss.
        v2_predict = max(0.0, 2.0 * (energy - g * points[index - 1].position().y())
                         / (1.0 + inertia))
        v2_mid = v2_predict
        for _ in range(3):
            loss = mu * g * ds + drag * v2_mid * ds
            energy_next = energy - loss
            v2_next = 2.0 * (energy_next - g * height) / (1.0 + inertia)
            if v2_next < 0.0:
                v2_next = 0.0
            v2_mid = 0.5 * (v2_predict + v2_next)
        drag_loss_total += drag * v2_mid * ds
        energy = energy_next
    else:
        v2_next = v0 * v0
    speed = math.sqrt(v2_next)
    speeds.append(speed)
    point.setAttribValue(a_dist, distance)
    point.setAttribValue(a_height, height)
    point.setAttribValue(a_v2, v2_next)
    point.setAttribValue(a_speed, speed)
    point.setAttribValue(a_gforce, drag_loss_total)

geo.addAttrib(hou.attribType.Global, "L", total)
geo.addAttrib(hou.attribType.Global, "g", g)
geo.addAttrib(hou.attribType.Global, "v0", v0)
geo.addAttrib(hou.attribType.Global, "h0", h0)
geo.addAttrib(hou.attribType.Global, "friction", mu)
geo.addAttrib(hou.attribType.Global, "wheel_inertia", inertia)
geo.addAttrib(hou.attribType.Global, "air_drag", drag)
geo.addAttrib(hou.attribType.Global, "drag_loss", drag_loss_total)
