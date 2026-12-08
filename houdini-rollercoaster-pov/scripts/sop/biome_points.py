"""SOP: filter Labs Biome scatter points for one species.

The species name is substituted by build.py when the SOP is created.  Points
near the track are dropped.  pscale, Cd, orient and up from the scatter are
kept for Copy to Points variation.
"""

import math
import os
import sys

import hou

_root = os.environ.get("RC_PROJECT_ROOT") or os.path.dirname(hou.expandString("$HIP"))
_scripts = os.path.join(_root, "scripts").replace("\\", "/")
if _scripts not in sys.path:
    sys.path.insert(0, _scripts)
import frame_geometry as fg  # noqa: E402

SPECIES = "@@SPECIES@@"
CAM_X = float("@@CAM_X@@")
CAM_Z = float("@@CAM_Z@@")
# Only tall trees need clearing; small plants can stay and keep the floor green.
CAM_CLEAR = 60.0 if SPECIES == "BroadleafTree" else 18.0

geo = hou.pwd().geometry()
src = hou.pwd().inputs()[0].geometry()
track = hou.pwd().inputs()[1].geometry()
samples = [fg.v3(p.position()) for p in track.points()[::16]]

geo.clear()
a_scale = geo.addAttrib(hou.attribType.Point, "pscale", 1.0)
a_color = geo.addAttrib(hou.attribType.Point, "Cd", (1.0, 1.0, 1.0))
a_up = geo.addAttrib(hou.attribType.Point, "up", (0.0, 1.0, 0.0))
a_orient = geo.addAttrib(hou.attribType.Point, "orient", (0.0, 0.0, 0.0, 1.0))

count = 0
for point in src.points():
    if point.attribValue("plant_name") != SPECIES:
        continue
    pos = fg.v3(point.position())
    # Plants close to the camera would loom in front of the coaster.
    if math.hypot(pos.x() - CAM_X, pos.z() - CAM_Z) < CAM_CLEAR:
        continue
    clear = 25.0 if SPECIES == "BroadleafTree" else 10.0
    if any(math.hypot(pos.x() - p.x(), pos.z() - p.z()) < clear for p in samples):
        continue
    out = geo.createPoint()
    out.setPosition(pos)
    out.setAttribValue(a_scale, point.attribValue("pscale"))
    out.setAttribValue(a_color, point.attribValue("Cd"))
    out.setAttribValue(a_up, (0.0, 1.0, 0.0))
    out.setAttribValue(a_orient, point.attribValue("orient"))
    count += 1

geo.addAttrib(hou.attribType.Global, "species_count", count)
