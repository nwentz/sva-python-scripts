"""Shared terrain height function.

Used by the polygon terrain (terrain.py) and the Labs Biome heightfield
(build.py) so every layer of the scene agrees on where the ground is.
"""

import math


def height(x, z):
    """Rolling hillside height in metres at world position (x, z)."""
    value = 2.2 * (
        math.sin(x * 0.018 + 0.4) * math.cos(z * 0.015 - 0.28)
        + 0.5 * math.sin(x * 0.0378 + z * 0.0195 + 0.8)
    )
    value += 1.1 * (
        math.sin(x * 0.052 + 1.7) * math.cos(z * 0.041 - 1.19)
        + 0.5 * math.sin(x * 0.109 + z * 0.053 + 3.4)
    )
    value += 0.35 * math.sin(x * 0.16 + z * 0.11)
    value += 0.12 * math.sin(x * 0.41 - z * 0.37)
    far = max(0.0, -z - 25.0) / 140.0
    value += 9.0 * far * far
    return value
