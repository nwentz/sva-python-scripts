"""Build the complete procedural rollercoaster scene by driving Houdini's API.

Run with:
    hython scripts/build.py

Every SOP reads config/track.json at cook time, so editing a hill height or a
turn radius is a data change rather than a remodel. The scene includes the
track, the shared frames, rails, ties, the animated cart, the live speed graph,
a stage, and a Mantra render node.
"""

import json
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
    except Exception as exc:
        for error in node.errors():
            print("COOK ERROR", node.path(), repr(error))
        print("COOK EXC", node.path(), repr(exc))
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
make_photo_material("groundcover", (1.0, 1.0, 1.0), 0.95)
make_photo_material("ground", (0.22, 0.34, 0.16), 0.98)
make_material("graph", (1.0, 1.0, 1.0), 0.5, emit=1.0, point_color=True)
make_material("graph_panel", (0.04, 0.09, 0.15), 0.9, emit=0.7)
make_material("tunnel", (1.0, 1.0, 1.0), 1.0, point_color=True)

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

# --- Dark tunnel around the underground return (visible only from the POV).
tunnel = obj.createNode("geo", "tunnel")
tunnel.setPosition((-4.0, 7.5))
label(tunnel, "Underground powered return tunnel")
tunnel_source = merge_into(tunnel, "track_source", "/obj/track/OUT", (0.0, 0.0),
                           "Shared frames")
tunnel_sop = python_sop(tunnel, "build_tunnel", "tunnel.py", (3.0, 0.0),
                        "Dark tube around the return path", tunnel_source)
tunnel_out = tunnel.createNode("output", "OUT")
tunnel_out.setInput(0, tunnel_sop)
tunnel_out.setPosition((6.0, 0.0))
finish(tunnel, tunnel_out)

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

# --- Labs Biome: a real ecosystem driven by climate, soil and competition.
# This follows the SideFX Labs Biome toolset documented at sidefx.com/docs,
# using Biome Attributes to Terrain, Biome Attributes Evolve, a chain of
# Biome Plant Define SOPs and Biome Plant Scatter.  The scatter points are
# filtered by species and the plants are instanced with Copy to Points.
biome = obj.createNode("geo", "biome")
biome.setPosition((-4.0, 11.0))
label(biome, "Labs Biome: climate-driven trees, shrubs and ferns")

hf = biome.createNode("heightfield", "terrain_hf")
hf.setPosition((0.0, 1.0))
hf.parm("sizex").set(float(cfg["geometry"]["terrain_size"]))
hf.parm("sizey").set(float(cfg["geometry"]["terrain_size"]))
hf.parm("gridspacing").set(2.0)
label(hf, "Heightfield matching the polygon terrain")

HEIGHT_VEX = """
float h = 2.2 * (sin(@P.x*0.018+0.4)*cos(@P.z*0.015-0.28)
              + 0.5*sin(@P.x*0.0378+@P.z*0.0195+0.8));
h += 1.1 * (sin(@P.x*0.052+1.7)*cos(@P.z*0.041-1.19)
          + 0.5*sin(@P.x*0.109+@P.z*0.053+3.4));
h += 0.35*sin(@P.x*0.16+@P.z*0.11);
h += 0.12*sin(@P.x*0.41-@P.z*0.37);
float far = max(0.0, -@P.z-25.0)/140.0;
h += 9.0*far*far;
@height = h;
"""
set_height = biome.createNode("volumewrangle", "set_height")
set_height.setPosition((3.0, 1.0))
set_height.setInput(0, hf)
set_height.parm("snippet").set(HEIGHT_VEX)
label(set_height, "Same rolling hills as terrain.py, in VEX")

attrs = biome.createNode("labs::biome_attributes_to_terrain::1.1", "biome_attributes")
attrs.setPosition((6.0, 1.0))
attrs.setInput(0, set_height)
attrs.parm("temperature").set(12.0)
attrs.parm("precipitation").set(1300.0)
attrs.parm("soil").set(1.0)
label(attrs, "Base temperate climate: 12 C, 1300 mm rain")

