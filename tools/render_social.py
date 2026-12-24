"""Render the 1200x630 social card from social-preview.html, never from SVG.

Use Chromium headlessly when available outside the embedded-browser environment.
Otherwise use Pillow and local Georgia/Inter font files. Requires the optional
tools/.venv image environment for the Pillow fallback.
"""
import argparse
from html.parser import HTMLParser
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tools/social-preview.html"
TARGET = ROOT / "assets/social-card.png"


class Composition(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.heading = ""
        self.caption = ""
        self.images = []
        self.mode = ""
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        if tag in {"h1", "p"}:
            self.mode = tag
        elif tag == "br" and self.mode == "h1":
            self.heading += "\n"
        elif tag == "img":
            self.images.append(dict(attrs))

    def handle_endtag(self, tag):
        if tag == self.mode:
            self.mode = ""

    def handle_data(self, text):
        if self.mode == "h1":
            self.heading += text
        elif self.mode == "p":
            self.caption += text


def declarations(source, selector):
    rule = re.search(re.escape(selector) + r"\s*\{([^}]+)\}", source)[1]
    return dict(re.findall(r"([\w-]+):\s*([^;]+)", rule))


def render_pillow(georgia, inter):
    from PIL import Image, ImageDraw, ImageFont, ImageOps

    if not georgia.is_file() or not inter.is_file():
        raise ValueError("Supply local Georgia and Inter TTF files with --georgia-font and --inter-font.")
    source = SOURCE.read_text(encoding="utf-8")
    layout = Composition(source)
    scale = 2
    canvas = Image.new("RGBA", (1200 * scale, 630 * scale), "#F7F5F0")
    draw = ImageDraw.Draw(canvas)

    def number(rule, key):
        return float(rule[key].removesuffix("px"))

    def text(selector, content, font_path):
        rule = declarations(source, selector)
        pixels, leading = map(float, re.search(r"\d+\s+(\d+)px/([\d.]+)", rule["font"]).groups())
        font = ImageFont.truetype(str(font_path), round(pixels * scale))
        expected = "Georgia" if selector == "h1" else "Inter"
        if expected.lower() not in font.getname()[0].lower():
            raise ValueError(f"{font_path.name} is not {expected}.")
        spacing = float(rule.get("letter-spacing", "0px").removesuffix("px")) * scale
        width = number(rule, "width") * scale
        lines = []
        for paragraph in content.split("\n"):
            line = ""
            for word in paragraph.split():
                candidate = f"{line} {word}".strip()
                if line and font.getlength(candidate) + spacing * (len(candidate) - 1) > width:
                    lines.append(line)
                    line = word
                else:
                    line = candidate
            lines.append(line)
        ascent, descent = font.getmetrics()
        line_height = pixels * leading * scale
        baseline = number(rule, "top") * scale + (line_height - ascent - descent) / 2 + ascent
        x = number(rule, "left") * scale
        for line in lines:
            if font.getlength(line) + spacing * (len(line) - 1) > width:
                raise ValueError("Social-card text exceeds its column.")
            if spacing:
                for index, character in enumerate(line):
                    offset = font.getlength(line[:index]) + spacing * index
                    draw.text((x + offset, baseline), character, font=font, fill="#0B0B0B", anchor="ls")
            else:
                draw.text((x, baseline), line, font=font, fill="#0B0B0B", anchor="ls")
            baseline += line_height

    text("h1", layout.heading, georgia)
    text("p", layout.caption, inter)
    underline = declarations(source, ".underline")
    x, y, width, height = (number(underline, key) * scale for key in ("left", "top", "width", "height"))
    draw.rectangle((x, y, x + width - 1, y + height - 1), fill=underline["background"])

    for attrs in layout.images:
        rule = dict(re.findall(r"([\w-]+):\s*([^;]+)", attrs["style"]))
        with Image.open((SOURCE.parent / attrs["src"]).resolve()) as original:
            image = original.convert("RGBA")
        alpha = image.getchannel("A")
        image = ImageOps.grayscale(image).convert("RGBA")
        image.putalpha(alpha)
        width = round(number(rule, "width") * scale)
        height = round(image.height * width / image.width)
        image = image.resize((width, height), Image.Resampling.LANCZOS)
        degrees = float(re.search(r"rotate\(([-\d.]+)deg\)", rule["transform"])[1])
        image = image.rotate(-degrees, Image.Resampling.BICUBIC, expand=True)
        left = round(number(rule, "left") * scale - (image.width - width) / 2)
        top = round(number(rule, "top") * scale - (image.height - height) / 2)
        canvas.alpha_composite(image, (left, top))

    canvas = canvas.convert("RGB").resize((1200, 630), Image.Resampling.LANCZOS)
    canvas.save(TARGET, optimize=True)
    print("Social card: Pillow, local Georgia and Inter, HTML composition, 1200x630")


def chromium():
    if os.environ.get("FACTORY_DESKTOP_CDP_PORT"):
        return None  # The host permits its embedded browser, not new headless sessions.
    for name in ("chromium", "chromium-browser", "google-chrome", "chrome"):
        if path := shutil.which(name):
            return path
    path = Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Google/Chrome/Application/chrome.exe"
    return str(path) if path.is_file() else None


def render(args):
    browser = None if args.pillow else chromium()
    if browser:
        with tempfile.TemporaryDirectory() as profile:
            subprocess.run([browser, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                            "--force-device-scale-factor=1", "--window-size=1200,630",
                            "--virtual-time-budget=8000", f"--user-data-dir={profile}",
                            f"--screenshot={TARGET}", SOURCE.as_uri()],
                           check=True, capture_output=True, timeout=40)
        print("Social card: Chromium HTML render, 1200x630")
    else:
        render_pillow(args.georgia_font, args.inter_font)
    if TARGET.stat().st_size >= 1_000_000:
        raise ValueError("Social card must be under 1MB.")
    print(f"Saved {TARGET.relative_to(ROOT)} ({TARGET.stat().st_size:,} bytes).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pillow", action="store_true", help="Force the offline Pillow fallback.")
    parser.add_argument("--georgia-font", type=Path, default=Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/georgiab.ttf")
    parser.add_argument("--inter-font", type=Path, default=ROOT / "tools/source/fonts/Inter.ttf")
    render(parser.parse_args())
