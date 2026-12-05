"""SOP: one broadleaf tree prototype for the Labs Biome scatter.

Copied onto the 'BroadleafTree' points produced by the Labs Biome Plant Scatter
SOP.  pscale, orient and Cd come from the scatter points, so every tree varies
in size, rotation and colour.
"""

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
leaf_color = tuple(geometry["tree_color"])
trunk_color = tuple(geometry["trunk_color"])

geo = hou.pwd().geometry()
geo.clear()
a_material = fg.material_attrib(geo)
a_color = fg.color_attrib(geo)
tree_material = "/obj/materials/tree"

up = hou.Vector3(0.0, 1.0, 0.0)
u = hou.Vector3(1.0, 0.0, 0.0)
v = hou.Vector3(0.0, 0.0, 1.0)

height = 8.0
radius = 3.2
trunk_height = height * 0.60
fg.add_cylinder(geo, up * (trunk_height * 0.5), up, u, v,
                height * 0.026, trunk_height * 0.5,
                tree_material, a_material, trunk_color, a_color, 6)

for cx, cy, cz, scale in ((0, 0.72, 0, 1.00),
                          (-0.42, 0.58, 0.18, 0.78),
                          (0.44, 0.60, -0.22, 0.80),
                          (-0.18, 0.86, -0.30, 0.72),
                          (0.22, 0.90, 0.26, 0.70),
                          (0.04, 1.02, 0.02, 0.58)):
    center = u * (cx * radius) + v * (cz * radius) + up * (height * cy)
    fg.add_cone(geo, center - up * (radius * scale * 0.45), up, u, v,
                radius * scale, radius * scale * 0.80,
                tree_material, a_material, leaf_color, a_color, 8)

geo.addAttrib(hou.attribType.Global, "prototype", 1)