evolve = biome.createNode("labs::biome_attributes_evolve::1.1", "biome_evolve")
evolve.setPosition((9.0, 1.0))
evolve.setInput(0, attrs)
evolve.parm("evolvetemp").set(1)
evolve.parm("lapserate").set(5.5)
evolve.parm("removebynoise").set(1)
evolve.parm("basesoil").set(0.8)
evolve.parm("intensity").set(0.4)
evolve.parm("elementsize").set(60.0)
label(evolve, "Elevation lapse rate, rain shadow and soil variation")

def plant_define(name, node_name, position, temp, prec, density, kind, source=None):
    node = biome.createNode("labs::biome_plant_define::1.3", node_name)
    node.setPosition(position)
    if source is not None:
        node.setInput(0, source)
    node.parm("plantname").set(name)
    node.parm("templower").set(temp[0])
    node.parm("temppref").set(temp[1])
    node.parm("tempupper").set(temp[2])
    node.parm("preclower").set(prec[0])
    node.parm("precpref").set(prec[1])
    node.parm("precupper").set(prec[2])
    node.parm("densitymax").set(density)
    node.parm("type").set(kind)
    return node

trees_def = plant_define("BroadleafTree", "define_tree", (0.0, -2.0),
                         (2.0, 12.0, 22.0), (700.0, 1300.0, 2200.0), 0.04, 0)
shrubs_def = plant_define("Shrub", "define_shrub", (3.0, -2.0),
                          (0.0, 10.0, 26.0), (600.0, 1200.0, 2400.0), 0.45, 1, trees_def)
ferns_def = plant_define("Fern", "define_fern", (6.0, -2.0),
                         (0.0, 9.0, 24.0), (800.0, 1500.0, 2600.0), 1.20, 1, shrubs_def)
label(ferns_def, "Species library: tree, shrub and fern")

bio_scatter = biome.createNode("labs::biome_plant_scatter::1.0", "biome_scatter")
bio_scatter.setPosition((9.0, -2.0))
bio_scatter.setInput(0, ferns_def)
bio_scatter.setInput(1, evolve)
bio_scatter.parm("mode").set(0)
bio_scatter.parm("spacing").set(8.0)
bio_scatter.parm("densitymultiplier").set(0.18)
bio_scatter.parm("seed").set(27)
# No debug spheres for missing variants: drop those points instead.
bio_scatter.parm("replacewith2").set(0)
bio_scatter.parm("replacewith").set(0)
label(bio_scatter, "Viability-driven scatter with species competition")

track_for_biome = merge_into(biome, "track_source", "/obj/track/OUT", (6.0, -4.0),
                             "Track centreline for plant clearance")

def species_code(filename, species, cam_x=0.0, cam_z=0.0):
    return (sop_code(filename)
            .replace("@@SPECIES@@", species)
            .replace("@@CAM_X@@", str(float(cam_x)))
            .replace("@@CAM_Z@@", str(float(cam_z))))

# One prototype and one Copy to Points chain per species.
biome_outputs = []
for species_index, (species, proto_file) in enumerate((
        ("BroadleafTree", "biome_tree_prototype.py"),
        ("Shrub", "biome_shrub_prototype.py"),
        ("Fern", "groundcover_prototype.py"))):
    y = -6.0 - species_index * 3.0
    proto = biome.createNode("python", "proto_%s" % species)
    proto.setPosition((0.0, y))
    proto.parm("python").set(sop_code(proto_file))
    label(proto, "%s prototype" % species)

    filt = biome.createNode("python", "points_%s" % species)
    filt.setPosition((3.0, y))
    filt.parm("python").set(species_code("biome_points.py", species))
    filt.setInput(0, bio_scatter)
    filt.setInput(1, track_for_biome)
    label(filt, "Biome %s points, clear of the track" % species)

    copy = biome.createNode("copytopoints", "copy_%s" % species)
    copy.setPosition((6.0, y))
    copy.setInput(0, proto)
    copy.setInput(1, filt)
    copy.parm("pack").set(0)
    label(copy, "Instance %s plants" % species)

    biome_outputs.append((species, proto, filt, copy))

biome_merge = biome.createNode("merge", "merge_plants")
biome_merge.setPosition((10.0, -8.0))
for i, (_, _, _, copy) in enumerate(biome_outputs):
    biome_merge.setInput(i, copy)
