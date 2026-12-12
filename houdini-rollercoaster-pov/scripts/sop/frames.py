"""SOP: one shared, minimal-rotation frame set plus the physics bank.

Parallel transport keeps the up vector from flipping along the spline. Banking
is then applied as a roll about the tangent, using tan(bank) = v^2/(g*r) and a
hard clamp. Every downstream surface (rails, ties, cart) reads these same
`tangent`, `up` and `side` attributes, so there is only one source of twist.

The transported up vector is blended with the loop curvature normal over a
wide window and then lightly smoothed.  This keeps the roll rate low enough
that swept rails and the POV camera never snap at a loop or turn boundary.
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

constants = rc_config.load()["constants"]
gravity = float(constants["g"])
bank_limit = math.radians(float(constants["bank_limit_deg"]))
geo = hou.pwd().geometry()
points = geo.points()


def unit(vec):
    length = vec.length()
    return vec / length if length > 1.0e-12 else hou.Vector3(0.0, 0.0, 0.0)


def rotate_about(vec, axis, angle):
    """Rodrigues rotation of vec about the unit axis `axis`."""
    cosine, sine = math.cos(angle), math.sin(angle)
    return (
        vec * cosine
        + axis.cross(vec) * sine
        + axis * (axis.dot(vec) * (1.0 - cosine))
    )


def moving_average(values, radius):
    """Centred weighted average; triangular weights keep the ends stable."""
    result = []
    for i in range(len(values)):
        lo, hi = max(0, i - radius), min(len(values), i + radius + 1)
        total = sum(values[j] * (radius + 1 - abs(i - j))
                    for j in range(lo, hi))
        weight = sum(radius + 1 - abs(i - j) for j in range(lo, hi))
        result.append(total / weight if weight > 0.0 else values[i])
    return result


positions = [hou.Vector3(point.position()) for point in points]
count = len(positions)
if count < 2:
    raise ValueError("frames need at least two points")

# A central difference over one 0.35 m sample gives a tangent that wobbles
# by a few degrees between neighbours, especially in the loops. Smoothing
# raw tangents with a wide stencil does not work: across a 180 deg loop the
# vectors oppose each other and cancel. Instead, align each neighbour to the
# current tangent before averaging, so the direction is always preserved.
raw_tangents = []
for i in range(count):
    if i == 0:
        delta = positions[1] - positions[0]
    elif i == count - 1:
        delta = positions[-1] - positions[-2]
    else:
        delta = positions[i + 1] - positions[i - 1]
    raw_tangents.append(unit(delta))

tangents = [raw_tangents[0]]
for i in range(1, count):
    aligned = []
    for j in (i - 1, i, min(i + 1, count - 1)):
        vec = raw_tangents[j]
        aligned.append(vec if vec.dot(tangents[-1]) >= 0.0 else -vec)
    tangents.append(unit(aligned[0] * 0.25 + aligned[1] * 0.5 + aligned[2] * 0.25))

world_up = hou.Vector3(0.0, 1.0, 0.0)
first_up = world_up - tangents[0] * tangents[0].dot(world_up)
if first_up.length() < 1.0e-6:
    first_up = hou.Vector3(0.0, 0.0, 1.0)
up = unit(first_up)

a_tangent = geo.addAttrib(hou.attribType.Point, "tangent", (0.0, 0.0, 0.0))
a_up = geo.addAttrib(hou.attribType.Point, "up", (0.0, 0.0, 0.0))
a_side = geo.addAttrib(hou.attribType.Point, "side", (0.0, 0.0, 0.0))
a_bank = geo.addAttrib(hou.attribType.Point, "bank", 0.0)
a_bank_deg = geo.addAttrib(hou.attribType.Point, "bank_deg", 0.0)
a_raw_bank = geo.addAttrib(hou.attribType.Point, "bank_raw_deg", 0.0)

# Raw demanded bank and the clamped value at every point. A clamped bank
# used to switch from 60 deg to 0 between two 0.35 m samples, twisting the
# rails and the POV camera in a single frame; the applied bank is blended
# over several metres instead.
raw_banks = []
for point in points:
    radius = point.attribValue("turn_radius")
    v2 = point.attribValue("v2")
    raw = 0.0
    applied = 0.0
    if abs(radius) > 1.0e-6 and v2 > 0.0:
        magnitude = math.atan2(v2, gravity * abs(radius))
        # Positive radius is a left turn; roll the up vector toward the
        # inside, which is a negative rotation about the tangent.
        raw = -math.copysign(1.0, radius) * magnitude
        applied = max(-bank_limit, min(bank_limit, raw))
    raw_banks.append((raw, applied))

clamped = [value for _, value in raw_banks]
banks = moving_average(clamped, 24)  # ~16.8 m at the 0.35 m resample spacing

# Widen the loop-frame transition: the raw in_loop flag ramps over roughly
# 2.5 m, which rolled the rails up to 10 deg per sample at a loop entrance.
loop_flags = [float(point.attribValue("in_loop")) for point in points]
smoothed_flags = moving_average(loop_flags, 12)  # ~8.75 m of extra blend

# First pass: parallel transport, then blend in the loop curvature normal.
raw_ups = []
for i, point in enumerate(points):
    tangent = tangents[i]
    if i > 0:
        previous = tangents[i - 1]
        axis = previous.cross(tangent)
        sine = axis.length()
        if sine > 1.0e-9:
            angle = math.atan2(sine, previous.dot(tangent))
            up = rotate_about(up, unit(axis), angle)
        up = up - tangent * up.dot(tangent)
        up = unit(up)

    # Parallel transport accumulates a roll around a drifted loop, leaving
    # the track on its side at the exit. Inside a loop use the curvature
    # normal, which points to the loop centre, so the track enters and exits
    # upright. The wide blend removes the visible snap at the boundary.
    flag = smoothed_flags[i]
    if flag > 0.05:
        t = min(1.0, max(0.0, (flag - 0.1) / 0.7))
        weight = t * t * (3.0 - 2.0 * t)
        lo = max(0, i - 1)
        hi = min(count - 1, i + 1)
        normal = tangents[hi] - tangents[lo]
        if normal.length() > 1.0e-9:
            up = unit(up * (1.0 - weight) + unit(normal) * weight)
    raw_ups.append(up)

# Second pass: smooth the whole up field so no neighbour step is large
# enough to expose the ends of the running rails. Re-orthogonalise to the
# tangent after averaging and keep the vector pointing the same way.
smooth_ups = []
for i in range(count):
    tangent = tangents[i]
    averaged = hou.Vector3(0.0, 0.0, 0.0)
    lo, hi = max(0, i - 8), min(count, i + 9)
    for j in range(lo, hi):
        weight = 9 - abs(i - j)
        averaged += raw_ups[j] * weight
    if averaged.dot(raw_ups[i]) < 0.0:
        averaged = -averaged
    averaged = averaged - tangent * averaged.dot(tangent)
    smooth_ups.append(unit(averaged))

# Keep the track upright outside the vertical loops.  Parallel transport
# accumulates a roll through each drifted loop; when the loop-normal blend
# tapers off at the exit, the transported up is left nearly horizontal (the
# track is on its side), so supports are skipped for tens of metres after the
# second loop.  Blend the up field toward world up wherever we are outside a
# loop and outside the underground return, over a window that starts at the
# loop exit.  The physics bank is applied afterwards, so it still rolls the
# frame correctly through ordinary turns.
loop_flags = [float(point.attribValue("in_loop")) for point in points]
return_flags = [float(point.attribValue("in_return")) for point in points]
# Ramp the upright correction across ~12 m of each boundary so the frames
# stay continuous through loop exits and the tunnel entrance.
smooth_loop = moving_average(loop_flags, 17)
smooth_return = moving_average(return_flags, 17)
for i in range(count):
    weight = max(0.0, 1.0 - max(smooth_loop[i], smooth_return[i]) * 1.6)
    if weight < 0.02:
        continue
    tangent = tangents[i]
    flat_up = world_up - tangent * tangent.dot(world_up)
    if flat_up.length() < 1.0e-6:
        continue
    flat_up = unit(flat_up)
    up = smooth_ups[i]
    dot = max(-1.0, min(1.0, up.dot(flat_up)))
    if dot > 0.999:
        continue
    angle = math.acos(dot)
    axis = up.cross(flat_up)
    if axis.length() < 1.0e-9:
        continue
    smooth_ups[i] = unit(rotate_about(up, unit(axis), angle * weight))

# Close the circuit in orientation as well as position.  The spline's end
# tangent differs from the start by a couple of degrees and parallel transport
# around the return accumulates a roll.  Blend both corrections across the
# return section so the final frame matches the first frame exactly.
return_indices = [i for i, flag in enumerate(return_flags) if flag > 0.0]
if return_indices:
    first_return = return_indices[0]
    span = count - first_return
    target_tangent = unit(tangents[0])
    for i in return_indices:
        fraction = (i - first_return) / float(span) if span > 0 else 1.0
        current = tangents[i]
        axis = current.cross(target_tangent)
        if axis.length() > 1.0e-9:
            angle = math.atan2(axis.length(), current.dot(target_tangent))
            tangents[i] = unit(rotate_about(current, unit(axis), angle * fraction))
    target_up = smooth_ups[0] - tangents[-1] * smooth_ups[0].dot(tangents[-1])
    if target_up.length() > 1.0e-6:
        target_up = unit(target_up)
        current_up = unit(smooth_ups[-1] - tangents[-1] * smooth_ups[-1].dot(tangents[-1]))
        reference = unit(tangents[-1])
        correction = math.atan2(reference.dot(current_up.cross(target_up)),
                                current_up.dot(target_up))
        span = count - first_return
        for i in return_indices:
            fraction = (i - first_return) / float(span) if span > 0 else 1.0
            smooth_ups[i] = unit(rotate_about(smooth_ups[i], tangents[i],
                                              correction * fraction))

max_bank_seen = 0.0
max_raw_seen = 0.0
over_bank = 0
for i, point in enumerate(points):
    tangent = tangents[i]
    up = smooth_ups[i] - tangent * smooth_ups[i].dot(tangent)
    if up.length() > 1.0e-9:
        up = unit(up)
    raw_bank, _ = raw_banks[i]
    bank = banks[i]

    side = unit(up.cross(tangent))  # points left
    banked_up = rotate_about(up, tangent, bank)
    banked_side = rotate_about(side, tangent, bank)
    degrees = math.degrees(bank)
    max_bank_seen = max(max_bank_seen, abs(degrees))
    raw_degrees = abs(math.degrees(raw_bank))
    max_raw_seen = max(max_raw_seen, raw_degrees)
    if raw_degrees > float(constants["bank_limit_deg"]) + 1.0e-6:
        over_bank += 1

    point.setAttribValue(a_tangent, tangent)
    point.setAttribValue(a_up, banked_up)
    point.setAttribValue(a_side, banked_side)
    point.setAttribValue(a_bank, bank)
    point.setAttribValue(a_bank_deg, degrees)
    point.setAttribValue(a_raw_bank, math.degrees(raw_bank))

geo.addAttrib(hou.attribType.Global, "max_bank_deg", max_bank_seen)
geo.addAttrib(hou.attribType.Global, "max_raw_bank_deg", max_raw_seen)
geo.addAttrib(hou.attribType.Global, "over_bank_count", over_bank)
