"""SOP: one low shrub prototype for the Labs Biome scatter.

Copied onto the 'Shrub' points produced by the Labs Biome Plant Scatter SOP.
A squat woody clump with a few rounded foliage lobes, well below the tree
canopy so shrubs can grow beneath trees as the Labs docs describe.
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
color = tuple(geometry["groundcover_color"])

geo = hou.pwd().geometry()
geo.clear()
a_material = fg.material_attrib(geo)
a_color = fg.color_attrib(geo)
material = "/obj/materials/groundcover"

up = hou.Vector3(0.0, 1.0, 0.0)
u = hou.Vector3(1.0, 0.0, 0.0)
v = hou.Vector3(0.0, 0.0, 1.0)

for cx, cy, cz, scale in ((0, 0.55, 0, 1.00),
                          (-0.55, 0.42, 0.20, 0.68),
                          (0.52, 0.45, -0.18, 0.70),
                          (0.10, 0.78, 0.05, 0.55)):
    center = u * (cx * 1.2) + v * (cz * 1.2) + up * (cy * 2.0)
    fg.add_cone(geo, center - up * (0.45 * scale), up, u, v,
                0.9 * scale, 1.05 * scale,
                material, a_material, color, a_color, 6)

geo.addAttrib(hou.attribType.Global, "prototype", 1)
