"""SOP: control points -> smooth centerline spline.

Turns are described by radius + signed angle and vertical loops by a radius,
so editing the track is a data change in config/track.json. The route is sampled
into control points, then a uniform Catmull-Rom spline is built through them.
The downstream Resample SOP enforces even arc-length spacing. Loop points carry
an `in_loop` flag so scenery such as support towers can skip them.
"""

import math
import os
import sys

import hou

_root = os.environ.get("RC_PROJECT_ROOT") or os.path.dirname(hou.expandString("$HIP"))
_scripts = os.path.join(_root, "scripts").replace("\\", "/")
if _scripts not in sys.path:
    sys.path.insert(0, _scripts)
import rc_config  # noqa: E402

cfg = rc_config.load()
geo = hou.pwd().geometry()
spacing = float(cfg["control_point_spacing"])
subdiv = int(cfg["spline_subdivisions"])


def rotate_y(vec, angle):
    """Rotate (x, y, z) about +Y. +angle turns left when travelling +X."""
    x, y, z = vec
    c, s = math.cos(angle), math.sin(angle)
    return (x * c + z * s, y, -x * s + z * c)


def height_slopes(knots):
    """Monotone cubic slopes: continuous height *and* continuous grade.

    Piecewise-linear knots made the spline curvature jump at every hill
    crest, which showed up as a sharp kink in the POV. Fritsch-Carlson slope
    limiting keeps each hill monotonic while flattening the crests and
    valleys, so the sampled centreline stays smooth.
    """
    n = len(knots)
    secants = [(knots[i + 1][1] - knots[i][1])
               / (knots[i + 1][0] - knots[i][0]) for i in range(n - 1)]
    slopes = [0.0] * n
    slopes[0], slopes[-1] = secants[0], secants[-1]
    for i in range(1, n - 1):
        if secants[i - 1] * secants[i] <= 0.0:
            slopes[i] = 0.0
            continue
        h_prev = knots[i][0] - knots[i - 1][0]
        h_next = knots[i + 1][0] - knots[i][0]
        w1, w2 = 2.0 * h_next + h_prev, h_next + 2.0 * h_prev
        slopes[i] = (w1 + w2) / (w1 / secants[i - 1] + w2 / secants[i])
    return slopes


def height_at(knots, t, slopes):
    """Monotone cubic Hermite height from [(fraction, height), ...]."""
    if t <= knots[0][0]:
        return knots[0][1]
    for i, ((t0, h0), (t1, h1)) in enumerate(zip(knots, knots[1:])):
        if t <= t1:
            dt = t1 - t0
            s = (t - t0) / dt if dt > 0.0 else 0.0
            s2, s3 = s * s, s * s * s
            return ((2.0 * s3 - 3.0 * s2 + 1.0) * h0
                    + (s3 - 2.0 * s2 + s) * dt * slopes[i]
                    + (-2.0 * s3 + 3.0 * s2) * h1
                    + (s3 - s2) * dt * slopes[i + 1])
    return knots[-1][1]


def catmull_rom(p0, p1, p2, p3, t):
    t2, t3 = t * t, t * t * t
    return tuple(
        0.5
        * (
            2.0 * p1[i]
            + (-p0[i] + p2[i]) * t
            + (2.0 * p0[i] - 5.0 * p1[i] + 4.0 * p2[i] - p3[i]) * t2
            + (-p0[i] + 3.0 * p1[i] - 3.0 * p2[i] + p3[i]) * t3
        )
        for i in range(3)
    )


