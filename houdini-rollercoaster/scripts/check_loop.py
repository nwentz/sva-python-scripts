"""Diagnostic: inspect the animation loop seam for both projects.

Set RC_PROJECT_ROOT and optionally RC_HIP_NAME to check the POV project.
"""
import math
import os, sys
import hou

ROOT = os.environ.get("RC_PROJECT_ROOT") or os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))).replace("\\", "/")
SCRIPTS = os.path.join(ROOT, "scripts").replace("\\", "/")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)
os.environ["RC_PROJECT_ROOT"] = ROOT
import cart_motion

NAME = os.environ.get("RC_HIP_NAME", "rollercoaster.hip")
HIP = os.path.join(ROOT, "hip", NAME).replace("\\", "/")
hou.hipFile.load(HIP, suppress_save_prompt=True)
geo = hou.node("/obj/track/validation").geometry()
table = cart_motion.travel_table(geo)
lap = cart_motion.total_time(table)
n = cart_motion.lap_frames(table)
fps = cart_motion._fps()
f2 = int(hou.node("/out/opengl").parm("f2").eval())
print("lap time       = %.6f s (%.6f frames)" % (lap, lap * fps))
print("snapped frames = %d" % n)
print("fps            = %.1f" % fps)
print("f2 in hip      = %d  (should equal snapped frames)" % f2)
print("--- distances around the seam ---")
for frame in (1, 2, n - 2, n - 1, n, n + 1, n + 2):
    d = cart_motion.distance_at_frame(geo, frame, fps)
    t = cart_motion.frame_time(frame, fps)
    print("frame %4d  t=%8.4f  wrapped_t=%8.4f  dist=%9.4f" %
          (frame, t, t % lap, d))
d_n = cart_motion.distance_at_frame(geo, n, fps)
d_1 = cart_motion.distance_at_frame(geo, 1, fps)
d_next = cart_motion.distance_at_frame(geo, n + 1, fps)
print("--- seam check ---")
print("dist(frame n+1) - dist(frame 1) = %.6f m  (0 = perfect repeat)" %
      (d_next - d_1))
print("dist(frame n)   = %.4f m  (should be near lap end, < lap distance)" % d_n)
pts = sorted(geo.points(), key=lambda p: p.attribValue("dist"))
a, b = pts[0], pts[-1]
print("closed circuit: first pos %s  last pos %s" % (a.position(), b.position()))
print("seam pos error  = %.4f m" % hou.Vector3(a.position()).distanceTo(hou.Vector3(b.position())))
u0, u1 = hou.Vector3(a.attribValue("up")), hou.Vector3(b.attribValue("up"))
dot = max(-1.0, min(1.0, u0.dot(u1) / (u0.length() * u1.length())))
print("seam up error   = %.2f deg" % math.degrees(math.acos(dot)))
print("track length    = %.3f m" % geo.floatAttribValue("L"))
