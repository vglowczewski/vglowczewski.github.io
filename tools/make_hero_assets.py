"""Dev-only hero PNG preparation. Run with tools/.venv/Scripts/python.exe."""
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "film_camera.png", "laptop.png", "pen.png", "envelope.png",
    "croissant.png", "matcha.png", "record.png", "succulent.png",
    "lemon.png", "tea_cup.png", "headphones.png", "book_stack.png",
)


def build(root=ROOT):
    source = root / "tools/source/objects-new"
    missing = [name for name in FILES if not (source / name).is_file()]
    if missing:
        raise ValueError("Missing required hero files: " + ", ".join(missing))
    prepared = []
    for name in FILES:
        with Image.open(source / name) as original:
            rgba = original.convert("RGBA")
            bounds = rgba.getchannel("A").getbbox()
            if bounds is None:
                raise ValueError(f"{name}: image is fully transparent.")
            cropped = rgba.crop(bounds)
            # Fresh pixels retain alpha but no EXIF, ICC, text or other metadata.
            clean = Image.frombytes("RGBA", cropped.size, cropped.tobytes())
            prepared.append((name, clean))
    target = root / "assets/images/hero"
    target.mkdir(parents=True, exist_ok=True)
    for name, image in prepared:
        image.save(target / name, "PNG", optimize=True, compress_level=9)
        print(f"{name}: {image.width} x {image.height}")


if __name__ == "__main__":
    build()
