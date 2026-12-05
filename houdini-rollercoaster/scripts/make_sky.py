"""Generate config/sky.png: a photoreal, overcast sky above forested hills.

Run with:
    hython scripts/make_sky.py

The image is a scenic backdrop for both the OpenGL ROP background and the
Mantra camera background. It is synthesised from fractal noise -- no source
photograph is embedded. The sky uses a grey, layered cumulus deck with a
bright break near the sun; the hills use ridged fractal terrain and a
multi-scale canopy texture so the tree line reads as dense forest.

The OpenGL ROP treats its background image as linear, so the source is
pre-brightened to compensate for the gamma applied at render time.
"""

import os

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\", "/")
OUTPUT = os.path.join(ROOT, "config", "sky.png").replace("\\", "/")
WIDTH, HEIGHT = 1920, 1080
SEED = 20261204


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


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


def build_sky(rng):
    """Layered, stormy cumulus with a bright break toward the upper right."""
    y = np.linspace(0.0, 1.0, HEIGHT, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, WIDTH, dtype=np.float32)[None, :]

    base = np.array((108, 139, 168), dtype=np.float32)
    zenith = np.array((72, 101, 136), dtype=np.float32)
    horizon = np.array((196, 210, 220), dtype=np.float32)
    sky = (zenith[None, None, :] * smoothstep(0.0, 0.55, y)[..., None]
           + base[None, None, :] * (1.0 - smoothstep(0.0, 0.55, y)[..., None]))
    sky = sky * (1.0 - smoothstep(0.35, 0.85, y)[..., None]) + horizon[None, None, :] * smoothstep(0.35, 0.85, y)[..., None]

    # Large cloud banks: fBm warped by a second noise field breaks up the edges.
    warp = fractal(rng, base=512, octaves=4)
    clouds = fractal(rng, base=256, octaves=6)
    detail = fractal(rng, base=96, octaves=5)
    field = clouds * 0.62 + detail * 0.25 + warp * 0.13

    # More cloud overhead and toward the horizon, less in a break at upper right.
    cover = (0.47 + 0.20 * y
             - 0.23 * np.exp(-(((x - 0.76) / 0.18) ** 2 + ((y - 0.22) / 0.22) ** 2)))
    density = smoothstep(cover - 0.10, cover + 0.12, field)

    lit = np.array((235, 237, 236), dtype=np.float32)
    shade = np.array((96, 110, 128), dtype=np.float32)
    glow = np.exp(-(((x - 0.76) / 0.24) ** 2 + ((y - 0.18) / 0.28) ** 2))
    light = np.clip(0.30 + 0.7 * glow + 2.2 * np.gradient(density, axis=0), 0.0, 1.0)
    color = shade[None, None, :] * (1.0 - light[..., None]) + lit[None, None, :] * light[..., None]
    alpha = (density * 0.92)[..., None]
    return sky * (1.0 - alpha) + color * alpha


def build_hills(rng, sky):
    """Two distant ridgelines with dense, textured forest canopies."""
    x = np.linspace(0.0, 1.0, WIDTH, dtype=np.float32)[None, :]
    y = np.linspace(0.0, 1.0, HEIGHT, dtype=np.float32)[:, None]

    layers = [
        # (baseline screen y, amplitude, base colour, canopy colour, haze)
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
        # Aerial perspective: lift the far ridges toward the hazy horizon.
        color = color * (1.0 - haze) + np.array((154, 174, 180), dtype=np.float32) * haze
        image = image * (1.0 - mask[..., None]) + color * mask[..., None]
    return image


def main():
    rng = np.random.default_rng(SEED)
    image = build_sky(rng)
    image = build_hills(rng, image)

    # Pre-brighten for the OpenGL renderer's linear background treatment.
    image = np.clip(image * 1.12 + 4.0, 0, 255).astype(np.uint8)
    Image.fromarray(image, "RGB").save(OUTPUT)
    print("SKY -> %s (%dx%d)" % (OUTPUT, WIDTH, HEIGHT))


if __name__ == "__main__":
    main()
