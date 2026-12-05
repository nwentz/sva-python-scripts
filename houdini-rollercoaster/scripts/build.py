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
SKY_IMAGE = os.path.join(ROOT, "config", "sky.png").replace("\\", "/")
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


def make_photo_material(name, color, roughness=0.85, point_color=True):
    """Physically lit PBR material for the Mantra stills.

    No emission: the surface is lit by the sky and sun lights below. Point
    colours from the SOPs provide per-tree and per-plank variation.
    """
    node = MATERIALS.createNode("principledshader", name)
    node.parm("basecolorr").set(color[0])
    node.parm("basecolorg").set(color[1])
    node.parm("basecolorb").set(color[2])
    node.parm("rough").set(roughness)
    node.parm("metallic").set(0.0)
    if point_color:
        node.parm("basecolor_usePointColor").set(1)
    return node


hou.hipFile.clear()
obj = hou.node("/obj")

MATERIALS = obj.createNode("matnet", "materials")
MATERIALS.setPosition((-4.0, -6.0))
# Point colours are written by every SOP, so both Mantra and the fast OpenGL
# render show the same materials instead of relying on weak scene lights.
make_photo_material("rail", (1.0, 1.0, 1.0), 0.82)
make_photo_material("tie", (1.0, 1.0, 1.0), 0.88)
make_photo_material("support", (1.0, 1.0, 1.0), 0.90)
make_photo_material("cart", (1.0, 1.0, 1.0), 0.42)
make_photo_material("cart_roof", (1.0, 1.0, 1.0), 0.55)
make_photo_material("wheel", (1.0, 1.0, 1.0), 0.60)
make_photo_material("tree", (1.0, 1.0, 1.0), 0.92)
make_photo_material("ground", (0.10, 0.17, 0.06), 0.98)
make_material("graph", (1.0, 1.0, 1.0), 0.5, emit=1.0, point_color=True)
make_material("graph_panel", (0.04, 0.09, 0.15), 0.9, emit=0.7)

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

# --- Rolling green hillside.
ground = obj.createNode("geo", "ground")
ground.setPosition((-4.0, 10.0))
label(ground, "Fractal forested hillside")
ground_source = merge_into(ground, "track_source", "/obj/track/OUT", (0.0, 0.0),
                           "Centreline reference")
ground_sop = python_sop(ground, "build_terrain", "terrain.py", (3.0, 0.0),
                        "Heightfield-style rolling hills with grass colour",
                        ground_source)
ground_out = ground.createNode("output", "OUT")
ground_out.setInput(0, ground_sop)
finish(ground, ground_out)

# --- Dense broadleaf forest.
scenery = obj.createNode("geo", "scenery")
scenery.setPosition((-4.0, 11.0))
label(scenery, "Broadleaf forest around the ride")
scenery_source = merge_into(scenery, "track_source", "/obj/track/OUT", (0.0, 0.0), "Avoid the track")
scenery_sop = python_sop(scenery, "build_scenery", "scenery.py", (3.0, 0.0),
                         "Trunks and layered broadleaf crowns", scenery_source)
scenery_out = scenery.createNode("output", "OUT")
scenery_out.setInput(0, scenery_sop)
scenery_out.setPosition((6.0, 0.0))
finish(scenery, scenery_out)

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

# --- Frame the ride, not the whole field of trees.
# A low three-quarter view keeps the coaster large and leaves sky for clouds.
resolution = cfg["render"]["resolution"]
width, height = int(resolution[0]), int(resolution[1])
focal = 38.0
aperture = 36.0
world_up = hou.Vector3(0.0, 1.0, 0.0)
horizontal = hou.Vector3(-0.45, 0.0, -0.95).normalized()
forward = -(horizontal + world_up * 0.38)
forward = forward.normalized()
view_right = forward.cross(world_up).normalized()
view_up = view_right.cross(forward).normalized()

# Perspective fit: find the camera distance that keeps every track point
# inside the usable frame. The plot gets the bottom 20% of the frame.
tan_h = (aperture * 0.5) / focal
tan_v = ((aperture * height / width) * 0.5) / focal
# Deliberately overscan: the track runs past both edges of the frame so the
# train arrives from off-screen instead of materialising inside the shot.
fit_h = tan_h / 0.78
fit_v = tan_v * 0.95
ride_center = hou.Vector3(center_x, center_y, center_z)
projected = []
for point in positions:
    rel = point - ride_center
    projected.append((rel.dot(view_right), rel.dot(view_up), rel.dot(forward)))
