"""Generate config/sky.png using Houdini's documented Sky Field workflow.

Run with:
    hython scripts/make_sky.py

The cloud density is produced by Houdini's Sky Field SOP and Sky Field Noise
SOP (see sidefx.com/docs/houdini/model/skyfield.html).  The 2D ``sky`` volume
is read back from the cook, remapped into an atmospheric colour ramp, and
composited with forested ridges by Pillow.  Houdini's own noise is therefore
the source of the cloud detail, not a hand-rolled NumPy fractal.

The resulting image is the OpenGL ROP background (``bgimage``).  The scene's
physical sky envlight keeps lighting the geometry for Mantra stills.
"""

import os

import hou
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\", "/")
OUTPUT = os.path.join(ROOT, "config", "sky.png").replace("\\", "/")
WIDTH, HEIGHT = 1920, 1080
SEED = 20261204
FIELD_RES = 256               # Sky Field voxel grid along X and Y
FIELD_SIZE = 1200.0           # Sky Field extent in metres (docs default 1000)


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def sky_field_clouds():
    """Cook a Sky Field + Sky Field Noise network and read its ``sky`` layer.

    Sky Field Noise uses the documented ``scloud`` (soft cloud) basis with a
    second, finer layer of ``perlin`` noise to break up the cloud edges.  The
    returned array is in [0, 1] with shape (HEIGHT, WIDTH).
    """
    hou.hipFile.clear()
    parent = hou.node("/obj").createNode("geo", "sky_field_gen")

    field = parent.createNode("skyfield", "sky_field")
    field.parm("divsize").set(FIELD_SIZE / FIELD_RES)
    field.parm("sizex").set(FIELD_SIZE)
    field.parm("sizey").set(FIELD_SIZE)
    field.parm("addcoverage").set(1)
    field.parm("coverage").set(0.62)

    billows = parent.createNode("skyfieldnoise", "cloud_billows")
    billows.setInput(0, field)
    billows.parm("noiselayer").set("sky")
    billows.parm("operation").set("set")
    billows.parm("basis").set("scloud")
    billows.parm("elementsize").set(165.0)
    billows.parm("oct").set(5)
    billows.parm("lac").set(2.05)
    billows.parm("rough").set(0.58)
    billows.parm("dobias").set(1)
    billows.parm("bias").set(0.06)

    wisps = parent.createNode("skyfieldnoise", "cloud_wisps")
    wisps.setInput(0, billows)
    wisps.parm("noiselayer").set("sky")
    wisps.parm("operation").set("add")
    wisps.parm("basis").set("perlin")
    wisps.parm("elementsize").set(62.0)
    wisps.parm("oct").set(3)
    wisps.parm("amplitude").set(0.28)

    wisps.cook(force=True)
    volume = None
    for prim in wisps.geometry().prims():
        if prim.attribValue("name") == "sky":
            volume = prim
            break
    if volume is None:
        raise RuntimeError("Sky Field did not produce a 'sky' volume layer")

    rx, ry, _ = volume.resolution()
    # Voxel order matches the Sky Field's X/Y axes; the image rows are flipped
    # so that increasing screen Y runs toward the zenith.
    raw = np.array([volume.voxel((i, j, 0)) for j in range(ry) for i in range(rx)],
                   dtype=np.float32).reshape(ry, rx)
    raw = np.flipud(raw)
    image = Image.fromarray(np.clip(raw * 255.0, 0, 255).astype(np.uint8), "L")
    image = image.resize((WIDTH, HEIGHT), Image.BICUBIC)
    return np.asarray(image, dtype=np.float32) / 255.0


def value_noise(rng, cell, size=(HEIGHT, WIDTH)):
    gh, gw = size[0] // cell + 3, size[1] // cell + 3
    grid = rng.random((gh, gw)).astype(np.float32)
    image = Image.fromarray((grid * 255).astype(np.uint8), "L")
    image = image.resize((size[1], size[0]), Image.BICUBIC)
    return np.asarray(image, dtype=np.float32) / 255.0


