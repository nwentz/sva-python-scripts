"""Build the complete procedural rollercoaster scene by driving Houdini's API.

Run with:
    hython scripts/build.py

Every SOP reads config/track.json at cook time, so editing a hill height or a
turn radius is a data change rather than a remodel. The scene includes the
track, the shared frames, rails, ties, the animated cart, the live speed graph,
a stage, and a Mantra render node.
"""

import json
import math
import os
import sys

import hou

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\", "/")
HIP_PATH = os.path.join(ROOT, "hip", "rollercoaster.hip").replace("\\", "/")
SCRIPTS = os.path.join(ROOT, "scripts").replace("\\", "/")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)
os.environ["RC_PROJECT_ROOT"] = ROOT

import cart_motion  # noqa: E402

with open(os.path.join(ROOT, "config", "track.json"), "r", encoding="utf-8") as handle:
    cfg = json.load(handle)


def sop_code(name):
    with open(os.path.join(SCRIPTS, "sop", name), "r", encoding="utf-8") as handle:
        code = handle.read()
    # Houdini parameter strings consume one level of backslash escaping.
    return code.replace("\\", "\\\\")


def label(node, text):
    node.setGenericFlag(hou.nodeFlag.DisplayComment, True)
    node.setComment(text)


def finish(obj_node, out_node):
    """Show and render only the final node of an object."""
    for child in obj_node.children():
        visible = child == out_node
        child.setGenericFlag(hou.nodeFlag.Display, visible)
        child.setGenericFlag(hou.nodeFlag.Render, visible)


def cook(node):
    try:
        node.cook(force=True)
    except Exception:
        for error in node.errors():
            print("COOK ERROR", node.path(), error)
        raise


def python_sop(parent, name, filename, position, comment, source=None):
    node = parent.createNode("python", name)
    node.setPosition(position)
    node.parm("python").set(sop_code(filename))
    if source is not None:
        node.setInput(0, source)
    label(node, comment)
    return node


def merge_into(parent, name, source_path, position, comment):
    node = parent.createNode("object_merge", name)
    node.setPosition(position)
    node.parm("objpath1").set(source_path)
    node.parm("xformtype").set(0)  # none: keep source coordinates verbatim
    label(node, comment)
    return node


def make_material(name, color, roughness=0.5, metallic=0.0, emit=0.0, point_color=False):
    node = MATERIALS.createNode("principledshader", name)
    node.parm("basecolorr").set(color[0])
    node.parm("basecolorg").set(color[1])
    node.parm("basecolorb").set(color[2])
    node.parm("rough").set(roughness)
    node.parm("metallic").set(metallic)
    if emit:
        node.parm("emitcolorr").set(color[0])
        node.parm("emitcolorg").set(color[1])
        node.parm("emitcolorb").set(color[2])
        node.parm("emitint").set(emit)
    if point_color:
        node.parm("basecolor_usePointColor").set(1)
        node.parm("emitcolor_usePointColor").set(1)
    return node


hou.hipFile.clear()
obj = hou.node("/obj")

MATERIALS = obj.createNode("matnet", "materials")
MATERIALS.setPosition((-4.0, -6.0))
# Point colours are written by every SOP, so both Mantra and the fast OpenGL
# render show the same materials instead of relying on weak scene lights.
make_material("rail", (1.0, 1.0, 1.0), 0.35, 0.25, emit=1.0, point_color=True)
make_material("tie", (1.0, 1.0, 1.0), 0.85, emit=1.0, point_color=True)
make_material("support", (1.0, 1.0, 1.0), 0.55, 0.35, emit=1.0, point_color=True)
make_material("cart", (1.0, 1.0, 1.0), 0.30, 0.20, emit=1.0, point_color=True)
make_material("cart_roof", (1.0, 1.0, 1.0), 0.35, 0.15, emit=1.0, point_color=True)
make_material("wheel", (1.0, 1.0, 1.0), 0.55, 0.3, emit=1.0, point_color=True)
make_material("tree", (1.0, 1.0, 1.0), 0.9, emit=1.0, point_color=True)
make_material("ground", (0.07, 0.11, 0.07), 0.95, emit=0.05)
make_material("graph", (1.0, 1.0, 1.0), 0.5, emit=1.0, point_color=True)

# --- Centreline: control points -> spline -> resample -> speed -> frames -> validation
track = obj.createNode("geo", "track")
track.setPosition((-4.0, 0.0))
label(track, "Centreline, arc length, energy model, frames, validation")

control = python_sop(track, "control_points", "control_points.py", (0.0, 0.0),
                     "Route (heights + turn radii) -> Catmull-Rom centreline")

resample = track.createNode("resample", "resample_uniform")
resample.setInput(0, control)
resample.setPosition((3.0, 0.0))
resample.parm("method").set(0)  # Even Length Segments
resample.parm("length").set(float(cfg["resample"]["length"]))
label(resample, "Uniform arc-length samples: spacing = %s m" % cfg["resample"]["length"])

