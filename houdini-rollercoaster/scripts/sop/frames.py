"""SOP: one shared, minimal-rotation frame set plus the physics bank.

Parallel transport keeps the up vector from flipping along the spline. Banking
is then applied as a roll about the tangent, using tan(bank) = v^2/(g*r) and a
hard clamp. Every downstream surface (rails, ties, cart) reads these same
`tangent`, `up` and `side` attributes, so there is only one source of twist.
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


positions = [hou.Vector3(point.position()) for point in points]
count = len(positions)
if count < 2:
    raise ValueError("frames need at least two points")

tangents = []
for i in range(count):
    if i == 0:
        delta = positions[1] - positions[0]
    elif i == count - 1:
        delta = positions[-1] - positions[-2]
    else:
        delta = positions[i + 1] - positions[i - 1]
    tangents.append(unit(delta))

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
# over a few metres instead.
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

window = 13  # about 4.5 m at the 0.35 m resample spacing
half = window // 2
banks = []
for i in range(count):
    lo = max(0, i - half)
    hi = min(count, i + half + 1)
    banks.append(sum(raw_banks[j][1] for j in range(lo, hi)) / float(hi - lo))

max_bank_seen = 0.0
max_raw_seen = 0.0
over_bank = 0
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
    # normal, blended in and out over the in_loop flag so there is no snap.
    flag = point.attribValue("in_loop")
    if flag > 0.05:
        t = min(1.0, max(0.0, (flag - 0.1) / 0.7))
        weight = t * t * (3.0 - 2.0 * t)
        lo = max(0, i - 1)
        hi = min(count - 1, i + 1)
        normal = tangents[hi] - tangents[lo]
        if normal.length() > 1.0e-9:
            up = unit(up * (1.0 - weight) + normal * weight)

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
