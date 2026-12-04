"""Generate config/sky.png: a blue gradient sky with soft, layered clouds.

Run with:
    hython scripts/make_sky.py

The image is used as the OpenGL ROP background and the Mantra camera
background, so the clouds are part of the rendered sky in both renderers.
Clouds are built from fractal value noise, eroded into cumulus shapes and
lit from above, instead of being pasted-in ellipses. Everything is seeded,
so regenerating the file is deterministic.
"""

import os

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace("\\", "/")
OUTPUT = os.path.join(ROOT, "config", "sky.png").replace("\\", "/")
WIDTH, HEIGHT = 1280, 720
SEED = 20261203

# The OpenGL ROP treats the background image as linear, which darkens it by
# roughly a gamma of 2.2. Source colours are pre-brightened so the rendered
# sky stays a light, readable blue.
TOP = np.array((135, 190, 230), dtype=np.float32)
HORIZON = np.array((195, 225, 247), dtype=np.float32)
CLOUD_LIT = np.array((255, 255, 255), dtype=np.float32)
CLOUD_SHADOW = np.array((178, 196, 224), dtype=np.float32)


def smoothstep(edge0, edge1, x):
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def value_noise(rng, cell):
    """Random lattice bilinearly interpolated up to the output resolution."""
    gh = HEIGHT // cell + 3
    gw = WIDTH // cell + 3
    grid = (rng.random((gh, gw)) * 255).astype(np.uint8)
    image = Image.fromarray(grid, "L").resize((WIDTH, HEIGHT), Image.BICUBIC)
    return np.asarray(image, dtype=np.float32) / 255.0


def fractal_noise(rng):
    octaves = ((256, 0.50), (128, 0.27), (64, 0.14), (32, 0.07), (16, 0.04))
    total = np.zeros((HEIGHT, WIDTH), dtype=np.float32)
    weight = 0.0
    for cell, amplitude in octaves:
        total += amplitude * value_noise(rng, cell)
        weight += amplitude
    return total / weight


def gradient_sky():
    y = np.linspace(0.0, 1.0, HEIGHT, dtype=np.float32)[:, None, None]
    t = y * y * (3.0 - 2.0 * y)
    return TOP[None, None, :] * (1.0 - t) + HORIZON[None, None, :] * t


def cloud_mask(x_grid, y_grid, cx, cy, rx, ry):
    """Elliptical support with a puffier top and a flatter cumulus base."""
    ry_use = np.where(y_grid < cy, ry, ry * 0.62)
    radius = np.sqrt(((x_grid - cx) / rx) ** 2 + ((y_grid - cy) / ry_use) ** 2)
    return smoothstep(1.06, 0.52, radius)


def add_cloud(rgb, noise, cx, cy, rx, ry, rng, opacity, cirrus=False):
    offset_y = rng.integers(-400, 400)
    offset_x = rng.integers(-400, 400)
    field = np.roll(np.roll(noise, (offset_y, offset_x), (0, 1)),
                    (offset_y // 3, offset_x // 3), (0, 1)) * 0.5 + noise * 0.5

    x_grid, y_grid = np.meshgrid(np.arange(WIDTH), np.arange(HEIGHT))
    mask = cloud_mask(x_grid, y_grid, cx, cy, rx, ry)
    if cirrus:
        density = smoothstep(0.48, 0.72, field) * mask * 0.55
    else:
        density = smoothstep(0.38, 0.66, field) * mask

    if density.max() < 1e-4:
        return rgb

    # Light from the upper-left: rising density on the top edge is bright,
    # falling density underneath turns cool and grey.
    grad_y, grad_x = np.gradient(density)
    shade = np.clip(0.60 + 2.4 * grad_y - 1.0 * grad_x, 0.20, 1.0)
    shade = smoothstep(0.0, 1.0, shade)
    color = (CLOUD_SHADOW[None, None, :] * (1.0 - shade[..., None])
             + CLOUD_LIT[None, None, :] * shade[..., None])
    alpha = (density * opacity)[..., None]
    return rgb * (1.0 - alpha) + color * alpha


def main():
    rng = np.random.default_rng(SEED)
    rgb = np.repeat(gradient_sky(), WIDTH, axis=1)
    noise = fractal_noise(rng)

    # Cumulus: large, puffy and scattered across the upper half of the frame.
    cumulus = [
        (0.09, 0.11, 0.13, 0.075),
        (0.27, 0.17, 0.18, 0.100),
        (0.43, 0.07, 0.11, 0.060),
        (0.60, 0.16, 0.20, 0.105),
        (0.79, 0.09, 0.14, 0.075),
        (0.94, 0.21, 0.16, 0.095),
        (0.17, 0.31, 0.13, 0.060),
        (0.52, 0.32, 0.15, 0.065),
        (0.87, 0.34, 0.14, 0.058),
    ]
    for fx, fy, fw, fh in cumulus:
        rgb = add_cloud(
            rgb, noise,
            (fx + rng.uniform(-0.012, 0.012)) * WIDTH,
            (fy + rng.uniform(-0.012, 0.012)) * HEIGHT,
            fw * WIDTH * rng.uniform(0.92, 1.08),
            fh * HEIGHT * rng.uniform(0.92, 1.08),
            rng, opacity=0.92,
        )

    # A few thin, stretched streaks add depth behind the cumulus.
    for fx, fy, fw, fh in ((0.34, 0.25, 0.28, 0.028), (0.72, 0.27, 0.25, 0.024)):
        rgb = add_cloud(
            rgb, noise, fx * WIDTH, fy * HEIGHT, fw * WIDTH, fh * HEIGHT,
            rng, opacity=0.45, cirrus=True,
        )

    image = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")
    image.save(OUTPUT)
    print("SKY -> %s (%dx%d, %d cumulus + 2 cirrus)" %
          (OUTPUT, WIDTH, HEIGHT, len(cumulus)))


if __name__ == "__main__":
    main()
