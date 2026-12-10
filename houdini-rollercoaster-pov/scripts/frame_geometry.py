"""Geometry builders that consume the shared frames written by frames.py."""

import math

import hou


def v3(value):
    if isinstance(value, hou.Vector3):
        return value
    return hou.Vector3(float(value[0]), float(value[1]), float(value[2]))


def unit(vec):
    length = vec.length()
    return vec / length if length > 1.0e-12 else hou.Vector3(0.0, 0.0, 0.0)


def material_attrib(geo):
    attrib = geo.findPrimAttrib("shop_materialpath")
    return attrib or geo.addAttrib(hou.attribType.Prim, "shop_materialpath", "")


def color_attrib(geo):
    attrib = geo.findPointAttrib("Cd")
    return attrib or geo.addAttrib(hou.attribType.Point, "Cd", (1.0, 1.0, 1.0))


def add_point(geo, position, color=None, a_color=None):
    point = geo.createPoint()
    point.setPosition(position)
    if color is not None:
        attrib = a_color or color_attrib(geo)
        point.setAttribValue(attrib, color)
    return point


def add_poly(geo, points, material, attrib):
    poly = geo.createPolygon()
    # A closed polygon is a filled face; an open one is a wire curve.
    poly.setIsClosed(True)
    for point in points:
        poly.addVertex(point)
    if attrib is not None:
        poly.setAttribValue(attrib, material)
    return poly


def add_box(geo, center, tangent, up, side, length, width, height,
            material, attrib, color=None, a_color=None):
    """Axis-aligned box expressed in the (tangent, side, up) frame."""
    corners = []
    for forward, lateral, vertical in (
        (-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
        (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1),
    ):
        position = (
            center
            + tangent * (forward * length * 0.5)
            + side * (lateral * width * 0.5)
            + up * (vertical * height * 0.5)
        )
        corners.append(add_point(geo, position, color, a_color))
    for face in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
                 (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
        add_poly(geo, [corners[i] for i in face], material, attrib)


def add_cylinder(geo, center, axis, u, v, radius, half_length,
                 material, attrib, color=None, a_color=None, segments=8):
    # Outward winding needs a right-handed (u, v, axis) basis. Some callers
    # pass (X, Z) for a Y axis, which would otherwise face the faces inward.
    if u.cross(v).dot(axis) < 0.0:
        v = -v
    rings = []
    for sign in (-1, 1):
        ring = []
        base = center + axis * (sign * half_length)
        for k in range(segments):
            angle = 2.0 * math.pi * k / segments
            position = base + u * (math.cos(angle) * radius) + v * (math.sin(angle) * radius)
            ring.append(add_point(geo, position, color, a_color))
        rings.append(ring)
    for k in range(segments):
        k2 = (k + 1) % segments
        add_poly(geo, [rings[0][k], rings[0][k2], rings[1][k2], rings[1][k]], material, attrib)
    add_poly(geo, list(reversed(rings[0])), material, attrib)
    add_poly(geo, rings[1], material, attrib)


def add_cone(geo, base_center, axis, u, v, radius, height,
             material, attrib, color=None, a_color=None, segments=8):
    if u.cross(v).dot(axis) < 0.0:
        v = -v
    base = []
    for k in range(segments):
        angle = 2.0 * math.pi * k / segments
        position = base_center + u * (math.cos(angle) * radius) + v * (math.sin(angle) * radius)
        base.append(add_point(geo, position, color, a_color))
    apex = add_point(geo, base_center + axis * height, color, a_color)
    for k in range(segments):
        k2 = (k + 1) % segments
        add_poly(geo, [base[k], base[k2], apex], material, attrib)


def add_beam(geo, start, end, radius, material, attrib,
             color=None, a_color=None, segments=6):
    """A round beam between two points, used for lattice cross-bracing."""
    delta = end - start
    length = delta.length()
    if length < 1.0e-6:
        return
    axis = delta / length
    reference = hou.Vector3(0.0, 1.0, 0.0)
    if abs(axis.dot(reference)) > 0.95:
        reference = hou.Vector3(1.0, 0.0, 0.0)
    u = unit(reference - axis * axis.dot(reference))
    v = unit(axis.cross(u))
    add_cylinder(geo, start + axis * (length * 0.5), axis, u, v, radius,
                 length * 0.5, material, attrib, color, a_color, segments)


def add_rectangular_sweep(geo, centers, ups, sides, width, height,
                          material, attrib, color=None, a_color=None):
    """Continuous square-section rail swept along a frame path.

    Unlike a row of overlapping boxes, consecutive rings are stitched together,
    so there are no exposed box ends ("cut off points") where the frames twist
    through a loop or a bank transition.
    """
    rings = []
    corners = ((1.0, 1.0), (-1.0, 1.0), (-1.0, -1.0), (1.0, -1.0))
    for center, up, side in zip(centers, ups, sides):
        ring = []
        for lateral, vertical in corners:
            position = (center + side * (lateral * width * 0.5)
                        + up * (vertical * height * 0.5))
            ring.append(add_point(geo, position, color, a_color))
        rings.append(ring)
    for ring0, ring1 in zip(rings, rings[1:]):
        for k in range(4):
            k2 = (k + 1) % 4
            add_poly(geo, [ring0[k], ring0[k2], ring1[k2], ring1[k]],
                     material, attrib)
    # Start cap faces back along the path, end cap faces on.
    add_poly(geo, list(reversed(rings[0])), material, attrib)
    add_poly(geo, rings[-1], material, attrib)


def add_tube_path(geo, centers, ups, sides, radius, material, attrib,
                  color=None, a_color=None, segments=6):
    previous = None
    for center, up, side in zip(centers, ups, sides):
        ring = []
        for k in range(segments):
            angle = 2.0 * math.pi * k / segments
            position = center + side * (math.cos(angle) * radius) + up * (math.sin(angle) * radius)
            ring.append(add_point(geo, position, color, a_color))
        if previous is not None:
            for k in range(segments):
                k2 = (k + 1) % segments
                add_poly(geo, [previous[k], previous[k2], ring[k2], ring[k]], material, attrib)
        previous = ring
