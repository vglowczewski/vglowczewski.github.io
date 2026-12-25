"""Dev-only scene preparation. Run with tools/.venv/Scripts/python.exe.

Reads archived originals only. Pillow and NumPy are offline dependencies.
Never edits pages, animations, the existing WebP objects, or source images.
"""
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {"glove": "baseball_glove.jpg", "king": "chess_piece.jpg",
           "skier": "ski.png", "hill": "hill.png"}
LIMIT = 400_000


def edge_background(image, tolerance=12, pockets=(), protected=None, background=None):
    """Flood only near-white pixels connected to an edge or a reviewed seed.

    The tolerance is per RGB channel relative to the sampled white backdrop.
    No interior white is removed merely because it is white.
    """
    rgb = np.asarray(image.convert("RGB"), dtype=np.int16)
    edge = np.concatenate((rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]))
    backdrop = np.median(edge, axis=0) if background is None else np.asarray(background)
    if np.min(backdrop) < 240:
        raise ValueError("This source does not have the expected white backdrop.")
    candidates = np.max(np.abs(rgb - backdrop), axis=2) <= tolerance
    if protected is not None:
        candidates &= ~protected
    connected = ImageOps.expand(Image.fromarray((candidates * 255).astype("uint8")), border=1, fill=255)
    ImageDraw.floodfill(connected, (0, 0), 128)
    for nx, ny in pockets:
        point = (round(nx * (image.width - 1)) + 1, round(ny * (image.height - 1)) + 1)
        if connected.getpixel(point) != 255:
            raise ValueError(f"Reviewed background seed is no longer white/enclosed: {point}")
        ImageDraw.floodfill(connected, point, 128)
    outside = np.asarray(connected)[1:-1, 1:-1] == 128
    return Image.fromarray((~outside * 255).astype("uint8"))


def glove_mask(image):
    yy, xx = np.mgrid[:image.height, :image.width]
    # Protect the ball's white core without covering the adjacent finger gap.
    # Its remaining outline is already isolated from backdrop by the leather.
    # Coordinates were reviewed on the 1200x837 inspection copy.
    ball = ((xx / image.width - 447 / 1200) / (70 / 1200)) ** 2 + (
        (yy / image.height - 307 / 837) / (85 / 837)) ** 2 <= 1
    pockets = ((526 / 1200, 169 / 837), (633 / 1200, 205 / 837),
               (410 / 1200, 154 / 837))
    mask = edge_background(image, pockets=pockets, protected=ball)
    assert np.asarray(mask)[ball].min() == 255, "Baseball protection was breached."
    return mask


def smooth_mask(mask, radius=.45, close=False):
    if close:
        mask = mask.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    return mask.filter(ImageFilter.GaussianBlur(radius))


def defringe(image):
    """Extend nearby solid subject colors into the one-pixel feather.

    Unlike white-keying, this never changes alpha or interior white objects.
    Thin features without a nearby solid core retain their original colors.
    """
    pixels = np.asarray(image, dtype=np.float32)
    alpha = image.getchannel("A")
    core = alpha.filter(ImageFilter.MinFilter(5)).point(lambda a: 255 if a >= 254 else 0)
    valid = np.asarray(core, dtype=np.float32) / 255
    kernel = np.exp(-np.arange(-12, 13, dtype=np.float32) ** 2 / 18)
    kernel /= kernel.sum()

    def blur(values):
        for axis in (0, 1):
            padding = [(0, 0)] * values.ndim
            padding[axis] = (12, 12)
            padded = np.pad(values, padding, mode="edge")
            result = np.zeros_like(values)
            for offset, weight in enumerate(kernel):
                slices = [slice(None)] * values.ndim
                slices[axis] = slice(offset, offset + values.shape[axis])
                result += padded[tuple(slices)] * weight
            values = result
        return values

    weights = blur(valid)
    colors = blur(pixels[:, :, :3] * valid[:, :, None]) / np.maximum(weights[:, :, None], 1e-12)
    rim = (np.asarray(alpha.filter(ImageFilter.MinFilter(5))) < 250) & (pixels[:, :, 3] > 0)
    for channel in range(3):
        use = rim & (weights > 1e-8)
        pixels[:, :, channel][use] = colors[:, :, channel][use]
    pixels[pixels[:, :, 3] == 0, :3] = 0
    return Image.fromarray(np.clip(np.rint(pixels), 0, 255).astype("uint8"))


def tight_crop(image):
    box = image.getchannel("A").point(lambda a: 255 if a > 1 else 0).getbbox()
    if box is None:
        raise ValueError("No visible subject.")
    return image.crop(box)