def fractal(rng, size=(HEIGHT, WIDTH), octaves=6, base=384, persistence=0.55):
    total = np.zeros(size, dtype=np.float32)
    weight = 0.0
    amplitude = 1.0
    cell = base
    for _ in range(octaves):
        total += amplitude * value_noise(rng, cell, size)
        weight += amplitude
        cell = max(4, cell // 2)
        amplitude *= persistence
    return total / weight


def build_sky(clouds, rng):
    """Colour the Houdini cloud field with an atmospheric gradient."""
    y = np.linspace(0.0, 1.0, HEIGHT, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, WIDTH, dtype=np.float32)[None, :]

    zenith = np.array((66, 99, 142), dtype=np.float32)
    base = np.array((112, 145, 178), dtype=np.float32)
    horizon = np.array((198, 212, 220), dtype=np.float32)
    # Row 0 is the top of the image: the zenith belongs there, not at the
    # bottom where the horizon blend takes over.
    gradient = smoothstep(0.0, 0.58, 1.0 - y)[..., None]
    sky = zenith[None, None, :] * gradient + base[None, None, :] * (1.0 - gradient)
    h = smoothstep(0.42, 0.92, y)[..., None]
    sky = sky * (1.0 - h) + horizon[None, None, :] * h

    # The Sky Field provides the large billows; a subtle second fractal adds
    # fine edge detail without taking over the Houdini-generated pattern.
    detail = fractal(rng, base=96, octaves=4)
    field = clouds * 0.88 + detail * 0.12

    cover = (0.16 + 0.08 * y
             - 0.10 * np.exp(-(((x - 0.76) / 0.20) ** 2 + ((y - 0.20) / 0.24) ** 2)))
    density = smoothstep(cover - 0.06, cover + 0.08, field)

    lit = np.array((238, 240, 238), dtype=np.float32)
    shade = np.array((90, 106, 126), dtype=np.float32)
    glow = np.exp(-(((x - 0.76) / 0.24) ** 2 + ((y - 0.18) / 0.28) ** 2))
    light = np.clip(0.28 + 0.72 * glow + 2.0 * np.gradient(density, axis=0), 0.0, 1.0)
    color = shade[None, None, :] * (1.0 - light[..., None]) + lit[None, None, :] * light[..., None]
    alpha = (density * 0.93)[..., None]
    return sky * (1.0 - alpha) + color * alpha


def build_hills(rng, sky):
    """Three layers of forested ridges with aerial perspective."""
    x = np.linspace(0.0, 1.0, WIDTH, dtype=np.float32)[None, :]
    y = np.linspace(0.0, 1.0, HEIGHT, dtype=np.float32)[:, None]

    layers = [
        (0.62, 0.045, (86, 108, 98), (64, 92, 62), 0.62),
        (0.72, 0.035, (62, 88, 58), (42, 72, 40), 0.32),
        (0.85, 0.022, (48, 76, 42), (32, 60, 32), 0.10),
    ]
    image = sky
    for base_y, amplitude, far_color, near_color, haze in layers:
        ridge = fractal(rng, base=384, octaves=5)
        ridge2 = fractal(rng, base=96, octaves=4)
        line = base_y - amplitude * (ridge[0] * 0.7 + ridge2[0] * 0.3 - 0.5)
        mask = smoothstep(-0.004, 0.004, y - line[None, :])

        canopy = fractal(rng, base=32, octaves=5)
        grain = fractal(rng, base=8, octaves=4)
        shade = 0.55 + 0.65 * canopy + 0.22 * grain
        color = np.array(far_color, dtype=np.float32)[None, None, :] * (
            1.0 - smoothstep(0.3, 0.8, canopy)[..., None]
        ) + np.array(near_color, dtype=np.float32)[None, None, :] * smoothstep(0.3, 0.8, canopy)[..., None]
        color = color * shade[..., None]
        color = color * (1.0 - haze) + np.array((154, 174, 180), dtype=np.float32) * haze
        image = image * (1.0 - mask[..., None]) + color * mask[..., None]
    return image


def main():
    clouds = sky_field_clouds()
    rng = np.random.default_rng(SEED)
    image = build_sky(clouds, rng)
    image = build_hills(rng, image)

    # Pre-brighten for the OpenGL renderer's linear background treatment.
    image = np.clip(image * 1.12 + 4.0, 0, 255).astype(np.uint8)
    Image.fromarray(image, "RGB").save(OUTPUT)
    print("SKY -> %s (%dx%d, Houdini Sky Field clouds)" % (OUTPUT, WIDTH, HEIGHT))


if __name__ == "__main__":
    main()