biome_out = biome.createNode("output", "OUT")
biome_out.setInput(0, biome_merge)
biome_out.setPosition((12.0, -8.0))
finish(biome, biome_out)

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

# Lock the overview shot: track edits must not move the camera or the graph.
LOCKED_AIM = (73.83243917809263, 10.734967367298395, -50.937072846248896)
LOCKED_CAM = (12.665093667195144, 65.03146988318687, -180.06813559147693)
aim = hou.Vector3(*LOCKED_AIM)

target = obj.createNode("null", "cam_target")
target.parm("tx").set(aim.x())
target.parm("ty").set(aim.y())
target.parm("tz").set(aim.z())

camera = obj.createNode("cam", "camera")
camera.setPosition((-1.0, 10.0))
camera.parm("resx").set(width)
camera.parm("resy").set(height)
camera.parm("focal").set(focal)
cam_pos = hou.Vector3(*LOCKED_CAM)
camera.parm("tx").set(cam_pos.x())
camera.parm("ty").set(cam_pos.y())
camera.parm("tz").set(cam_pos.z())
camera.setWorldTransform(camera.buildLookatRotation(target, world_up))
label(camera, "Low three-quarter shot; ride fills the frame, graph docked bottom-right")

# The filter needs the final camera position to clear foreground plants.
for species, _, filt, _ in biome_outputs:
    filt.parm("python").set(species_code("biome_points.py", species, cam_pos.x(), cam_pos.z()))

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
# Use the camera's actual view direction (-screen_back).  The `forward`
# variable above points the opposite way and would put the panel behind the
# lens; that is why the old computed transform rendered nothing.
panel_center = (
    cam_pos - screen_back * graph_distance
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
# Keep the original on-screen basis and origin (the computed one above put the
# panel just outside the frustum) but rescale for the current panel width.  The
# old plot was ~322 m wide at scale 0.01696 -> ~5.5 m on screen; preserve that
# world size so the inset stays in the lower-right at any track length.
target_world_width = 10.5
fit_scale = target_world_width / local_width
# Old on-screen basis (unit rows) from the previously working locked inset.
old_basis = (
    (-0.903783, 0.0, 0.428043),
    (0.152135, 0.935037, 0.321023),
    (-0.40016808613614235, 0.3552177606235727, -0.8447992929540785),
)
rows = [
    [old_basis[0][c] * fit_scale for c in range(3)] + [0.0],
    [old_basis[1][c] * fit_scale for c in range(3)] + [0.0],
    list(old_basis[2]) + [0.0],
    # Shift left along screen-right so the larger inset keeps its right margin.
    [
        16.627015655564907 - old_basis[0][0] * 2.4,
        42.78121218469411 - old_basis[0][1] * 2.4,
        -146.06667297351444 - old_basis[0][2] * 2.4,
        1.0,
    ],
]
graph.setWorldTransform(hou.Matrix4(tuple(tuple(row) for row in rows)))
print("graph inset: local width %.2f, scale %.6f, world width %.2f m" %
      (local_width, fit_scale, local_width * fit_scale))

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

# The track object holds the validation centreline, painted green as a
# diagnostic. Other objects merge it as a geometry reference, but rendering it
# leaves a stray green line through the rails. Keep it cookable, never render it.
track.setGenericFlag(hou.nodeFlag.Render, False)
for child in track.children():
    child.setGenericFlag(hou.nodeFlag.Render, False)
for obj_node in (graph, rails, ties, supports, tunnel, cart, ground,
                 biome, sun, sky_light, env, fill):
    obj_node.setGenericFlag(hou.nodeFlag.Render, True)

# --- Render node.
render_dir = os.path.join(ROOT, cfg["render"]["output_dir"]).replace("\\", "/")
os.makedirs(render_dir, exist_ok=True)
rop = hou.node("/out").createNode("ifd", "mantra")
rop.setPosition((0.0, 0.0))
rop.parm("camera").set(camera.path())
rop.parm("vm_picture").set(os.path.join(render_dir, "frame.$F4.png").replace("\\", "/"))
rop.parm("excludeobject").set(track.path())
mantra_samples = int(cfg["render"]["mantra_samples"])
rop.parm("vm_samplesx").set(mantra_samples)
rop.parm("vm_samplesy").set(mantra_samples)
label(rop, "Mantra PBR, %dx%d, %d pixel samples" % (resolution[0], resolution[1], mantra_samples))

# Fast viewport-style renderer used for the final animation.
gl_rop = hou.node("/out").createNode("opengl", "opengl")
gl_rop.setPosition((0.0, -4.0))
gl_rop.parm("camera").set(camera.path())
gl_rop.parm("picture").set(os.path.join(render_dir, "frame.$F4.png").replace("\\", "/"))
# vobjects='*' ignores object-level render flags, so explicitly exclude the
# diagnostic track centreline (the stray green line through the rails).
gl_rop.parm("excludeobjects").set(track.path())
gl_rop.parm("vobjects").set("* ^%s/OUT" % track.path())
gl_rop.parm("shadingmode").set("smooth")  # shaded geometry, not hidden-line
gl_rop.parm("usetextures").set(1)
gl_rop.parm("hqlighting").set(1)
gl_rop.parm("lightsamples").set(8)
gl_rop.parm("shadows").set(1)
gl_rop.parm("ambocclusion").set(1)
gl_rop.parm("aamode").set("aa8")
gl_rop.parm("uniformfog").set(1)
gl_rop.parm("fogdensity").set(0.0028)
gl_rop.parm("fogcolorr").set(0.62)
gl_rop.parm("fogcolorg").set(0.72)
gl_rop.parm("fogcolorb").set(0.78)
gl_rop.parm("fogrange1").set(60.0)
gl_rop.parm("fogrange2").set(280.0)
label(gl_rop, "OpenGL animation, %dx%d" % (resolution[0], resolution[1]))

# Sky: OpenGL uses the ROP background image generated from Houdini's Sky Field
# noise (scripts/make_sky.py).  Mantra uses the physical sky envlight above for
# lighting; its camera background stays off because it renders white in 22.0.
gl_rop.parm("bgimage").set(SKY_IMAGE)
camera.parm("vm_bgenable").set(0)

for node in (rails_source, rails_sop, ties_source, ties_sop,
             supports_source, supports_sop, tunnel_source, tunnel_sop,
             cart_source, cart_sop,
             ground_source, ground_sop, hf, set_height, attrs, evolve,
             bio_scatter):
    cook(node)
for _, proto, filt, copy in biome_outputs:
    cook(proto)
    cook(filt)
    cook(copy)

duration = cart_motion.total_time(validation.geometry())
fps = float(cfg["constants"]["fps"])
# One lap is snapped to exactly this many frames, so the wrap falls between
# the last frame and frame 1 instead of inside the clip. No +2 padding: an
# extra frame after the wrap made the last frame show the cart already down
# the track and broke the repeat.
end_frame = cart_motion.lap_frames(validation.geometry(), fps)
for render_rop in (rop, gl_rop):
    render_rop.parm("trange").set(1)
    for parm_name, value in (("f1", 1), ("f2", end_frame)):
        parm = render_rop.parm(parm_name)
        # The ifd ROP ships $FSTART/$FEND expressions: a plain set() is
        # overwritten by the expression, so remove it first.
        parm.deleteAllKeyframes()
        parm.set(value)
hou.playbar.setFrameRange(1, end_frame)
hou.setFrame(1)

os.makedirs(os.path.dirname(HIP_PATH), exist_ok=True)
hou.hipFile.save(HIP_PATH)

print("BUILD OK -> %s" % HIP_PATH)
print("track points: %d" % len(validation.geometry().points()))
print("track length: %.3f m" % validation.geometry().floatAttribValue("L"))
print("ride time: %.4f s -> snapped to %d whole frames at %.1f fps (seamless loop)" %
      (duration, end_frame, fps))
print("stalls: %d" % validation.geometry().intAttribValue("stall_count"))
print("bank violations: %d" % validation.geometry().intAttribValue("over_bank_count"))
print("max bank: %.2f deg" % validation.geometry().floatAttribValue("max_bank_deg"))
print("tie count: %d" % ties_sop.geometry().intAttribValue("tie_count"))
print("supports: %d" % supports_sop.geometry().intAttribValue("support_count"))
for species, _, filt, _ in biome_outputs:
    print("%s instances: %d" % (species, filt.geometry().intAttribValue("species_count")))
