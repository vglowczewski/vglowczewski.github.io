"""Dev-only JPEG preparation. Run with tools/.venv/Scripts/python.exe."""
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
FILES = ("glove.jpg", "chess.jpg", "ski.jpg")


def build(root=ROOT):
    source = root / "tools/source/polaroids"
    missing = [name for name in FILES if not (source / name).is_file()]
    if missing:
        raise ValueError("Missing required polaroid files: " + ", ".join(missing))
    prepared = []
    for name in FILES:
        with Image.open(source / name) as original:
            photo = ImageOps.exif_transpose(original).convert("RGB")
            photo.thumbnail((800, 800), Image.Resampling.LANCZOS)
            # Copy pixels only, leaving EXIF, ICC, comments and other metadata behind.
            clean = Image.frombytes("RGB", photo.size, photo.tobytes())
            prepared.append((name, clean))
    target = root / "assets/images/polaroids"
    target.mkdir(parents=True, exist_ok=True)
    for name, image in prepared:
        image.save(target / name, "JPEG", quality=82, progressive=True)
        print(f"{name}: {image.width} x {image.height}")


if __name__ == "__main__":
    build()