# Leave room for the three-car train and the rail structure, which extend
# past the centreline samples used for the fit.
u0 = min(u for u, v, d in projected) - 4.0
u1 = max(u for u, v, d in projected) + 4.0
v0 = min(v for u, v, d in projected) - 2.0
v1 = max(v for u, v, d in projected) + 2.0
u_mid = (u0 + u1) * 0.5
v_mid = (v0 + v1) * 0.5
distance = span * 0.3  # minimum stand-off
for u, v, depth in projected:
    distance = max(distance,
                   abs(u - u_mid) / fit_h - depth,
                   abs(v - v_mid) / fit_v - depth)

visible_height = 2.0 * distance * tan_v
# Centre the projected ride in the upper 80% of the frame; the bottom strip
# is reserved for the graph inset.
aim = ride_center + view_right * u_mid + view_up * (v_mid - visible_height * 0.04)

target = obj.createNode("null", "cam_target")
target.parm("tx").set(aim.x())
target.parm("ty").set(aim.y())
target.parm("tz").set(aim.z())

camera = obj.createNode("cam", "camera")
camera.setPosition((-1.0, 10.0))
camera.parm("resx").set(width)
camera.parm("resy").set(height)
camera.parm("focal").set(focal)
cam_pos = aim - forward * distance
camera.parm("tx").set(cam_pos.x())
camera.parm("ty").set(cam_pos.y())
camera.parm("tz").set(cam_pos.z())
camera.setWorldTransform(camera.buildLookatRotation(target, world_up))
label(camera, "Low three-quarter shot; ride fills the frame, graph docked bottom-right")

# --- Dock the boxed speed graph in the lower-right of the camera frame.
rows = camera.worldTransform().asTupleOfTuples()
screen_right = hou.Vector3(rows[0][0], rows[0][1], rows[0][2])
screen_up = hou.Vector3(rows[1][0], rows[1][1], rows[1][2])
screen_back = hou.Vector3(rows[2][0], rows[2][1], rows[2][2])
graph_distance = distance * 0.25  # in front of the scenery, still screen-locked
visible_height = 2.0 * graph_distance * tan_v
visible_width = visible_height * width / height

# The panel bounds are written by speed_graph.py, so the whole box is fitted.
plot_geo = plot.geometry()
gx0 = plot_geo.floatAttribValue("panel_x0")
gx1 = plot_geo.floatAttribValue("panel_x1")
gy0 = plot_geo.floatAttribValue("panel_y0")
gy1 = plot_geo.floatAttribValue("panel_y1")
local_width = gx1 - gx0
local_height = gy1 - gy0
graph_scale = min((visible_width * 0.32) / local_width,
                  (visible_height * 0.13) / local_height)
graph_width = local_width * graph_scale
graph_height = local_height * graph_scale
panel_center = (
    cam_pos + forward * graph_distance
    + screen_right * (visible_width * 0.47 - graph_width * 0.5)
    - screen_up * (visible_height * 0.47 - graph_height * 0.5)
)
origin = (panel_center
          - screen_right * ((gx0 + gx1) * 0.5 * graph_scale)
          - screen_up * ((gy0 + gy1) * 0.5 * graph_scale))

# Build the transform from the camera basis directly: local X = screen right,
# local Y = screen up, local Z = toward the camera.
graph_matrix = hou.Matrix4((
    (screen_right.x() * graph_scale, screen_right.y() * graph_scale, screen_right.z() * graph_scale, 0.0),
    (screen_up.x() * graph_scale, screen_up.y() * graph_scale, screen_up.z() * graph_scale, 0.0),
    (screen_back.x(), screen_back.y(), screen_back.z(), 0.0),
    (origin.x(), origin.y(), origin.z(), 1.0),
))
graph.setWorldTransform(graph_matrix)

sun = obj.createNode("hlight", "sun_light")
sun.setPosition((-1.0, 11.0))
sun.parm("light_type").set(7)  # distant / sun
sun.parm("light_intensity").set(1.1)
sun.parm("light_colorr").set(1.0)
sun.parm("light_colorg").set(0.94)
sun.parm("light_colorb").set(0.82)
sun.parm("rx").set(-58.0)
sun.parm("ry").set(38.0)