speed = python_sop(track, "speed_model", "speed_model.py", (6.0, 0.0),
                   "v^2 = v0^2 + 2g(h0-h) - 2*c*d", resample)

frames = python_sop(track, "frames", "frames.py", (9.0, 0.0),
                    "Parallel-transport frames + clamped physics bank", speed)

validation = python_sop(track, "validation", "validation.py", (12.0, 0.0),
                        "Red = stall or bank over limit; green = OK", frames)

track_out = track.createNode("output", "OUT")
track_out.setInput(0, validation)
track_out.setPosition((15.0, 0.0))
finish(track, track_out)

# --- Speed graph: plot of speed vs distance with a live cart marker.
graph = obj.createNode("geo", "speed_graph")
graph.setPosition((-4.0, 2.0))
label(graph, "Speed vs distance. Kept to the end.")
graph_source = merge_into(graph, "track_source", "/obj/track/OUT", (0.0, 0.0),
                          "Mirrors /obj/track/OUT into this object")
plot = python_sop(graph, "build_graph", "speed_graph.py", (3.0, 0.0),
                  "x = dist (m), y = speed * scale; orange marker = cart", graph_source)
graph_out = graph.createNode("output", "OUT")
graph_out.setInput(0, plot)
graph_out.setPosition((6.0, 0.0))
finish(graph, graph_out)
graph_pos = cfg["graph"]["position"]
graph_scale = float(cfg["graph"].get("scale", 0.6))
for axis, value in zip(("tx", "ty", "tz"), graph_pos):
    graph.parm(axis).set(float(value))
for axis in ("sx", "sy", "sz"):
    graph.parm(axis).set(graph_scale)

# --- Rails and ties: swept along exactly the frames above.
rails = obj.createNode("geo", "rails")
rails.setPosition((-4.0, 4.0))
label(rails, "Two steel rails from the shared frames")
rails_source = merge_into(rails, "track_source", "/obj/track/OUT", (0.0, 0.0), "Shared frames")
rails_sop = python_sop(rails, "build_rails", "rails.py", (3.0, 0.0),
                       "Rail tubes offset by +/- gauge/2", rails_source)
rails_out = rails.createNode("output", "OUT")
rails_out.setInput(0, rails_sop)
rails_out.setPosition((6.0, 0.0))
finish(rails, rails_out)

ties = obj.createNode("geo", "ties")
ties.setPosition((-4.0, 6.0))
label(ties, "Cross ties from the shared frames")
ties_source = merge_into(ties, "track_source", "/obj/track/OUT", (0.0, 0.0), "Shared frames")
ties_sop = python_sop(ties, "build_ties", "ties.py", (3.0, 0.0),
                      "Ties at even arc-length spacing", ties_source)
ties_out = ties.createNode("output", "OUT")
ties_out.setInput(0, ties_sop)
ties_out.setPosition((6.0, 0.0))
finish(ties, ties_out)

# --- Steel support towers and lattice bracing.
supports = obj.createNode("geo", "supports")
supports.setPosition((-4.0, 7.0))
label(supports, "Steel towers under the banked track")
supports_source = merge_into(supports, "track_source", "/obj/track/OUT", (0.0, 0.0), "Shared frames")
supports_sop = python_sop(supports, "build_supports", "supports.py", (3.0, 0.0),
                          "Legs, cross beams and diagonal lattice bracing", supports_source)
supports_out = supports.createNode("output", "OUT")
supports_out.setInput(0, supports_sop)
supports_out.setPosition((6.0, 0.0))
finish(supports, supports_out)

# --- Animated cart.
cart = obj.createNode("geo", "cart")
cart.setPosition((-4.0, 8.0))
label(cart, "Cart driven by the energy model")
cart_source = merge_into(cart, "track_source", "/obj/track/OUT", (0.0, 0.0), "Shared frames")
cart_sop = python_sop(cart, "build_cart", "cart.py", (3.0, 0.0),
                      "Position, orientation and speed from one motion model", cart_source)
cart_out = cart.createNode("output", "OUT")
cart_out.setInput(0, cart_sop)
cart_out.setPosition((6.0, 0.0))
finish(cart, cart_out)

# --- Ground.
ground = obj.createNode("geo", "ground")
ground.setPosition((-4.0, 10.0))
grid = ground.createNode("grid", "grid")
grid.parm("sizex").set(500.0)
grid.parm("sizey").set(500.0)
grid.parm("rows").set(50)
grid.parm("cols").set(50)
ground_mat = ground.createNode("python", "material")
ground_mat.parm("python").set(
    'geo = hou.pwd().geometry()\n'
    'a = geo.addAttrib(hou.attribType.Prim, "shop_materialpath", "")\n'
    'for prim in geo.prims():\n'
    '    prim.setAttribValue(a, "/obj/materials/ground")\n'
)
ground_mat.setInput(0, grid)
ground_out = ground.createNode("output", "OUT")
ground_out.setInput(0, ground_mat)
finish(ground, ground_out)

