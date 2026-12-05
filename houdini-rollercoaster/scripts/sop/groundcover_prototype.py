"""SOP: one low ground foliage clump used as the Copy to Points prototype.

Built once, then copied onto thousands of scattered terrain points by the
Copy to Points node in build.py.  Copies pick up pscale, up and Cd from the
scatter points for per-copy variation.

The clump is deliberately flat and wide -- a small fern/bracken carpet hugging
the ground, not another upright tree.  A few crossed, low fronds and a squat
foliage pad read as a dense forest understory at this camera distance.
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

cfg = rc_config.load()["geometry"]
color = tuple(cfg["groundcover_color"])

geo = hou.pwd().geometry()
geo.clear()
a_material = fg.material_attrib(geo)
a_color = fg.color_attrib(geo)
material = "/obj/materials/groundcover"

up = hou.Vector3(0.0, 1.0, 0.0)
u = hou.Vector3(1.0, 0.0, 0.0)
v = hou.Vector3(0.0, 0.0, 1.0)

# A squat foliage pad lying close to the ground.  add_cylinder with a small
# half-length gives a wide, low disc rather than a cone or a tree.
fg.add_cylinder(geo, up * 0.09, up, u, v, 0.52, 0.09,
                material, a_material, color, a_color, 6)

# Low, splayed fern fronds: nearly horizontal axes so nothing reads as a
# miniature tree.  Each frond is a short tapered cone lying along the ground.
for angle in (0.0, 1.05, 2.09, 3.14, 4.19, 5.24):
    axis = (u * math.cos(angle) + v * math.sin(angle) + up * 0.10).normalized()
    base = axis * -0.34 + up * 0.16
    fg.add_cone(geo, base, axis, u, v, 0.20, 0.70,
                material, a_material, color, a_color, 4)

geo.addAttrib(hou.attribType.Global, "prototype", 1)
