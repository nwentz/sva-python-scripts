"""SOP: an animated three-car train driven by the shared motion model."""

import bisect
import os
import sys

import hou

_root = os.environ.get("RC_PROJECT_ROOT") or os.path.dirname(hou.expandString("$HIP"))
_scripts = os.path.join(_root, "scripts").replace("\\", "/")
if _scripts not in sys.path:
    sys.path.insert(0, _scripts)
import rc_config  # noqa: E402
import cart_motion  # noqa: E402
import frame_geometry as fg  # noqa: E402

cfg = rc_config.load()
geometry = cfg["geometry"]
fps = float(cfg["constants"]["fps"])

geo = hou.pwd().geometry()
track = hou.pwd().inputs()[0].geometry()
geo.clear()  # drop the merged reference polyline
material = fg.material_attrib(geo)
a_color = fg.color_attrib(geo)
points = track.points()
distances = [p.attribValue("dist") for p in points]

body_color = tuple(geometry["cart_color"])
seat_color = tuple(geometry["cart_seat_color"])
wheel_color = tuple(geometry["wheel_color"])


def sample_at(distance):
    # The train loops: when the lead car wraps to the start, trailing cars
    # must wrap to the far end instead of piling up at distance zero.
    length = min(distances[-1], cart_motion.LOOP_DISTANCE)
    distance = distance % length if length > 0.0 else 0.0
    i = max(0, min(len(points) - 2, bisect.bisect_right(distances, distance) - 1))
    span = distances[i + 1] - distances[i]
    f = (distance - distances[i]) / span if span > 0.0 else 0.0
    near, far = points[i], points[i + 1]

    def mix(name, vector=False):
        a, b = near.attribValue(name), far.attribValue(name)
        if vector:
            return fg.unit(fg.v3(a) + (fg.v3(b) - fg.v3(a)) * f)
        return a + (b - a) * f

    position = fg.v3(near.position()) + (fg.v3(far.position()) - fg.v3(near.position())) * f
    return position, mix("tangent", True), mix("up", True), mix("side", True), mix("speed")


lead = cart_motion.distance_at_frame(track, int(round(hou.frame())), fps)
car_count = int(geometry["cart_count"])
spacing = float(geometry["car_spacing"])
built = 0
for car in range(car_count):
    distance = lead - car * spacing
    if distance < 0.0:
        continue
    position, tangent, up, side, speed = sample_at(distance)

    body_center = position + up * (
        float(geometry["rail_height"])
        + float(geometry["cart_floor_offset"])
        + float(geometry["cart_height"]) * 0.5
    )
    fg.add_box(geo, body_center, tangent, up, side,
               float(geometry["cart_length"]), float(geometry["cart_width"]),
               float(geometry["cart_height"]), "/obj/materials/cart",
               material, body_color, a_color)

    if car == 0:
        nose_center = body_center + tangent * (float(geometry["cart_length"]) * 0.58)
        fg.add_box(geo, nose_center, tangent, up, side,
                   0.9, float(geometry["cart_width"]) * 0.8,
                   float(geometry["cart_height"]) * 0.7,
                   "/obj/materials/cart", material, body_color, a_color)

    for along in (-0.22, 0.22):
        seat = body_center + tangent * (float(geometry["cart_length"]) * along) + up * (
            float(geometry["cart_height"]) * 0.62
        )
        fg.add_box(geo, seat, tangent, up, side,
                   0.18, float(geometry["cart_width"]) * 0.7,
                   float(geometry["cart_height"]) * 0.5,
                   "/obj/materials/cart_roof", material, seat_color, a_color)
        fg.add_beam(geo,
                    seat + side * (float(geometry["cart_width"]) * 0.35) + tangent * 0.2,
                    seat - side * (float(geometry["cart_width"]) * 0.35) + tangent * 0.2,
                    0.05, "/obj/materials/wheel", material, wheel_color, a_color)

    wheel_radius = float(geometry["wheel_radius"])
    wheel_center = body_center + up * (
        -float(geometry["cart_height"]) * 0.5 - wheel_radius * 0.35
    )
    for along in (-0.32, 0.32):
        for across in (-0.5, 0.5):
            center = (
                wheel_center
                + tangent * (float(geometry["cart_length"]) * along)
                + side * (float(geometry["cart_width"]) * across)
            )
            fg.add_cylinder(geo, center, side, tangent, up, wheel_radius,
                            float(geometry["wheel_half_width"]),
                            "/obj/materials/wheel", material, wheel_color, a_color)

    built += 1

geo.addAttrib(hou.attribType.Global, "cart_dist", lead)
geo.addAttrib(hou.attribType.Global, "cart_speed", sample_at(lead)[4])
geo.addAttrib(hou.attribType.Global, "car_count_visible", built)
