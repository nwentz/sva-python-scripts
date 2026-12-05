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
    # Low rolling hills; a distant ridge rises on the far side of the scene.
    value = 2.2 * ridge(x, z, 0.018, 0.015, 0.4)
    value += 1.1 * ridge(x, z, 0.052, 0.041, 1.7)
    value += 0.35 * math.sin(x * 0.16 + z * 0.11)
    value += 0.12 * math.sin(x * 0.41 - z * 0.37)
    far = max(0.0, -z - 25.0) / 140.0
    value += 9.0 * far * far
    return value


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
        # Slight colour variation breaks up the flat green carpet.
        shade = 0.72 + 0.16 * math.sin(x * 0.09 + z * 0.07) + 0.08 * math.sin(x * 0.31 - z * 0.19)
        point.setAttribValue(a_cd, (0.028 * shade, 0.065 * shade, 0.022 * shade))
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
