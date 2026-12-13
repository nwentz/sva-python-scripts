"""Add a rider's-eye camera to the built rollercoaster scene.

Run after build.py:
    hython scripts/build_pov.py

The overview scene is untouched; this writes hip/rollercoaster_pov.hip.
Every frame gets an animated camera that follows the lead car using the same
motion model as the train, so the saved hip itself has a rideable POV.
"""

import bisect
import json
import os
import sys

import hou

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\", "/")
SCRIPTS = os.path.join(ROOT, "scripts").replace("\\", "/")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)
os.environ["RC_PROJECT_ROOT"] = ROOT

import cart_motion  # noqa: E402

with open(os.path.join(ROOT, "config", "track.json"), "r", encoding="utf-8") as handle:
    cfg = json.load(handle)

BASE = os.path.join(ROOT, "hip", "rollercoaster.hip").replace("\\", "/")
OUTPUT = os.path.join(ROOT, "hip", "rollercoaster_pov.hip").replace("\\", "/")
hou.hipFile.load(BASE, suppress_save_prompt=True)

geo = hou.node("/obj/track/validation").geometry()
pts = sorted(geo.points(), key=lambda p: p.attribValue("dist"))
distances = [p.attribValue("dist") for p in pts]
positions = [hou.Vector3(p.position()) for p in pts]
tangents = [hou.Vector3(p.attribValue("tangent")) for p in pts]
ups = [hou.Vector3(p.attribValue("up")) for p in pts]


def unit(vec):
    length = vec.length()
    return vec / length if length > 1.0e-12 else hou.Vector3(0.0, 1.0, 0.0)


def sample(distance):
    # The ride repeats forever: wrap the distance into one lap so the camera
    # rejoins the start of the track instead of staring into the forest.
    loop_at = distances[-1]
    length = loop_at - distances[0]
    distance = distances[0] + (distance - distances[0]) % length if length > 0.0 else distances[0]
    i = max(0, min(len(pts) - 2, bisect.bisect_right(distances, distance) - 1))
    span = distances[i + 1] - distances[i]
    f = (distance - distances[i]) / span if span > 0.0 else 0.0
    position = positions[i] + (positions[i + 1] - positions[i]) * f
    up = unit(ups[i] + (ups[i + 1] - ups[i]) * f)
    tangent = unit(tangents[i] + (tangents[i + 1] - tangents[i]) * f)
    side = unit(up.cross(tangent))
    return position, tangent, up, side


obj = hou.node("/obj")
cam = obj.createNode("cam", "pov_camera")
cam.setPosition((0.0, 12.0))
resolution = cfg["render"]["resolution"]
cam.parm("resx").set(int(resolution[0]))
cam.parm("resy").set(int(resolution[1]))
cam.parm("focal").set(26.0)  # wide lens, like a rider-facing POV camera
cam.setComment("Rider POV: follows the lead car, uses the shared frames")

# The camera sits where the rider's eyes are. Hide the train itself and the
# diagnostic centreline; the speed graph stays visible and is locked to the
# camera below so it reads as a HUD in the lower-right of every frame.
for path in ("/obj/cart", "/obj/cart/OUT", "/obj/track", "/obj/track/OUT"):
    node = hou.node(path)
    node.setGenericFlag(hou.nodeFlag.Render, False)
    node.setGenericFlag(hou.nodeFlag.Display, False)

for path in ("/out/opengl", "/out/mantra"):
    hou.node(path).parm("camera").set(cam.path())

fps = float(cfg["constants"]["fps"])
end_frame = int(hou.node("/out/opengl").parm("f2").eval())
test_frames = int(os.environ.get("POV_TEST_FRAMES", "0"))
if test_frames:
    end_frame = test_frames