sky_light = obj.createNode("envlight", "sky_light")
sky_light.setPosition((-1.0, 12.0))
sky_light.parm("light_intensity").set(0.55)
sky_light.parm("light_colorr").set(0.62)
sky_light.parm("light_colorg").set(0.73)
sky_light.parm("light_colorb").set(0.90)

# Physical sky environment map for Mantra: Houdini evaluates atmospheric
# scattering, sun direction and ground colour instead of using a flat image.
env = obj.createNode("envlight", "physical_sky")
env.setPosition((-1.0, 14.0))
env.parm("skymap_enable").set(1)
env.parm("skymap_resolution").set(512)
env.parm("skymap_sun_calc_spec").set("towards")  # explicit sun direction
env.parm("skymap_sun_azimuth").set(38.0)
env.parm("skymap_sun_elevation").set(52.0)
env.parm("skymap_sky_color_spec").set("1")  # physically realistic sky
env.parm("skymap_sky_turbidity").set(3.5)
env.parm("skymap_sky_brightness").set(1.4)
env.parm("light_intensity").set(1.0)

fill = obj.createNode("hlight", "fill_light")
fill.setPosition((-1.0, 13.0))
fill.parm("light_type").set(2)  # grid area
fill.parm("light_intensity").set(0.35)
fill.parm("areasize1").set(80.0)
fill.parm("areasize2").set(80.0)
fill.parm("rx").set(-90.0)
fill.parm("tx").set(center_x)
fill.parm("ty").set(span * 0.7)
fill.parm("tz").set(center_z)

for obj_node in (track, graph, rails, ties, supports, cart, scenery, ground,
                 sun, sky_light, env, fill):
    obj_node.setGenericFlag(hou.nodeFlag.Render, True)

# --- Render node.
render_dir = os.path.join(ROOT, cfg["render"]["output_dir"]).replace("\\", "/")
os.makedirs(render_dir, exist_ok=True)
rop = hou.node("/out").createNode("ifd", "mantra")
rop.setPosition((0.0, 0.0))
rop.parm("camera").set(camera.path())
rop.parm("vm_picture").set(os.path.join(render_dir, "frame.$F4.png").replace("\\", "/"))
mantra_samples = int(cfg["render"]["mantra_samples"])
rop.parm("vm_samplesx").set(mantra_samples)
rop.parm("vm_samplesy").set(mantra_samples)
label(rop, "Mantra PBR, %dx%d, %d pixel samples" % (resolution[0], resolution[1], mantra_samples))

# Fast viewport-style renderer used for the final animation.
gl_rop = hou.node("/out").createNode("opengl", "opengl")
gl_rop.setPosition((0.0, -4.0))
gl_rop.parm("camera").set(camera.path())
gl_rop.parm("picture").set(os.path.join(render_dir, "frame.$F4.png").replace("\\", "/"))
gl_rop.parm("shadingmode").set("smooth")  # shaded geometry, not hidden-line
gl_rop.parm("usetextures").set(1)
gl_rop.parm("hqlighting").set(1)
gl_rop.parm("lightsamples").set(8)
gl_rop.parm("shadows").set(1)
gl_rop.parm("ambocclusion").set(1)
gl_rop.parm("aamode").set("aa8")
gl_rop.parm("uniformfog").set(1)
gl_rop.parm("fogdensity").set(0.0018)
gl_rop.parm("fogcolorr").set(0.55)
gl_rop.parm("fogcolorg").set(0.62)
gl_rop.parm("fogcolorb").set(0.68)
gl_rop.parm("fogrange1").set(80.0)
gl_rop.parm("fogrange2").set(320.0)
label(gl_rop, "OpenGL animation, %dx%d" % (resolution[0], resolution[1]))

# Sky gradient: OpenGL uses the ROP background image, Mantra uses the camera's.
gl_rop.parm("bgimage").set(SKY_IMAGE)
camera.parm("vm_bgenable").set(0)  # the sky card supplies the background

for node in (rails_source, rails_sop, ties_source, ties_sop,
             supports_source, supports_sop, cart_source, cart_sop,
             scenery_source, scenery_sop, ground_source, ground_sop):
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
