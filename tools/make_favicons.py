"""Build the coffee tab icons from the existing cutout. Requires Pillow."""
import argparse
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
BACKGROUND = (247, 245, 240, 255)
INK = (11, 11, 11, 255)


def build(plain=False):
    size = 1024
    tile = Image.new("RGBA", (size, size))
    ImageDraw.Draw(tile).rounded_rectangle((0, 0, size - 1, size - 1), radius=210, fill=BACKGROUND)
    if plain:
        ImageDraw.Draw(tile).rounded_rectangle((170, 170, 853, 853), radius=145, fill=INK)
    else:
        with Image.open(ROOT / "assets/images/objects/coffee.webp") as source:
            coffee = source.convert("RGBA")
        alpha = coffee.getchannel("A")
        bounds = alpha.point(lambda value: 255 if value > 32 else 0).getbbox()
        coffee = coffee.crop(bounds)
        side = max(coffee.size)
        square = Image.new("RGBA", (side, side))
        square.alpha_composite(coffee, ((side - coffee.width) // 2, (side - coffee.height) // 2))
        alpha = square.getchannel("A")
        gray = ImageOps.autocontrast(ImageOps.grayscale(square).filter(ImageFilter.GaussianBlur(1.3)), cutoff=2, mask=alpha)
        # Three broad tones retain the cup, dark coffee and saucer, not fine grain.
        channels = [gray.point([dark if value < 125 else 94 if value < 198 else light
                               for value in range(256)])
                    for dark, light in zip(INK[:3], BACKGROUND[:3])]
        simplified = Image.merge("RGBA", (*channels, alpha))
        simplified = simplified.resize((900, 900), Image.Resampling.LANCZOS)
        tile.alpha_composite(simplified, (62, 62))
    assets = ROOT / "assets"
    for name, pixels in (("favicon-32.png", 32), ("apple-touch-icon.png", 180),
                         ("icon-192.png", 192), ("icon-512.png", 512)):
        tile.resize((pixels, pixels), Image.Resampling.LANCZOS).save(assets / name, optimize=True)
    tile.save(assets / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    print("Favicon: " + ("plain black rounded square fallback" if plain else "simplified coffee cup and saucer"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plain", action="store_true", help="Use the approved no-cup fallback.")
    build(parser.parse_args().plain)