# Motion graph as a camera-locked HUD.  Its local panel bounds are written by
# speed_graph.py.  Place the panel centre at a fixed screen fraction (75% across,
# 11% down -- tucked into the upper-right CORNER) two metres in front of the
# lens, scaled to fill ~34% of the frame width.  The graph is keyframed every
# frame from the same camera basis.
graph = hou.node("/obj/speed_graph")
graph_geo = hou.node("/obj/speed_graph/OUT").geometry()
gx0, gx1 = graph_geo.floatAttribValue("panel_x0"), graph_geo.floatAttribValue("panel_x1")
gy0, gy1 = graph_geo.floatAttribValue("panel_y0"), graph_geo.floatAttribValue("panel_y1")
local_w, local_h = gx1 - gx0, gy1 - gy0
focal_mm = float(cam.parm("focal").eval())
aperture_mm = float(cam.parm("aperture").eval())  # 41.42 in this Houdini build
# Vertical half-angle from the camera's real aperture and aspect ratio. Using
# a hardcoded 36 mm (or treating horizontal tan as vertical) misplaces the
# inset and makes it the wrong size.
tan_v = (aperture_mm * 0.5 * float(resolution[1]) / float(resolution[0])) / focal_mm
graph_distance = 2.0
visible_h = 2.0 * graph_distance * tan_v
visible_w = visible_h * float(resolution[0]) / float(resolution[1])
graph_scale = (visible_w * 0.30) / local_w
gw, gh = local_w * graph_scale, local_h * graph_scale
# Panel centre at 82%/10% of the frame: tucked into the upper-right corner
# with margins so neither the panel nor its trace is clipped.
screen_x = visible_w * (0.82 - 0.5)
screen_y = -visible_h * (0.10 - 0.5)
graph_parms = [graph.parm(name) for name in ("tx", "ty", "tz", "rx", "ry", "rz")]
graph_previous = None

parms = [cam.parm(name) for name in ("tx", "ty", "tz", "rx", "ry", "rz")]
previous = None
for frame in range(1, end_frame + 1):
    hou.setFrame(frame)
    distance = cart_motion.distance_at_frame(geo, frame, fps)
    position, tangent, up, side = sample(distance)
    eye = position + up * 1.10 + tangent * 0.25
    right = -side
    back = -tangent
    matrix = hou.Matrix4((
        (right.x(), right.y(), right.z(), 0.0),
        (up.x(), up.y(), up.z(), 0.0),
        (back.x(), back.y(), back.z(), 0.0),
        (eye.x(), eye.y(), eye.z(), 1.0),
    ))
    cam.setWorldTransform(matrix)

    # Dock the graph in the camera's lower-right using the same basis.
    forward = -back
    panel_center = eye + forward * graph_distance + right * screen_x + up * screen_y
    # The panel's local origin is its lower-left corner; convert the desired
    # centre to that origin so the whole panel lands inside the frame.
    origin = (panel_center
              - right * ((gx0 + gx1) * 0.5 * graph_scale)
              - up * ((gy0 + gy1) * 0.5 * graph_scale))
    gmatrix = hou.Matrix4((
        (right.x() * graph_scale, right.y() * graph_scale, right.z() * graph_scale, 0.0),
        (up.x() * graph_scale, up.y() * graph_scale, up.z() * graph_scale, 0.0),
        (back.x(), back.y(), back.z(), 0.0),
        (origin.x(), origin.y(), origin.z(), 1.0),
    ))
    graph.setWorldTransform(gmatrix)
    gvalues = [p.eval() for p in graph_parms]
    if graph_previous is not None:
        for index in range(3, 6):
            while gvalues[index] - graph_previous[index] > 180.0:
                gvalues[index] -= 360.0
            while gvalues[index] - graph_previous[index] < -180.0:
                gvalues[index] += 360.0
    graph_previous = list(gvalues)
    for parm, value in zip(graph_parms, gvalues):
        key = hou.Keyframe()
        key.setFrame(frame)
        key.setValue(value)
        parm.setKeyframe(key)

    values = [p.eval() for p in parms]
    if previous is not None:
        for index in range(3, 6):
            while values[index] - previous[index] > 180.0:
                values[index] -= 360.0
            while values[index] - previous[index] < -180.0:
                values[index] += 360.0
    previous = list(values)
    for parm, value in zip(parms, values):
        key = hou.Keyframe()
        key.setFrame(frame)
        key.setValue(value)
        parm.setKeyframe(key)

hou.setFrame(1)
hou.hipFile.save(OUTPUT)
print("POV SCENE -> %s (%d keyframed frames)" % (OUTPUT, end_frame))
