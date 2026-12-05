"""SOP: dense low-poly broadleaf forest around the ride.

Trees are instanced as simple trunks and multi-sphere crowns with seeded
colour variation. Hundreds of them read as a continuous canopy from the
camera while staying cheap enough for the OpenGL animation render.
"""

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
trunk_material = "/obj/materials/tree"

samples = [fg.v3(p.position()) for p in track.points()[::12]]
up = hou.Vector3(0.0, 1.0, 0.0)
u = hou.Vector3(1.0, 0.0, 0.0)
v = hou.Vector3(0.0, 0.0, 1.0)


def ground_height(x, z):
    h = (2.2 * (math.sin(x * 0.018 + 0.4) * math.cos(z * 0.015 - 0.28)
                + 0.5 * math.sin(x * 0.0378 + z * 0.0195 + 0.8))
         + 1.1 * (math.sin(x * 0.052 + 1.7) * math.cos(z * 0.041 - 1.19)
                  + 0.5 * math.sin(x * 0.109 + z * 0.053 + 3.4))
         + 0.35 * math.sin(x * 0.16 + z * 0.11)
         + 0.12 * math.sin(x * 0.41 - z * 0.37))
    far = max(0.0, -z - 25.0) / 140.0
    return h + 9.0 * far * far


# Start from clean geometry: the merged track centreline is only a placement
# reference and must never be rendered as part of the forest.
geo.clear()
material = fg.material_attrib(geo)
a_color = fg.color_attrib(geo)

rng = random.Random(27)
placed = 0
attempts = 0
while placed < count and attempts < count * 20:
    attempts += 1
    x = rng.uniform(xmin, xmax)
    z = rng.uniform(zmin, zmax)
    if any(math.hypot(x - p.x(), z - p.z()) < 7.0 for p in samples):
        continue
    height = rng.uniform(7.0, 16.0)
    radius = height * rng.uniform(0.26, 0.38)
    base = hou.Vector3(x, ground_height(x, z), z)
    trunk_height = height * 0.55
    fg.add_cylinder(geo, base + up * (trunk_height * 0.5), up, u, v,
                    height * 0.025, trunk_height * 0.5,
                    trunk_material, material, trunk_color, a_color, 6)
    tint = rng.uniform(0.80, 1.18)
    crown = tuple(min(1.0, c * tint) for c in leaf_color)
    for cx, cy, cz, scale in ((0, 0.72, 0, 0.72),
                              (-0.45, 0.55, 0.2, 0.52),
                              (0.42, 0.58, -0.25, 0.55),
                              (0.05, 0.92, 0.1, 0.48)):
        center = base + u * (cx * radius) + v * (cz * radius) + up * (height * cy)
        fg.add_cone(geo, center - up * (radius * scale * 0.50), up, u, v,
                    radius * scale, radius * scale * 1.35,
                    tree_material, material, crown, a_color, 8)
    placed += 1

geo.addAttrib(hou.attribType.Global, "tree_count", placed)
