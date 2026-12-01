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


def add_point(geo, position):
    point = geo.createPoint()
    point.setPosition(position)
    return point


def add_poly(geo, points, material, attrib):
    poly = geo.createPolygon()
    poly.setIsClosed(False)
    for point in points:
        poly.addVertex(point)
    if attrib is not None:
        poly.setAttribValue(attrib, material)
    return poly


def add_box(geo, center, tangent, up, side, length, width, height, material, attrib):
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
        corners.append(add_point(geo, position))
    for face in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
                 (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
        add_poly(geo, [corners[i] for i in face], material, attrib)


def add_cylinder(geo, center, axis, u, v, radius, half_length, material, attrib, segments=8):
    rings = []
    for sign in (-1, 1):
        ring = []
        base = center + axis * (sign * half_length)
        for k in range(segments):
            angle = 2.0 * math.pi * k / segments
            position = (
                base
                + u * (math.cos(angle) * radius)
                + v * (math.sin(angle) * radius)
            )
            ring.append(add_point(geo, position))
        rings.append(ring)
    for k in range(segments):
        k2 = (k + 1) % segments
        add_poly(geo, [rings[0][k], rings[0][k2], rings[1][k2], rings[1][k]], material, attrib)
    add_poly(geo, list(reversed(rings[0])), material, attrib)
    add_poly(geo, rings[1], material, attrib)


def add_tube_path(geo, centers, tangents, ups, sides, radius, material, attrib, segments=6):
    previous = None
    for center, tangent, up, side in zip(centers, tangents, ups, sides):
        ring = []
        for k in range(segments):
            angle = 2.0 * math.pi * k / segments
            position = center + side * (math.cos(angle) * radius) + up * (math.sin(angle) * radius)
            ring.append(add_point(geo, position))
        if previous is not None:
            for k in range(segments):
                k2 = (k + 1) % segments
                add_poly(geo, [previous[k], previous[k2], ring[k2], ring[k]], material, attrib)
        previous = ring
