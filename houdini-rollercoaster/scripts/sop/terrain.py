"""SOP: rolling forested hillside under the ride.

A heightfield-style grid with fractal ridges, gentle ground undulations and
per-vertex colour: grass green in the light, darker green in the hollows.
The coaster's ground plane is removed in favour of this terrain.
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
import terrain_math  # noqa: E402

cfg = rc_config.load()
geometry = cfg["geometry"]
size = float(geometry["terrain_size"])
rows = int(geometry["terrain_rows"])
cols = int(geometry["terrain_cols"])

geo = hou.pwd().geometry()
a_cd = fg.color_attrib(geo)
a_material = fg.material_attrib(geo)


def ridge(x, z, fx, fz, phase):
    return (math.sin(x * fx + phase) * math.cos(z * fz - phase * 0.7)
            + 0.5 * math.sin(x * fx * 2.1 + z * fz * 1.3 + phase * 2.0))


def height(x, z):
    return terrain_math.height(x, z)


# The merged centreline is only a sizing reference; render clean terrain only.
geo.clear()
a_cd = fg.color_attrib(geo)
a_material = fg.material_attrib(geo)

points = []
for j in range(rows):
    z = (j / float(rows - 1) - 0.5) * size
    for i in range(cols):
        x = (i / float(cols - 1) - 0.5) * size
        h = height(x, z)
        point = geo.createPoint()
        point.setPosition((x, h, z))
        # Variegated forest-floor green: sunlit clearings, darker hollows and
        # mossy patches.  Kept bright enough to read as a living biome rather
        # than the near-black carpet of the earlier scene.
        shade = 0.86 + 0.22 * math.sin(x * 0.09 + z * 0.07) + 0.11 * math.sin(x * 0.31 - z * 0.19)
        moss = 0.5 + 0.5 * math.sin(x * 0.053 - z * 0.041 + 1.2)
        point.setAttribValue(a_cd, (
            (0.085 + 0.035 * moss) * shade,
            (0.175 + 0.055 * moss) * shade,
            (0.070 + 0.022 * moss) * shade,
        ))
        points.append(point)

for j in range(rows - 1):
    for i in range(cols - 1):
        a = j * cols + i
        b = a + 1
        c = a + cols + 1
        d = a + cols
        for indices in ((a, b, c), (a, c, d)):
            face = geo.createPolygon()
            face.setIsClosed(True)
            for index in indices:
                face.addVertex(points[index])
            face.setAttribValue(a_material, "/obj/materials/ground")

geo.addAttrib(hou.attribType.Global, "terrain_points", len(points))
