"""SOP: low-poly trees around the ride to give the scene scale."""

import math
import os
import random
import sys

import hou

_root = os.environ.get("RC_PROJECT_ROOT") or os.path.dirname(hou.expandString("$HIP"))
_scripts = os.path.join(_root, "scripts").replace("\\", "/")
if _scripts not in sys.path:
    sys.path.insert(0, _scripts)
import rc_config  # noqa: E402
import frame_geometry as fg  # noqa: E402

geometry = rc_config.load()["geometry"]
count = int(geometry["tree_count"])
xmin, xmax, zmin, zmax = geometry["tree_area"]
leaf_color = tuple(geometry["tree_color"])
trunk_color = tuple(geometry["trunk_color"])

geo = hou.pwd().geometry()
track = hou.pwd().inputs()[0].geometry()
material = fg.material_attrib(geo)
a_color = fg.color_attrib(geo)
tree_material = "/obj/materials/tree"

samples = [fg.v3(p.position()) for p in track.points()[::12]]
up = hou.Vector3(0.0, 1.0, 0.0)
u = hou.Vector3(1.0, 0.0, 0.0)
v = hou.Vector3(0.0, 0.0, 1.0)

rng = random.Random(27)
placed = 0
attempts = 0
while placed < count and attempts < count * 20:
    attempts += 1
    x = rng.uniform(xmin, xmax)
    z = rng.uniform(zmin, zmax)
    if any(math.hypot(x - p.x(), z - p.z()) < 9.0 for p in samples):
        continue
    height = rng.uniform(6.0, 12.0)
    radius = height * rng.uniform(0.24, 0.32)
    base = hou.Vector3(x, 0.0, z)
    fg.add_cylinder(geo, base + up * 1.6, up, u, v, 0.32, 1.6,
                    tree_material, material, trunk_color, a_color, 6)
    for tier, fraction in enumerate((0.45, 0.70, 0.95)):
        fg.add_cone(geo, base + up * (height * fraction * 0.55), up, u, v,
                    radius * (1.0 - 0.22 * tier), height * 0.55,
                    tree_material, material, leaf_color, a_color, 8)
    placed += 1

geo.addAttrib(hou.attribType.Global, "tree_count", placed)