def prepare(name, source):
    with Image.open(source) as raw:
        image = ImageOps.exif_transpose(raw).convert("RGBA")
    real_alpha = image.getchannel("A").getextrema()[0] < 255
    if real_alpha:
        image = tight_crop(image)
    else:
        image.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
        if name == "glove":
            alpha = glove_mask(image)
        else:
            alpha = edge_background(image, tolerance=2 if name == "hill" else 12,
                                    background=(255, 255, 255) if name == "hill" else None)
        if name == "hill":
            # Only the sky is removed. Preserve every snowy pixel below the
            # crest, even where white highlights meet the original bottom edge.
            solid = np.asarray(alpha) > 0
            top = np.where(solid.any(axis=0), np.argmax(solid, axis=0), image.height)
            yy = np.arange(image.height)[:, None]
            alpha = Image.fromarray(((yy >= top) * 255).astype("uint8"))
        image.putalpha(alpha)
        image = tight_crop(image)
    image.thumbnail((900, 900), Image.Resampling.LANCZOS)
    alpha = image.getchannel("A")
    if name == "king":
        # A one-pixel closing fills tiny chips on the right crown and collar.
        # Keep the rest of the silhouette, including the cross, unchanged.
        closed = smooth_mask(alpha, radius=0, close=True)
        pixels = np.asarray(alpha).copy()
        repaired = np.asarray(closed)
        yy, xx = np.mgrid[:image.height, :image.width]
        region = (xx > image.width * .55) & (yy < image.height * .55)
        pixels[region] = np.maximum(pixels[region], repaired[region])
        alpha = Image.fromarray(pixels)
    if name != "hill":
        # Downsampling already anti-aliases the thin poles/skis. This small
        # feather smooths stair steps without eroding one-pixel equipment.
        alpha = smooth_mask(alpha, radius=.35 if name == "skier" else .55)
    else:
        # Resampling must not introduce tiny translucent pinholes in the snow
        # below an already opaque crest.
        alpha = Image.fromarray(np.maximum.accumulate(np.asarray(alpha), axis=0))
    image.putalpha(alpha)
    if name != "hill":
        image = defringe(image)
    return tight_crop(image), real_alpha


def encode(image):
    pixels = np.asarray(image)
    if np.array_equal(pixels[:, :, 0], pixels[:, :, 1]) and np.array_equal(pixels[:, :, 1], pixels[:, :, 2]):
        # Grayscale+alpha is lossless here and smaller than duplicate RGB.
        image = image.convert("LA")
    clean = Image.frombytes(image.mode, image.size, image.tobytes())
    output = io.BytesIO()
    clean.save(output, "PNG", optimize=True, compress_level=9)
    return output.getvalue()


def save_optimized(image, target):
    master = image
    while True:
        content = encode(image)
        if len(content) < LIMIT:
            target.write_bytes(content)
            return image
        # Preserve colors and alpha losslessly rather than palette-quantizing
        # the photographic texture. Only resolution is reduced if necessary.
        size = (max(1, round(image.width * .96)), max(1, round(image.height * .96)))
        image = tight_crop(master.resize(size, Image.Resampling.LANCZOS))


def crest_data(image):
    alpha = np.asarray(image.getchannel("A"))
    opaque = alpha == 255
    points = []
    for x in range(image.width):
        rows = np.flatnonzero(opaque[:, x])
        points.append([round(x / max(1, image.width - 1), 8),
                       round(int(rows[0]) / max(1, image.height - 1), 8) if rows.size else None])
    columns = [x for x, (_, y) in enumerate(points) if y is not None]
    highest = min(columns, key=lambda x: points[x][1])
    return {"version": 1, "image": "hill.png", "width": image.width, "height": image.height,
            "alpha_threshold": 255, "normalization": "x/(width-1), y/(height-1)",
            "points": points, "highest_point": {"column": highest, "x": points[highest][0],
                                               "y": points[highest][1]}}


def preview(images, target):
    tile_w, tile_h = 460, 440
    sheet = Image.new("RGB", (tile_w * 2, tile_h * 4))
    draw = ImageDraw.Draw(sheet)
    for row, (name, image) in enumerate(images.items()):
        for column, (background, ink) in enumerate((("#F7F5F0", "#0B0B0B"), ("#0B0B0B", "#F7F5F0"))):
            x, y = column * tile_w, row * tile_h
            draw.rectangle((x, y, x + tile_w, y + tile_h), fill=background)
            draw.text((x + 18, y + 14), f"{name}: {image.width} x {image.height}", fill=ink)
            fitted = image.copy()
            fitted.thumbnail((tile_w - 48, tile_h - 60), Image.Resampling.LANCZOS)
            sheet.paste(fitted, (x + (tile_w - fitted.width) // 2, y + 44 + (tile_h - 60 - fitted.height) // 2), fitted)
    sheet.save(target)


def build(root=ROOT):
    destination = root / "assets/images/objects"
    destination.mkdir(parents=True, exist_ok=True)
    images = {}
    for name, filename in SOURCES.items():
        image, had_alpha = prepare(name, root / "tools/source/objects" / filename)
        target = destination / f"{name}.png"
        image = save_optimized(image, target)
        images[name] = image
        print(f"{name}.png: {image.width}x{image.height}, {target.stat().st_size:,} bytes; "
              f"{'preserved source alpha' if had_alpha else 'edge-connected white backdrop removed'}")
    data = crest_data(images["hill"])
    (destination / "hill-crest.json").write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")
    preview(images, root / "tools/scene-assets-preview.png")
    print("Hill highest opaque point:", data["highest_point"])
    return images


if __name__ == "__main__":
    build()
