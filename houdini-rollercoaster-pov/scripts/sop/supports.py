"""SOP: steel support towers and lattice bracing under the track.

The towers are placed at even arc-length intervals and use the same frames as
the rails, so they stay under the banked track through the turns.
"""

import bisect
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
count = int(geometry["support_count_target"])
leg_offset = float(geometry["support_leg_offset"])
leg_width = float(geometry["support_leg_width"])
brace_radius = float(geometry["support_brace_radius"])
rail_height = float(geometry["rail_height"])
color = tuple(geometry["support_color"])

geo = hou.pwd().geometry()
track = hou.pwd().inputs()[0].geometry()
geo.clear()  # drop the merged reference polyline
material = fg.material_attrib(geo)
a_color = fg.color_attrib(geo)
support_material = "/obj/materials/support"

points = track.points()
distances = [p.attribValue("dist") for p in points]
has_loop_flag = track.findPointAttrib("in_loop") is not None
has_return_flag = track.findPointAttrib("in_return") is not None
# Supports cover only the visible ride: the underground return is tunnel-
# enclosed and needs no towers.  Keep the original tower density there.
visible = [p.attribValue("dist") for p in points
           if not (has_return_flag and p.attribValue("in_return") > 0.5)]
length = visible[-1] if visible else track.floatAttribValue("L")
spacing = length / float(count)

vertical = hou.Vector3(0.0, 1.0, 0.0)
horizontal_u = hou.Vector3(1.0, 0.0, 0.0)
horizontal_v = hou.Vector3(0.0, 0.0, 1.0)

previous = None
towers = 0
for i in range(count + 1):
    # Include both ends so the first and last pieces of track are supported.
    distance = i * spacing
    index = max(0, bisect.bisect_right(distances, distance) - 1)
    index = min(index, len(points) - 1)
    point = points[index]
    position = fg.v3(point.position())
    side = fg.v3(point.attribValue("side"))
    tangent = fg.v3(point.attribValue("tangent"))
    top_y = position.y() - rail_height
    up_y = point.attribValue("up")[1]
    in_loop = has_loop_flag and point.attribValue("in_loop") > 0.5
    in_return = has_return_flag and point.attribValue("in_return") > 0.5
    if top_y < 1.0 or in_loop or in_return or up_y < 0.35:
        # Towers would run through the loop or lean over upside-down track.
        previous = None
        continue

    height = top_y
    tops, bottoms = {}, {}
    for sign in (-1.0, 1.0):
        foot = hou.Vector3(position.x(), 0.0, position.z()) + side * (sign * leg_offset)
        head = hou.Vector3(position.x(), top_y, position.z()) + side * (sign * leg_offset)
        bottoms[sign], tops[sign] = foot, head
        center = foot + vertical * (height * 0.5)
        fg.add_box(geo, center, vertical, horizontal_u, horizontal_v,
                   height, leg_width, leg_width, support_material, material, color, a_color)
        pad = hou.Vector3(foot.x(), 0.15, foot.z())
        fg.add_box(geo, pad, vertical, horizontal_u, horizontal_v,
                   0.3, leg_width * 2.4, leg_width * 2.4,
                   support_material, material, color, a_color)

    for fraction in (0.35, 0.72):
        center = hou.Vector3(position.x(), height * fraction, position.z())
        fg.add_box(geo, center, side, tangent, vertical,
                   leg_offset * 2.0, brace_radius * 2.0, brace_radius * 2.0,
                   support_material, material, color, a_color)

    if previous is not None:
        prev_tops, prev_bottoms = previous
        for sign in (-1.0, 1.0):
            fg.add_beam(geo, prev_tops[sign], bottoms[sign], brace_radius,
                        support_material, material, color, a_color)
            fg.add_beam(geo, prev_bottoms[sign], tops[sign], brace_radius,
                        support_material, material, color, a_color)

    previous = (tops, bottoms)
    towers += 1

geo.addAttrib(hou.attribType.Global, "support_count", towers)
