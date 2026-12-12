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
# overview graph so nothing floats in front of the lens.
for path in ("/obj/cart", "/obj/cart/OUT", "/obj/speed_graph", "/obj/speed_graph/OUT",
             "/obj/track", "/obj/track/OUT"):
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