# Walk the route, emitting control points. x/z are horizontal, y is height.
control = []
radii = []
loop_flags = []
x = z = 0.0
heading = 0.0
for segment in cfg["route"]:
    kind = segment["kind"]
    if kind == "straight":
        knots = segment["heights"]
        slopes = height_slopes(knots)
        length = float(segment["length"])
        count = max(2, int(math.ceil(length / spacing)))
        dx, dz = math.cos(heading), math.sin(heading)
        for i in range(count):
            t = i / float(count)
            control.append((x + dx * length * t, height_at(knots, t, slopes), z + dz * length * t))
            radii.append(0.0)
            loop_flags.append(0.0)
        x += dx * length
        z += dz * length
    elif kind == "turn":
        knots = segment["heights"]
        slopes = height_slopes(knots)
        radius = float(segment["radius"])
        sweep = math.radians(float(segment["degrees"]))
        sign = 1.0 if segment["direction"] == "left" else -1.0
        arc = radius * abs(sweep)
        count = max(3, int(math.ceil(arc / spacing)))
        dx, dz = math.cos(heading), math.sin(heading)
        left = (dz, -dx)  # left of travel in the x/z plane
        cx, cz = x + sign * radius * left[0], z + sign * radius * left[1]
        ox, oz = x - cx, z - cz
        for i in range(count):
            t = i / float(count)
            rx, _, rz = rotate_y((ox, 0.0, oz), sign * sweep * t)
            control.append((cx + rx, height_at(knots, t, slopes), cz + rz))
            radii.append(sign * radius)
            loop_flags.append(0.0)
        rx, _, rz = rotate_y((ox, 0.0, oz), sign * sweep)
        x, z = cx + rx, cz + rz
        # rotate_y(+angle) maps +X toward -Z, so a left turn *decreases* the
        # (cos, sin) heading angle. Keeping this in step with the arc avoids a
        # hairpin at the junction that would flip the transported frame.
        heading -= sign * sweep
    elif kind == "loop":
        # A vertical circle in the current direction of travel, with a slow
        # lateral drift so it exits beside the approach instead of running
        # the descending rail back through the incoming track at the bottom.
        radius = float(segment["radius"])
        bottom = float(segment["height"])
        arc = 2.0 * math.pi * radius
        # Loops are the tightest curvature in the ride: sample them twice as
        # densely as straights so the Catmull-Rom fit does not cut corners.
        count = max(24, int(math.ceil(arc / (spacing * 0.5))))
        dx, dz = math.cos(heading), math.sin(heading)
        left = (dz, -dx)
        drift = float(cfg["geometry"]["loop_lateral_offset"])
        vertical = float(cfg["geometry"].get("loop_vertical_scale", 1.0))
        for i in range(count):
            theta = 2.0 * math.pi * i / float(count)
            shift = drift * theta / (2.0 * math.pi)
            control.append((
                x + dx * radius * math.sin(theta) + left[0] * shift,
                bottom + radius * vertical * (1.0 - math.cos(theta)),
                z + dz * radius * math.sin(theta) + left[1] * shift,
            ))
            radii.append(0.0)
            loop_flags.append(1.0)
        # Heading is unchanged, but the exit is offset sideways from the entry.
        x += left[0] * drift
        z += left[1] * drift
    else:
        raise ValueError("unknown route kind: %s" % kind)

# Smooth spline through the control points (uniform Catmull-Rom).
smooth = []
smooth_radii = []
smooth_loops = []
for i in range(len(control) - 1):
    p0 = control[max(0, i - 1)]
    p1 = control[i]
    p2 = control[i + 1]
    p3 = control[min(len(control) - 1, i + 2)]
    for j in range(subdiv):
        t = j / float(subdiv)
        smooth.append(catmull_rom(p0, p1, p2, p3, t))
        smooth_radii.append(radii[i] + (radii[i + 1] - radii[i]) * t)
        smooth_loops.append(loop_flags[i] + (loop_flags[i + 1] - loop_flags[i]) * t)
smooth.append(control[-1])
smooth_radii.append(radii[-1])
smooth_loops.append(loop_flags[-1])

a_radius = geo.addAttrib(hou.attribType.Point, "turn_radius", 0.0)
a_loop = geo.addAttrib(hou.attribType.Point, "in_loop", 0.0)
poly = geo.createPolygon()
poly.setIsClosed(False)
for xyz, radius, flag in zip(smooth, smooth_radii, smooth_loops):
    point = geo.createPoint()
    point.setPosition(xyz)
    point.setAttribValue(a_radius, radius)
    point.setAttribValue(a_loop, flag)
    poly.addVertex(point)

geo.addAttrib(hou.attribType.Global, "control_point_count", len(control))
geo.addAttrib(hou.attribType.Global, "loop_count",
              sum(1 for segment in cfg["route"] if segment["kind"] == "loop"))
geo.addAttrib(hou.attribType.Global, "spline_point_count", len(smooth))