# --- Trees for scale.
scenery = obj.createNode("geo", "scenery")
scenery.setPosition((-4.0, 11.0))
label(scenery, "Low-poly trees around the ride")
scenery_source = merge_into(scenery, "track_source", "/obj/track/OUT", (0.0, 0.0), "Avoid the track")
scenery_sop = python_sop(scenery, "build_scenery", "scenery.py", (3.0, 0.0),
                         "Trunks and conifer foliage", scenery_source)
scenery_out = scenery.createNode("output", "OUT")
scenery_out.setInput(0, scenery_sop)
scenery_out.setPosition((6.0, 0.0))
finish(scenery, scenery_out)

# --- Dark backdrop (kept for reference; the sky image handles the background).
backdrop = obj.createNode("geo", "backdrop")
backdrop.setPosition((-4.0, 12.0))
backdrop_grid = backdrop.createNode("grid", "grid")
backdrop_grid.parm("sizex").set(1500.0)
backdrop_grid.parm("sizey").set(1500.0)
backdrop_mat = backdrop.createNode("python", "material")
backdrop_mat.parm("python").set(
    'geo = hou.pwd().geometry()\n'
    'a = geo.addAttrib(hou.attribType.Prim, "shop_materialpath", "")\n'
    'for prim in geo.prims():\n'
    '    prim.setAttribValue(a, "/obj/materials/backdrop")\n'
)
backdrop_mat.setInput(0, backdrop_grid)
backdrop_out = backdrop.createNode("output", "OUT")
backdrop_out.setInput(0, backdrop_mat)
finish(backdrop, backdrop_out)
backdrop.setGenericFlag(hou.nodeFlag.Display, False)  # occludes the scene; sky stays default

# --- Cook the track and graph; the camera frames the ride, not the graph.
for node in (control, resample, speed, frames, validation, graph_source, plot):
    cook(node)

positions = [hou.Vector3(point.position()) for point in validation.geometry().points()]
min_x = min(p.x() for p in positions)
max_x = max(p.x() for p in positions)
min_y = min(p.y() for p in positions)
max_y = max(p.y() for p in positions)
min_z = min(p.z() for p in positions)
max_z = max(p.z() for p in positions)
center_x = (min_x + max_x) * 0.5
center_y = (min_y + max_y) * 0.5
center_z = (min_z + max_z) * 0.5
span = max(max_x - min_x, max_z - min_z, (max_y - min_y) * 1.3)

target = obj.createNode("null", "cam_target")
target.parm("tx").set(center_x)
target.parm("ty").set(center_y)
target.parm("tz").set(center_z)

camera = obj.createNode("cam", "camera")
camera.setPosition((-1.0, 10.0))
resolution = cfg["render"]["resolution"]
width, height = int(resolution[0]), int(resolution[1])
camera.parm("resx").set(width)
camera.parm("resy").set(height)
focal = 38.0
camera.parm("focal").set(focal)
camera.parm("tx").set(center_x - span * 0.45)
camera.parm("ty").set(center_y + span * 0.55)
camera.parm("tz").set(min_z - span * 0.95)
camera.setWorldTransform(camera.buildLookatRotation(target, hou.Vector3(0.0, 1.0, 0.0)))
label(camera, "Wide shot of the ride; graph is pinned to the bottom")

# --- Pin the speed graph to a strip along the bottom of the camera frame.
cam_pos = hou.Vector3(
    camera.parm("tx").eval(), camera.parm("ty").eval(), camera.parm("tz").eval()
)
target_pos = hou.Vector3(
    target.parm("tx").eval(), target.parm("ty").eval(), target.parm("tz").eval()
)
direction = target_pos - cam_pos
direction = direction / direction.length()
rows = camera.worldTransform().asTupleOfTuples()
cam_right = hou.Vector3(rows[0][0], rows[0][1], rows[0][2])
cam_up = hou.Vector3(rows[1][0], rows[1][1], rows[1][2])
distance = span * 0.55
cam_back = hou.Vector3(rows[2][0], rows[2][1], rows[2][2])
visible_height = 2.0 * distance * ((36.0 * height / width) / (2.0 * focal))
visible_width = visible_height * width / height
graph_points = [hou.Vector3(p.position()) for p in plot.geometry().points()]
local_width = max(p.x() for p in graph_points)
local_height = max(p.y() for p in graph_points)
graph_scale = (visible_width * 0.40) / local_width
graph_width = local_width * graph_scale
graph_height = local_height * graph_scale
center = cam_pos + direction * distance - cam_up * (visible_height * 0.37)
origin = center - cam_right * (graph_width * 0.5) - cam_up * (graph_height * 0.5)

