"""SOP: dark tube around the powered underground return section.

The tube is invisible in the locked overview camera because it sits below the
terrain; the POV camera rides through it during the return, so the seam at the
station is hidden inside a short dark tunnel.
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

cfg = rc_config.load()
route_return = next((s for s in cfg["route"] if s["kind"] == "return"), {})
radius = float(route_return.get("tunnel_radius", 2.4))
color = (0.045, 0.04, 0.05)

geo = hou.pwd().geometry()
track = hou.pwd().inputs()[0].geometry()
geo.clear()
material = fg.material_attrib(geo)
a_color = fg.color_attrib(geo)

centers, ups, sides = [], [], []
for point in track.points():
    if point.attribValue("in_return") <= 0.0:
        continue
    centers.append(fg.v3(point.position()))
    ups.append(fg.v3(point.attribValue("up")))
    sides.append(fg.v3(point.attribValue("side")))

# The tube is drawn with inward-facing polygons so it is visible from inside
# (the POV camera) and does not leak light from the outside.
if len(centers) > 1:
    fg.add_tube_path(geo, centers, ups, sides, radius,
                     "/obj/materials/tunnel", material, color, a_color, segments=8)

geo.addAttrib(hou.attribType.Global, "tunnel_points", len(centers))