# Build the transform from the camera basis directly: local X = screen right,
# local Y = screen up, local Z = toward the camera.
graph_matrix = hou.Matrix4((
    (cam_right.x() * graph_scale, cam_right.y() * graph_scale, cam_right.z() * graph_scale, 0.0),
    (cam_up.x() * graph_scale, cam_up.y() * graph_scale, cam_up.z() * graph_scale, 0.0),
    (cam_back.x(), cam_back.y(), cam_back.z(), 0.0),
    (origin.x(), origin.y(), origin.z(), 1.0),
))
graph.setWorldTransform(graph_matrix)

key = obj.createNode("hlight", "key_light")
key.setPosition((-1.0, 11.0))
key.parm("light_type").set(7)  # distant
key.parm("light_intensity").set(1.5)
key.parm("rx").set(-62.0)
key.parm("ry").set(28.0)

fill = obj.createNode("hlight", "fill_light")
fill.setPosition((-1.0, 12.0))
fill.parm("light_type").set(2)  # grid area
fill.parm("light_intensity").set(0.8)
fill.parm("areasize1").set(30.0)
fill.parm("areasize2").set(30.0)
fill.parm("rx").set(-90.0)
fill.parm("tx").set(center_x)
fill.parm("ty").set(span * 0.7)
fill.parm("tz").set(center_z)

for obj_node in (track, graph, rails, ties, supports, cart, scenery, ground, key, fill):
    obj_node.setGenericFlag(hou.nodeFlag.Render, True)

# --- Render node.
render_dir = os.path.join(ROOT, cfg["render"]["output_dir"]).replace("\\", "/")
os.makedirs(render_dir, exist_ok=True)
rop = hou.node("/out").createNode("ifd", "mantra")
rop.setPosition((0.0, 0.0))
rop.parm("camera").set(camera.path())
rop.parm("vm_picture").set(os.path.join(render_dir, "frame.$F4.png").replace("\\", "/"))
samples = int(cfg["render"]["samples"])
rop.parm("vm_samplesx").set(samples)
rop.parm("vm_samplesy").set(samples)
label(rop, "Mantra, %dx%d, %d pixel samples" % (resolution[0], resolution[1], samples))

# Fast viewport-style renderer used for the final animation.
gl_rop = hou.node("/out").createNode("opengl", "opengl")
gl_rop.setPosition((0.0, -4.0))
gl_rop.parm("camera").set(camera.path())
gl_rop.parm("picture").set(os.path.join(render_dir, "frame.$F4.png").replace("\\", "/"))
label(gl_rop, "OpenGL animation, %dx%d" % (resolution[0], resolution[1]))

# Sky gradient: OpenGL uses the ROP background image, Mantra uses the camera's.
sky_image = os.path.join(ROOT, "config", "sky.png").replace("\\", "/")
gl_rop.parm("bgimage").set(sky_image)
camera.parm("vm_bgenable").set(1)
camera.parm("vm_background").set(sky_image)

for node in (rails_source, rails_sop, ties_source, ties_sop,
             supports_source, supports_sop, cart_source, cart_sop,
             scenery_source, scenery_sop, ground_mat, backdrop_mat):
    cook(node)

duration = cart_motion.total_time(validation.geometry())
fps = float(cfg["constants"]["fps"])
end_frame = int(math.ceil(duration * fps)) + 2
rop.parm("trange").set(1)
rop.parm("f1").set(1)
rop.parm("f2").set(end_frame)
gl_rop.parm("trange").set(1)
gl_rop.parm("f1").set(1)
gl_rop.parm("f2").set(end_frame)
try:
    hou.setFrameRange(1, end_frame)
except AttributeError:
    pass
hou.setFrame(1)

os.makedirs(os.path.dirname(HIP_PATH), exist_ok=True)
hou.hipFile.save(HIP_PATH)

print("BUILD OK -> %s" % HIP_PATH)
print("track points: %d" % len(validation.geometry().points()))
print("track length: %.3f m" % validation.geometry().floatAttribValue("L"))
print("ride time: %.2f s (%d frames at %.1f fps)" % (duration, end_frame, fps))
print("stalls: %d" % validation.geometry().intAttribValue("stall_count"))
print("bank violations: %d" % validation.geometry().intAttribValue("over_bank_count"))
print("max bank: %.2f deg" % validation.geometry().floatAttribValue("max_bank_deg"))
print("tie count: %d" % ties_sop.geometry().intAttribValue("tie_count"))
print("supports: %d" % supports_sop.geometry().intAttribValue("support_count"))
print("trees: %d" % scenery_sop.geometry().intAttribValue("tree_count"))
