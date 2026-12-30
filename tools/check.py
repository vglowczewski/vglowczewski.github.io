"""Static-site checks. Run: py tools/check.py"""
import argparse
import contextlib
import copy
import colorsys
import html
from html.parser import HTMLParser
import io
import importlib.util
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

import generate
from media import webp_info

ROOT = Path(__file__).resolve().parents[1]
PALETTE = {"#FFFFFF", "#F7F5F0", "#EFECE5", "#D9D5CC", "#0B0B0B", "#5E5E5E",
           "#7A1F2B", "#121212", "#1A1A1A", "#2A2A2A", "#F2EEE6", "#BDB8AE", "#B8485A",
           "#F5F5F4", "#E6E6E3", "#111111", "#6B6B6B", "#000000",
           "#0A0A0A", "#161616", "#F2F2F0", "#A0A0A0"}
BROWSER_TARGET = None
SOURCE_TYPES = {".html", ".js", ".json", ".css", ".svg"}
COLOR_ATTRIBUTES = {"fill", "stroke", "color", "stop-color", "flood-color", "lighting-color"}


def source_files():
    return sorted(p for p in ROOT.rglob("*") if p.is_file() and p.suffix.lower() in SOURCE_TYPES
                  and not {".git", ".checks", "__pycache__", "screenshots", ".venv", "source"}.intersection(p.relative_to(ROOT).parts))


def repository_text_files():
    types = SOURCE_TYPES | {".py", ".md", ".txt", ".xml", ".yaml", ".yml", ".toml", ".webmanifest"}
    excluded = {".git", ".checks", "__pycache__", "screenshots", ".venv", "source",
                "node_modules", ".vercel", ".netlify"}
    return sorted(p for p in ROOT.rglob("*") if p.is_file()
                  and (p.suffix.lower() in types or p.name == ".gitignore")
                  and not excluded.intersection(p.relative_to(ROOT).parts))


def pictograph_errors(text):
    """Reject emoji presentation and text glyphs used as UI icons, even escaped."""
    expanded = html.unescape(unquote(text))
    expanded = re.sub(r"\\u\{([0-9a-fA-F]{1,6})\}|\\u([0-9a-fA-F]{4})",
                      lambda m: chr(int(m[1] or m[2], 16)), expanded)
    expanded = re.sub(r"[\ud800-\udbff][\udc00-\udfff]",
                      lambda m: chr(0x10000 + ((ord(m[0][0]) - 0xd800) << 10) + ord(m[0][1]) - 0xdc00),
                      expanded)
    expanded = re.sub(r"\\([0-9a-fA-F]{1,6})(?:\s|(?=[^0-9a-fA-F]|$))",
                      lambda m: chr(int(m[1], 16)) if int(m[1], 16) <= 0x10ffff else m[0], expanded)
    # These ranges include every Emoji_Presentation code point, with a
    # conservative pictograph superset. Arrows/shapes are also forbidden as
    # text icons; ordinary prose punctuation and copyright text remain legal.
    ranges = ((0x1f000, 0x1faff), (0x2190, 0x21ff), (0x2300, 0x23ff),
              (0x25a0, 0x27ff), (0x2900, 0x297f), (0x2b00, 0x2bff))
    singles = {0xfe0f, 0x20e3, 0x2022, 0x2023, 0x2043, 0x3030, 0x303d, 0x3297, 0x3299}
    return [
        f"line {expanded.count(chr(10), 0, i) + 1}: U+{ord(c):04X}"
        for i, c in enumerate(expanded)
        if ord(c) in singles or any(low <= ord(c) <= high for low, high in ranges)
    ]


def color_errors(value):
    """Validate explicit paint values, including alpha variants, without dependencies."""
    errors = []
    value = re.sub(r"\s*!important\b", "", value, flags=re.I)
    value = re.sub(r"url\([^)]*\)", "", value, flags=re.I)
    value = re.sub(r"--[\w-]+", "", value)

    def hex_color(match):
        literal = match[0]
        digits = literal[1:]
        if len(digits) in {3, 4}:
            digits = "".join(c * 2 for c in digits)
        if len(digits) not in {6, 8} or "#" + digits[:6].upper() not in PALETTE:
            errors.append(literal)
        return " "

    value = re.sub(r"#[0-9a-fA-F]+\b", hex_color, value)

    def functional_color(match):
        literal, name, body = match[0], match[1].lower(), match[2]
        parts = re.split(r"[\s,]+", body.split("/")[0].strip())
        try:
            if name in {"rgb", "rgba"}:
                channels = [float(p[:-1]) * 2.55 if p.endswith("%") else float(p) for p in parts[:3]]
            elif name in {"hsl", "hsla"}:
                hue = parts[0]
                multiplier = 360 if hue.endswith("turn") else 180 / 3.141592653589793 if hue.endswith("rad") and not hue.endswith("grad") else .9 if hue.endswith("grad") else 1
                h = float(re.sub(r"(deg|grad|rad|turn)$", "", hue)) * multiplier / 360
                channels = [c * 255 for c in colorsys.hls_to_rgb(h, float(parts[2].rstrip("%")) / 100, float(parts[1].rstrip("%")) / 100)]
            else:
                raise ValueError
            if len(channels) != 3 or any(not 0 <= c <= 255 for c in channels):
                raise ValueError
            normalized = "#" + "".join(f"{round(c):02X}" for c in channels)
            if normalized not in PALETTE:
                errors.append(literal)
        except (ValueError, IndexError):
            errors.append(literal)
        return " "

    value = re.sub(r"\b(rgb|rgba|hsl|hsla|hwb|lab|lch|oklab|oklch|color|color-mix|device-cmyk)\(([^()]*)\)",
                   functional_color, value, flags=re.I)
    allowed = {
        "transparent", "currentcolor", "none", "inherit", "initial", "unset", "revert", "revert-layer",
        "solid", "dashed", "dotted", "double", "groove", "ridge", "inset", "outset", "hidden",
        "auto", "center", "top", "right", "bottom", "left", "repeat", "no-repeat", "repeat-x", "repeat-y",
        "space", "round", "cover", "contain", "scroll", "fixed", "local", "padding-box", "border-box", "content-box", "text",
        "var", "calc", "min", "max", "clamp", "drop-shadow", "linear-gradient", "radial-gradient", "conic-gradient",
        "circle", "ellipse", "closest-side", "farthest-side", "closest-corner", "farthest-corner", "at", "to",
    }
    errors.extend(token for token in re.findall(r"(?<![\w-])[a-zA-Z][\w-]*", value) if token.lower() not in allowed)
    return errors


def css_palette_errors(text):
    errors = []
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    # Data-URI artwork has its own presentation attributes.
    for match in re.finditer(r'url\((["\'])(data:image/svg\+xml,.*?)\1\)', text, re.S):
        errors.extend(svg_palette_errors(unquote(match[2].split(",", 1)[1])))
    for match in re.finditer(r"([-\w]+)\s*:\s*([^;{}]+)", text):
        name, value = match[1].lower(), match[2]
        if name.startswith(("--", "background", "border", "outline")) or name in COLOR_ATTRIBUTES | {"box-shadow", "text-shadow", "text-decoration-color", "caret-color", "accent-color", "column-rule-color", "filter"}:
            if name == "filter":
                value = re.sub(r"\b(?:grayscale|contrast|saturate|brightness|opacity|hue-rotate|invert|sepia)\([^)]*\)", "", value)
                value = re.sub(r"\bblur\(\s*(?:\d+(?:\.\d*)?|\.\d+)px\s*\)", "", value)
            if name.startswith("--font"):
                continue
            errors.extend(f"line {text.count(chr(10), 0, match.start()) + 1}: {name}: {c}" for c in color_errors(value))
    return errors


def svg_palette_errors(text):
    root = ET.fromstring(text)
    errors = []
    for element in root.iter():
        for name, value in element.attrib.items():
            if name in COLOR_ATTRIBUTES:
                errors.extend(f"{element.tag.rsplit('}', 1)[-1]} {name}: {c}" for c in color_errors(value))
            elif name == "style":
                errors.extend(css_palette_errors(value))
        if element.tag.rsplit("}", 1)[-1] == "style":
            errors.extend(css_palette_errors(element.text or ""))
        if element.attrib.get("attributeName") in COLOR_ATTRIBUTES:
            for name in ("from", "to", "by", "values"):
                for value in element.attrib.get(name, "").split(";"):
                    errors.extend(color_errors(value))
    return errors


class Document(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.elements = []
        self.ids = []
        self.stack = []
        self.errors = []
        self.feed(text)
        if self.stack:
            self.errors.append(f"Unclosed tags: {self.stack}")

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.elements.append((tag, attrs))
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"Unexpected closing tag: {tag}")
        else:
            self.stack.pop()

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self.stack and self.stack[-1] == tag:
            self.stack.pop()


def plain_text(markup):
    return html.unescape(re.sub(r"<[^>]*>", "", markup)).strip()


class SiteChecks(unittest.TestCase):

    def test_hero_objects(self):
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        hero = re.search(r'<section class="hero".*?</section>', home, re.S)[0]
        self.assertNotRegex(hero, r"hero-art|hero-bottom|hero-cutout|hero-drag-help|saturn|moon|orbit")
        self.assertIn('src="js/hero-objects.js" defer', home)
        css = (ROOT / "css/styles.css").read_text(encoding="utf-8")
        self.assertNotIn(".hero h1::after", css)
        self.assertNotRegex(css, r"desk-toss|coffee-steam|hero-name-rise|--drag-[xy]")
        script = (ROOT / "js/hero-objects.js").read_text(encoding="utf-8")
        block = re.search(r"const objects = (\[.*?\n  \]);", script, re.S)[1]
        block = re.sub(r"\b(\w+):", r'"\1":', block)
        objects = json.loads(re.sub(r",(\s*[\]}])", r"\1", block))
        linked = [item for item in objects if item["href"] is not None]
        expected = [
            ("laptop.png", 190, 215, 225, 4),
            ("film_camera.png", 1160, 200, 190, -5),
            ("envelope.png", 200, 640, 160, -7),
            ("pen.png", 1180, 670, 220, -8),
            ("iced_coffee.png", 160, 450, 80, 4),
            ("croissant.png", 1290, 455, 118, 18),
        ]
        self.assertEqual([o["file"] for o in objects], [e[0] for e in expected])
        for item, (_, x, y, width, rotation) in zip(objects, expected):
            self.assertAlmostEqual(item["left"], x / 1440 * 100, places=8)
            self.assertAlmostEqual(item["top"], (y - 72) / 808 * 100, places=8)
            self.assertEqual((item["width"], item["rotate"]), (width, rotation))
        self.assertEqual(len(linked), 4)
        self.assertCountEqual([item["href"] for item in linked],
                              ["gallery.html", "experience.html", "projects.html", "contact.html"])
        self.assertEqual({item["href"]: item["label"] for item in linked}, {
            "gallery.html": "Gallery", "experience.html": "Experience",
            "projects.html": "Projects", "contact.html": "Contact",
        })
        self.assertIn('label.className = "hero-object-label"', script)
        self.assertIn("label.textContent = config.label", script)
        label = re.search(r"\.hero-object-label\s*\{([^}]+)", css)[1]
        self.assertIn("display: block", label)
        self.assertNotRegex(label, r"opacity:\s*0|visibility:\s*hidden")
        for behavior in ("entering = !seen && !motion.matches", "sessionStorage.getItem",
                         "sessionStorage.setItem", "catch",
                         "prefers-reduced-motion", "pointerdown", "pointermove", "pointerup",
                         "pointercancel", "lostpointercapture", "setPointerCapture", "Math.hypot(dx, dy) >= 6"):
            self.assertIn(behavior, script)

        self.assertIn("Math.max(0.6, Math.min(1, window.innerWidth / 1440))", script)
        self.assertIn("Math.min(config.width * widthScale, nativeWidth)", script)
        self.assertIn("window.innerWidth >= 700 && window.innerWidth <= 1000", script)
        self.assertIn("tablet && !config.href", script)
        self.assertIn("Math.max(-5, Math.min(5, config.rotate))", script)
        self.assertIn("grid-template-columns: repeat(2, minmax(0, 1fr))", css)
        self.assertIn("clamp(2.5rem, 12vw, 3.5rem)", css)
        self.assertNotRegex(script, r'["`][^"\n`]*\dvh')
        self.assertIn("margin-top: 20px", label)
        self.assertIn("aria-hidden", script)
        self.assertRegex(css, r"\.hero-object-decoration\s*\{[^}]*pointer-events:\s*none")
        for item in objects:
            if item["href"] is None:
                self.assertEqual((item["alt"], item["label"]), ("", None))

    def test_hero_rgba_assets(self):
        names = {"laptop", "film_camera", "pen", "envelope", "croissant", "iced_coffee"}
        folder = ROOT / "assets/images/hero"
        self.assertEqual({path.name for path in folder.iterdir()}, {name + ".png" for name in names})
        for name in names:
            data = (folder / (name + ".png")).read_bytes()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n", name)
            self.assertEqual(struct.unpack(">I", data[8:12])[0], 13, name)
            self.assertEqual(data[12:16], b"IHDR", name)
            width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", data[16:29])
            self.assertTrue(width > 0 and height > 0, name)
            self.assertEqual((depth, color, compression, filtering, interlace), (8, 6, 0, 0, 0), name)
            offset, pixels, chunks = 8, bytearray(), []
            while offset < len(data):
                length = struct.unpack(">I", data[offset:offset+4])[0]
                kind, payload = data[offset+4:offset+8], data[offset+8:offset+8+length]
                crc = data[offset+8+length:offset+12+length]
                self.assertEqual(crc, struct.pack(">I", zlib.crc32(kind + payload)), name)
                chunks.append(kind)
                if kind == b"IDAT":
                    pixels.extend(payload)
                offset += length + 12
            self.assertEqual(offset, len(data), name)
            self.assertEqual(chunks[-1], b"IEND", name)
            self.assertEqual(set(chunks), {b"IHDR", b"IDAT", b"IEND"}, name)
            decoded = zlib.decompress(pixels)
            stride = width * 4 + 1
            self.assertEqual(len(decoded), stride * height, name)
            self.assertTrue(all(decoded[row * stride] <= 4 for row in range(height)), name)

    def test_no_retired_hero_references(self):
        forbidden = ["mat" + "cha.png", "le" + "mon.png", "tea" + "_cup.png",
                     "avocado" + "_toast.png", "rec" + "ord.png", "head" + "phones.png",
                     "succ" + "ulent.png", "book" + "_stack.png"]
        for path in repository_text_files():
            text = html.unescape(unquote(path.read_text(encoding="utf-8"))).lower()
            for name in forbidden:
                self.assertNotIn(name, text, str(path.relative_to(ROOT)))

    def test_hero_asset_pipeline(self):
        interpreter = ROOT / "tools/.venv/Scripts/python.exe"
        code = r"""
import importlib.util,sys,tempfile
from pathlib import Path
from PIL import Image,ImageDraw,PngImagePlugin
repo=Path(sys.argv[1])
spec=importlib.util.spec_from_file_location('prepare',repo/'tools/make_hero_assets.py')
prepare=importlib.util.module_from_spec(spec);spec.loader.exec_module(prepare)
expected={'laptop.png','film_camera.png','pen.png','envelope.png','croissant.png','iced_coffee.png'}
assert set(prepare.FILES)==expected and len(prepare.FILES)==6
with tempfile.TemporaryDirectory() as folder:
    root=Path(folder);source=root/'tools/source/objects-new';source.mkdir(parents=True)
    for name in prepare.FILES:
        image=Image.new('RGBA',(24,18),(0,0,0,0))
        ImageDraw.Draw(image).rectangle((4,3,14,12),fill=(11,101,201,200))
        metadata=PngImagePlugin.PngInfo();metadata.add_text('fixture','remove metadata')
        image.save(source/name,pnginfo=metadata,icc_profile=b'fixture profile')
    originals={p.name:p.read_bytes() for p in source.iterdir()}
    prepare.build(root);target=root/'assets/images/hero'
    assert {p.name for p in target.iterdir()}==expected
    for path in target.iterdir():
        with Image.open(path) as image:
            assert image.mode=='RGBA' and image.size==(11,10)
            assert image.getchannel('A').getbbox()==(0,0,11,10) and not image.info
            assert image.getpixel((0,0))==(11,101,201,200)
    assert {p.name:p.read_bytes() for p in source.iterdir()}==originals
    outputs={p.name:p.read_bytes() for p in target.iterdir()}
    prepare.build(root)
    assert {p.name:p.read_bytes() for p in target.iterdir()}==outputs
    (source/'croissant.png').write_bytes(b'invalid image fixture')
    try:prepare.build(root)
    except OSError:pass
    else:raise AssertionError('Invalid input must fail before replacing output')
    assert {p.name:p.read_bytes() for p in target.iterdir()}==outputs
"""
        result = subprocess.run([str(interpreter), "-c", code, str(ROOT)],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_no_private_source_references(self):
        for path in source_files():
            if path.suffix not in {".html", ".css", ".js"}:
                continue
            text = html.unescape(unquote(path.read_text(encoding="utf-8"))).replace("\\", "/").lower()
            self.assertNotIn("tools/source/", text, str(path.relative_to(ROOT)))

    def test_hero_name(self):
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        heading = re.search(r'<h1 id="hero-title"[^>]*>(.*?)</h1>', home)[1]
        self.assertEqual(plain_text(heading), "VANESSAGLOWCZEWSKI")
        self.assertIn('id="hero-title" aria-label="Vanessa Glowczewski"', home)
        self.assertEqual(heading.count('class="hero-name-line"'), 2)
        spans = [attrs for tag, attrs in Document(heading).elements
                 if tag == "span" and attrs.get("class") == "hero-letter"]
        self.assertEqual(len(spans), 18)
        self.assertTrue(all(attrs.get("aria-hidden") == "true" for attrs in spans))
        self.assertNotIn("hero-name-mask", home)
        decorative = [a for t, a in Document(heading).elements if t == "svg"]
        self.assertEqual(decorative, [])
        css = (ROOT / "css/styles.css").read_text(encoding="utf-8")
        self.assertIn("800 clamp(1.7rem, 5.9vw, 5.5rem)/1.05 var(--font-body)", css)
        self.assertIn("letter-spacing: -.02em; text-transform: uppercase", css)
        script = (ROOT / "js/hero-objects.js").read_text(encoding="utf-8")
        self.assertIn("entering = !seen && !motion.matches", script)
        self.assertIn("hero-intro-seen", script)
        self.assertLess(home.index('sessionStorage.getItem("hero-intro-seen")'),
                        home.index('href="css/styles.css"'))
        self.assertIn('seen ? "hero-seen" : "hero-animate"', home)
        start = script.split("function startEntrance()", 1)[1]
        self.assertLess(start.index("sessionStorage.setItem"), start.index("letters.forEach"))
        self.assertIn("250 + index * 90", script)
        self.assertIn("letter.offsetTop + letter.offsetHeight / 2", script)
        actions = re.search(r'<div class="button-row hero-actions">(.*?)</div>', home)[1]
        self.assertEqual([(a["href"]) for tag, a in Document(actions).elements if tag == "a"],
                         ["projects.html", "contact.html"])

    def test_polaroids(self):
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        section = re.search(r'<section class="polaroids"[^>]*>(.*?)</section>', home, re.S)[1]
        self.assertRegex(section, r'^\s*<div class="polaroid-panel">')
        self.assertIn('<h3 class="polaroids-title">how to pronounce glowczewski</h3>', section)
        self.assertIn('<div class="stage">', section)
        self.assertRegex(home, r'<div class="about-runway">\s*<div class="about-grid">')
        figures = re.findall(r'<figure class="polaroid"[^>]*>(.*?)</figure>', section, re.S)
        all_figures = [attrs for tag, attrs in Document(home).elements
                       if tag == "figure" and "polaroid" in attrs.get("class", "").split()]
        self.assertEqual(len(figures), 3)
        self.assertEqual(len(all_figures), 3)
        self.assertTrue(all(attrs.get("tabindex") == "0" for attrs in all_figures))
        expected = (
            ("ski", 640, "A skier in mid-air with crossed skis against a blue sky"),
            ("chess", 640, "A wooden chess board in warm sunlight"),
            ("glove", 427, "A worn leather mitten on a snowy green bench"),
        )
        for figure, (name, size, alt) in zip(figures, expected):
            images = [attrs for tag, attrs in Document(figure).elements if tag == "img"]
            self.assertEqual(len(images), 1)
            self.assertEqual(images[0]["src"], f"assets/images/polaroids/{name}.jpg")
            self.assertEqual(images[0]["alt"], alt)
            self.assertEqual(images[0]["loading"], "lazy")
            self.assertEqual((images[0]["width"], images[0]["height"]), (str(size), str(size)))
            self.assertEqual(re.search(r"<figcaption>(.*?)</figcaption>", figure)[1], name)
        self.assertIn('src="js/about-scene.js" defer', home)
        css = (ROOT / "css/styles.css").read_text(encoding="utf-8")
        for declaration in ("--cw: clamp(180px, 22vw, 280px)",
                            "--cw: clamp(130px, 38vw, 170px)", "padding: 6% 6% 0 6%",
                            "background: var(--bg)", "border: 1px solid var(--border)",
                            "box-shadow: 0 10px 28px rgba(0,0,0,0.14)",
                            "transform-origin: 50% 95%", "aspect-ratio: 1",
                            "object-fit: cover", "height: calc(var(--cw) * .2)",
                            "500 .85rem/1.4 var(--font-body)", "@media (width < 700px)",
                            "height: calc(var(--about-pin-height) + 70vh)",
                            "height: calc(var(--about-pin-height) + 50vh)", "position: sticky",
                            "top: var(--about-pin-top)",
                            "transition: translate 200ms ease", "--lift: -6px", "z-index: 4"):
            self.assertIn(declaration, css)
        transform = re.search(r"\.polaroid\s*\{([^}]+)", css)[1]
        self.assertIn("transform: rotate(calc(", transform)
        self.assertIn("var(--q)", transform)
        for selector, declarations in re.findall(r"([^{}]+)\{([^{}]+)\}", css):
            if ".polaroid:hover" in selector or ".polaroid:focus" in selector:
                self.assertTrue(all(".stage.is-fanned" in part for part in selector.split(",")))
        reduced = css.split("@media (prefers-reduced-motion: reduce)", 1)[1]
        self.assertIn(".about-runway.is-animated", reduced)
        self.assertIn("height: auto;", reduced)
        self.assertIn("position: static; top: auto;", reduced)
        self.assertIn("--q: 1; position: relative; top: auto", reduced)
        self.assertIn(".about-runway.is-animated:not(.is-panel-only) .about-grid", css)
        self.assertIn(".about-runway { overflow-anchor: none; }", css)
        self.assertNotRegex(css, r"\.polaroids\.is-animated\s+\.stage\s*\{")

    def test_polaroid_jpg_budget(self):
        folder = ROOT / "assets/images/polaroids"
        names = {name + ".jpg" for name in ("glove", "chess", "ski")}
        self.assertEqual({p.name for p in folder.glob("*.jpg")}, names)
        for name in names:
            image = folder / name
            self.assertTrue(image.is_file(), name)
            self.assertLess(image.stat().st_size, 200_000, name)
            self.assertTrue(image.read_bytes().startswith(b"\xff\xd8\xff"), name)

    def test_polaroid_scene_contract(self):
        script = (ROOT / "js/about-scene.js").read_text(encoding="utf-8")
        block = re.search(r"const SETTINGS = (\{.*?\n  \});", script, re.S)[1]
        block = re.sub(r"\b(\w+):", r'"\1":', block)
        settings = json.loads(re.sub(r",(\s*[\]}])", r"\1", block))
        self.assertEqual(settings, {
            "cardOffsetMultiplier": {"desktop": .9, "mobile": .6},
            "endRotations": {"glove": -13, "chess": 0, "ski": 13},
            "endVerticalOffsets": {"glove": 16, "chess": -6, "ski": 16},
            "fanWindow": {"start": .15, "end": .85},
        })
        for behavior in ('window.AboutScene = { setProgress, init }',
                         'stage.style.setProperty("--q", String(q))',
                         'stage.classList.toggle("is-fanned", q === 1)',
                         'wrapper.offsetHeight - pin.offsetHeight',
                         '(pinTop - wrapper.getBoundingClientRect().top) / distance',
                         'pin = panelOnly ? panel : grid',
                         'grid.getBoundingClientRect().height > window.innerHeight',
                         'runway.style.setProperty("--about-pin-height"',
                         'requestAnimationFrame(update)',
                         'addEventListener("scroll", queueUpdate, { passive: true })',
                         'removeEventListener("scroll", queueUpdate)',
                         't * t * (3 - 2 * t)', 'prefers-reduced-motion: reduce'):
            self.assertIn(behavior, script)
        self.assertNotRegex(script, r"pointerdown|pointermove|mousedown|touchstart|[\"']click[\"']|draggable")

    def test_no_retired_scene_references(self):
        removed = ("hill" + "-crest", "make" + "_scene_assets", "scene" + "-preview")
        for path in repository_text_files():
            text = path.read_text(encoding="utf-8").lower()
            for token in removed:
                self.assertNotIn(token, text, str(path.relative_to(ROOT)))

    def test_no_css_color_filters(self):
        for path in source_files():
            if path.suffix.lower() not in {".css", ".html"}:
                continue
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"(?i)\b(?:grayscale|saturate)\s*\(", str(path.relative_to(ROOT)))

    def test_polaroid_assets(self):
        interpreter = ROOT / "tools/.venv/Scripts/python.exe"
        if not interpreter.is_file():
            interpreter = ROOT / "tools/.venv/bin/python"
        if not interpreter.is_file():
            if not importlib.util.find_spec("PIL"):
                self.skipTest("Optional offline Pillow environment not installed")
            interpreter = Path(sys.executable)
        code = r"""
import io, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw
root=Path(sys.argv[1]);sys.path.insert(0,str(root/'tools'))
import make_polaroid_assets
buffer=io.BytesIO()
Image.new('RGB',(8,8)).save(buffer,'JPEG',quality=82)
with Image.open(buffer) as reference:quantization=reference.quantization
def verify(path, size):
    with Image.open(path) as image:
        image.load()
        assert image.format=='JPEG' and image.mode=='RGB'
        assert image.size==size and max(image.size)<=800
        assert image.info.get('progressive') or image.info.get('progression')
        assert not image.getexif()
        assert not any(key in image.info for key in ('exif','icc_profile','xmp','comment','photoshop'))
        assert image.quantization==quantization, 'JPEG quality must be 82'
for name,size in (('glove',(427,427)),('chess',(640,640)),('ski',(640,640))):
    verify(root/f'assets/images/polaroids/{name}.jpg',size)
with tempfile.TemporaryDirectory() as temp:
    fixture=Path(temp);source=fixture/'tools/source/polaroids';source.mkdir(parents=True)
    photo=Image.new('RGB',(640,480),(240,20,20))
    ImageDraw.Draw(photo).rectangle((0,240,319,479),fill=(20,240,20))
    exif=Image.Exif();exif[274]=6;exif[315]='Synthetic private tag'
    exif[34853]={1:'N',2:(1.0,2.0,3.0)}
    photo.save(source/'glove.jpg',exif=exif,icc_profile=b'Synthetic private profile')
    try:make_polaroid_assets.build(fixture)
    except ValueError as error:assert 'chess.jpg' in str(error) and 'ski.jpg' in str(error)
    else:raise AssertionError('Missing photos must stop processing')
    target=fixture/'assets/images/polaroids'
    assert not target.exists(), 'Preflight must not write partial output'
    Image.new('RGB',(1600,1000),(20,20,240)).save(source/'chess.jpg')
    Image.new('RGB',(21,35),(240,240,20)).save(source/'ski.jpg')
    originals={p.name:p.read_bytes() for p in source.iterdir()}
    make_polaroid_assets.build(fixture)
    assert sorted(p.name for p in target.iterdir())==sorted(make_polaroid_assets.FILES)
    for name,size in (('glove',(480,640)),('chess',(800,500)),('ski',(21,35))):
        verify(target/f'{name}.jpg',size)
    with Image.open(target/'glove.jpg') as image:
        r,g,b=image.getpixel((40,60));assert g>220 and r<40 and b<40, 'Apply EXIF orientation'
    assert {p.name:p.read_bytes() for p in source.iterdir()}==originals
    outputs={p.name:p.read_bytes() for p in target.iterdir()}
    make_polaroid_assets.build(fixture)
    assert {p.name:p.read_bytes() for p in target.iterdir()}==outputs
    (source/'ski.jpg').write_bytes(b'invalid image fixture')
    try:make_polaroid_assets.build(fixture)
    except OSError:pass
    else:raise AssertionError('Invalid photos must stop processing')
    assert {p.name:p.read_bytes() for p in target.iterdir()}==outputs
"""
        result = subprocess.run([str(interpreter), "-c", code, str(ROOT)],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_rendered_hero_name(self):
        if not BROWSER_TARGET:
            self.skipTest("Use --browser-target TARGET_ID for rendered hero checks.")
        from check_hero_browser import run_checks
        results = run_checks(BROWSER_TARGET)
        self.assertTrue({1440, 1024, 390} <= {item.get("width") for item in results})
        self.assertTrue(any(item.get("widths") == 441 for item in results))
        for result in results:
            self.assertEqual(result["failures"], [], result)

    def test_rendered_moon_theme(self):
        if not BROWSER_TARGET:
            self.skipTest("Use --browser-target TARGET_ID for rendered moon/theme checks.")
        from check_theme_browser import run_checks
        results = run_checks(BROWSER_TARGET)
        self.assertTrue(any(item.get("page") == "experience.html" for item in results))
        for result in results:
            self.assertEqual(result["failures"], [], result)

    def test_quotes_without_old_film(self):
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        quotes = generate.load_quotes()
        expected = [
            ("You see, but you do not observe.", "Arthur Conan Doyle", "A Scandal in Bohemia"),
            ("We learn from failure, not from success!", "Bram Stoker", "Dracula"),
            ("We can know only that we know nothing. And that is the highest degree of human wisdom.", "Leo Tolstoy", "War and Peace"),
            ("What makes the desert beautiful is that somewhere it hides a well...", "Antoine de Saint-Exupery", "The Little Prince"),
        ]
        self.assertEqual([(q["text"], q["author"], q["work"]) for q in quotes], expected)
        self.assertEqual(plain_text(re.search(r"<p data-quote-text>(.*?)</p>", home)[1]), expected[0][0])
        self.assertNotRegex(home, r"FILM_INDEX_START|travel-film")
        script = (ROOT / "js/home.js").read_text(encoding="utf-8")
        for behavior in ("Math.random()", "quotes.json", "motion.matches", "pointerType", "fine.matches"):
            self.assertIn(behavior, script)
        css = (ROOT / "css/styles.css").read_text(encoding="utf-8")
        self.assertNotRegex(css, r"\.travel-film|\.film-viewport")

    def test_moon_dark_mode(self):
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        buttons = [a for t, a in Document(home).elements if t == "button" and "data-theme-toggle" in a]
        self.assertEqual(len(buttons), 1)
        self.assertEqual({key: buttons[0][key] for key in ("type", "aria-label", "aria-pressed", "aria-describedby")},
                         {"type": "button", "aria-label": "Toggle dark mode", "aria-pressed": "false", "aria-describedby": "moon-hint"})
        self.assertLess(home.index("</main>"), home.index('class="orbit-footer"'))
        self.assertLess(home.index('class="orbit-footer"'), home.index('<footer class="site-footer">'))
        for asset in ("saturn.webp", "moon.webp"):
            self.assertIn(f'src="assets/images/objects/{asset}"', home)
        self.assertIn('id="moon-hint" aria-live="polite">Tap the moon</p>', home)
        script = (ROOT / "js/theme.js").read_text(encoding="utf-8")
        self.assertIn('root.setAttribute("data-theme", "dark")', script)
        self.assertIn('root.removeAttribute("data-theme")', script)
        self.assertIn("Tap the moon to go back", script)
        self.assertRegex(script, r"try\s*\{[^}]*localStorage\.setItem[^}]*\}\s*catch")
        self.assertNotIn("prefers-color-scheme", script)
        pages = list(ROOT.glob("*.html")) + list((ROOT / "projects").glob("*.html")) + [ROOT / "templates/project.html"]
        for page in pages:
            text = page.read_text(encoding="utf-8")
            self.assertEqual(text.count('class="orbit-footer"'), int(page.name == "index.html"), page.name)
            init = re.findall(r"<script data-theme-init>(.*?)</script>", text, re.S)
            self.assertEqual(len(init), 1, page.name)
            self.assertRegex(init[0], r'try\s*\{[^}]*localStorage\.getItem\("portfolio-theme"\)[^}]*\}\s*catch')
            self.assertNotIn("prefers-color-scheme", init[0])
            self.assertLess(text.index("<script data-theme-init>"), text.index('rel="stylesheet"'), page.name)
        css = (ROOT / "css/styles.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"\.orbit-moon:focus-visible\s*\{[^}]*outline: 2px solid var\(--night-text\)")
        self.assertRegex(css, r"@media \(prefers-reduced-motion: reduce\)[\s\S]*\.orbit-moon\s*\{[^}]*animation: none")
        self.assertIn('filter: drop-shadow(0 0 1px rgba(255,255,255,0.4))', css)
        self.assertRegex(css, r'\[data-theme="dark"\] \.hero-object\[data-hero-file="laptop\.png"\] img')

    def test_lightbox_and_project_thumbnails(self):
        script = (ROOT / "js/lightbox.js").read_text(encoding="utf-8")
        for behavior in ("aria-modal", "dialog", "inert", "aria-hidden", "ArrowLeft", "ArrowRight",
                         "Escape", "Tab", "focusin", "pointerdown", "pointerup", "pointercancel",
                         "returnFocus", "event.ctrlKey", "overlay.hidden", "lightbox-caption"):
            self.assertIn(behavior, script)
        self.assertIn('import { icon }', script)
        self.assertIn("initLightbox(grid)", (ROOT / "js/gallery.js").read_text(encoding="utf-8"))
        css = (ROOT / "css/styles.css").read_text(encoding="utf-8")
        self.assertRegex(css, r"\.project-thumb > img\s*\{[^}]*object-fit: contain")
        self.assertRegex(css, r"\.project-card\s*\{[^}]*border: 0[^}]*border-radius: 14px[^}]*background: var\(--surface\)")
        self.assertIn("box-shadow: 0 8px 24px rgba(17, 17, 17, .08)", css)
        self.assertNotRegex(css, r"\.project-thumb > img\s*\{[^}]*filter:")
        self.assertIn("width: 44px; height: 44px", css)
        self.assertIn('class", "ui-icon"', (ROOT / "js/icons.js").read_text(encoding="utf-8"))

    def test_gallery_progressive_entrance(self):
        page = (ROOT / "gallery.html").read_text(encoding="utf-8")
        doc = Document(page)
        gate = next(a for t, a in doc.elements if "data-gallery-entry" in a)
        self.assertIn("hidden", gate)
        main = next(a for t, a in doc.elements if t == "main")
        self.assertNotIn("hidden", main, "The static gallery must be visible without JS")
        shutter = next(a for t, a in doc.elements if "data-gallery-shutter" in a)
        self.assertEqual(shutter["type"], "button")
        self.assertIn("Snap a pic!", page)
        self.assertIn('src="assets/images/objects/camera.webp"', page)
        script = (ROOT / "js/gallery-experience.js").read_text(encoding="utf-8")
        for behavior in ("sessionStorage.getItem", "sessionStorage.setItem", "catch", "prefers-reduced-motion: reduce",
                         "IntersectionObserver", "isIntersecting", "pageshow", "unhandledrejection", "failOpen",
                         "focus"):
            self.assertIn(behavior, script)
        self.assertIn("}, 120)", script)
        self.assertIn("window.setTimeout(failOpen, 2000)", script)
        css = (ROOT / "css/styles.css").read_text(encoding="utf-8")
        self.assertIn("transition: opacity 1.5s ease", css)
        self.assertIn(".gallery-develop .gallery-photo { background: var(--background); }", css)
        self.assertIn(".gallery-develop .gallery-photo.is-developed img { opacity: 1; }", css)
        self.assertIn("window.galleryExperience?.failOpen()", (ROOT / "js/gallery.js").read_text(encoding="utf-8"))
    def test_gallery_files_metadata_and_fallback(self):
        entries = generate.load_gallery()
        html_text = (ROOT / "gallery.html").read_text(encoding="utf-8")
        self.assertNotIn("statue-of-david", html_text)
        self.assertTrue(all("statue-of-david" not in entry["file"] for entry in entries))
        doc = Document(html_text)
        cards = [a for t, a in doc.elements if a.get("class") == "gallery-card"]
        self.assertEqual(len(cards), len(entries))
        self.assertEqual([a["data-category"] for a in cards], [p["category"] for p in entries])
        images = [a for t, a in doc.elements if t == "img" and "/gallery/" in a.get("src", "")]
        self.assertEqual([a["alt"] for a in images], [p["alt"] for p in entries])
        captions = re.findall(r'<figcaption class="gallery-caption">(.*?)</figcaption>', html_text)
        self.assertEqual(
            [plain_text(caption) for caption in captions],
            [f'({number:02d}) {p["location"]}' + (f' {p["date"].strip()}' if p["date"].strip() else "")
             for number, p in enumerate(entries, start=1)],
        )
        self.assertTrue(all(isinstance(p["date"], str) for p in entries))
        image_count = f'{len(entries)} image{"" if len(entries) == 1 else "s"}'
        self.assertIn(f'<!-- GALLERY_COUNT_START -->{image_count}<!-- GALLERY_COUNT_END -->', html_text)
        self.assertTrue(all(not {"caption", "title", "description"}.intersection(p) for p in entries))
        script = (ROOT / "js/gallery.js").read_text(encoding="utf-8")
        self.assertIn("location.textContent = photo.location;", script)
        self.assertIn("date.textContent = photo.date.trim();", script)
        self.assertNotIn("photo.caption", script)
        for image, entry in zip(images, entries):
            self.assertEqual(image["loading"], "lazy")
            self.assertEqual((int(image["width"]), int(image["height"])), (entry["width"], entry["height"]))
            self.assertIn(entry["focus"], image["style"])
            self.assertIn(f'aspect-ratio: {entry["width"]} / {entry["height"]}', image["style"])
        expected_files = {name for entry in entries for name in (
            entry["file"], entry["file"].replace(".webp", "-full.webp"))}
        self.assertEqual({p.name for p in (ROOT / "assets/images/gallery").iterdir()}, expected_files)
        for path in (ROOT / "assets/images/gallery").glob("*"):
            self.assertEqual(path.suffix, ".webp")
            self.assertFalse(webp_info(path, metadata_free=True)["alpha"])
        for entry in entries:
            self.assertEqual(entry["width"], 800)
            self.assertEqual(entry["full_width"], 1800)
        self.assertIn("categories.length <= 1", (ROOT / "js/gallery.js").read_text(encoding="utf-8"))

    def test_gallery_editorial_captions(self):
        photo = copy.deepcopy(generate.load_gallery()[0])
        photo["location"] = "Toronto, Canada"
        for date in ("", "Aug 2026", "   ", 'Aug <2026> & "later"'):
            with self.subTest(date=date):
                photo["date"] = date
                markup = generate.gallery_figure(photo, 1)
                expected = "(01) Toronto, Canada" + (f" {date.strip()}" if date.strip() else "")
                self.assertEqual(plain_text(markup), expected)
                self.assertEqual('class="gallery-caption-date"' in markup, bool(date.strip()))
                self.assertIn('class="gallery-caption-number">(01)</span>', markup)
                self.assertNotIn("<2026>", markup)
        css = (ROOT / "css/gallery.css").read_text(encoding="utf-8")
        self.assertIn("grid-template-columns: repeat(2, minmax(0, 1fr))", css)
        self.assertIn("grid-template-columns: repeat(12, minmax(0, 1fr))", css)
        for span in (3, 4, 5, 6):
            self.assertIn(f"/ span {span}", css)
        self.assertIn("font-family: var(--font-mono)", css)
        self.assertNotIn("Math.random", (ROOT / "js/gallery.js").read_text(encoding="utf-8"))
        self.assertNotIn("css/gallery.css", (ROOT / "index.html").read_text(encoding="utf-8"))

    def test_gallery_validation_rejects_bad_data_and_metadata(self):
        original = generate.ROOT
        with tempfile.TemporaryDirectory(dir=ROOT / ".checks") as temporary:
            fixture = Path(temporary)
            shutil.copytree(ROOT / "assets/images/gallery", fixture / "assets/images/gallery")
            (fixture / "data").mkdir()
            entries = copy.deepcopy(generate.load_gallery())
            path = fixture / "data/gallery.json"
            try:
                generate.ROOT = fixture
                for field, value in (("alt", ""), ("location", ""), ("date", None), ("date", 2026),
                                     ("caption", "Unwanted description"),
                                     ("title", "Unwanted title"), ("description", "Unwanted description"),
                                     ("file", "../escape.webp"), ("focus", "center; color: pink"), ("width", 1)):
                    bad = copy.deepcopy(entries)
                    bad[0][field] = value
                    path.write_text(json.dumps(bad), encoding="utf-8")
                    with self.assertRaises(ValueError, msg=field):
                        generate.load_gallery()
                path.write_text(json.dumps(entries), encoding="utf-8")
                image = fixture / "assets/images/gallery" / entries[0]["file"]
                clean = image.read_bytes()
                for kind in (b"EXIF", b"XMP ", b"ICCP", b"IPTC"):
                    payload = b"GPS: synthetic fixture"
                    chunk = kind + struct.pack("<I", len(payload)) + payload + (b"\0" if len(payload) % 2 else b"")
                    body = clean[8:] + chunk
                    image.write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)
                    with self.assertRaisesRegex(ValueError, "metadata"):
                        generate.load_gallery()
                image.write_bytes(clean)
                image.unlink()
                with self.assertRaisesRegex(ValueError, "missing gallery image"):
                    generate.load_gallery()
            finally:
                generate.ROOT = original

    def test_offline_image_tools(self):
        interpreter = ROOT / "tools/.venv/Scripts/python.exe"
        if not interpreter.is_file():
            interpreter = ROOT / "tools/.venv/bin/python"
        if not interpreter.is_file():
            if not all(importlib.util.find_spec(m) for m in ("PIL", "numpy")):
                self.skipTest("Optional offline Pillow/NumPy environment not installed")
            interpreter = Path(sys.executable)
        code = r"""
import json, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
root=Path(sys.argv[1]);sys.path.insert(0,str(root/'tools'))
import make_gallery
import process_objects
for background,foreground in ((255,100),(0,160)):
    gray=Image.new('L',(80,80),background)
    ImageDraw.Draw(gray).rectangle((20,20,60,60),fill=foreground)
    alpha,removed=process_objects.remove_background(gray,Image.new('L',gray.size,255))
    assert alpha.getpixel((0,0))==0 and alpha.getpixel((40,40))==255
    assert removed==('white' if background==255 else 'black')
for path in (root/'assets/images/objects').glob('*.webp'):
    with Image.open(path) as image:
        pixels=np.asarray(image)
        assert image.mode=='RGBA' and max(image.size)<=900
        assert np.array_equal(pixels[:,:,0],pixels[:,:,1]) and np.array_equal(pixels[:,:,1],pixels[:,:,2])
        assert pixels[:,:,3].min()==0 and pixels[:,:,3].max()>0
        assert not any(k in image.info for k in ('exif','xmp','icc_profile'))
for path in (root/'assets/images/gallery').glob('*.webp'):
    with Image.open(path) as image:
        assert not image.getexif() and not any(k in image.info for k in ('exif','xmp','icc_profile'))
with tempfile.TemporaryDirectory(dir=root/'.checks') as temp:
    fixture=Path(temp);source=fixture/'tools/source/gallery';source.mkdir(parents=True)
    photo=Image.new('RGB',(60,40),(255,0,0))
    for x in range(30):
        for y in range(20,40):photo.putpixel((x,y),(0,255,0))
    exif=Image.Exif();exif[274]=6;exif[315]='Synthetic private tag'
    exif[34853]={1:'N',2:(1.0,2.0,3.0)}
    first=source/'first-photo.png';photo.save(first,exif=exif)
    try:make_gallery.build(fixture)
    except ValueError as error:assert '--location' in str(error)
    else:raise AssertionError('New photos must have an explicit location')
    entries,removed=make_gallery.build(fixture,location='Oxford')
    assert entries[0]['location']=='Oxford' and entries[0]['category']=='travel' and entries[0]['date']==''
    assert not {'caption','title','description'}.intersection(entries[0])
    assert entries[0]['alt']=='First photo'
    assert (entries[0]['width'],entries[0]['height'])==(800,1200)
    with Image.open(fixture/'assets/images/gallery'/entries[0]['file']) as thumb:
        r,g,b=thumb.getpixel((100,100));assert g>240 and r<15 and b<15
        assert not thumb.getexif() and 'exif' not in thumb.info
    data=fixture/'data/gallery.json'
    entries[0].update(location='Edited location',date='Aug 2026',alt='Edited alt',focus='left top',category='food',custom={'keep':True})
    data.write_text(json.dumps(entries),encoding='utf-8');before=data.read_bytes()
    make_gallery.build(fixture);assert data.read_bytes()==before
    food=source/'food';food.mkdir();photo.save(food/'second-photo.png')
    updated,_=make_gallery.build(fixture,location='Milan')
    assert len(updated)==2 and updated[0]==entries[0] and updated[1]['category']=='food'
    assert updated[1]['location']=='Milan' and updated[1]['date']==''
    subset,_=make_gallery.build(fixture,source=food)
    assert subset==updated
    dirty=json.loads(data.read_text(encoding='utf-8'))
    dirty[0].update(caption='Old title',title='Old title',description='Old description')
    data.write_text(json.dumps(dirty),encoding='utf-8')
    cleaned,_=make_gallery.build(fixture)
    assert cleaned==updated
    first.unlink();retained,removed=make_gallery.build(fixture)
    assert retained==updated and removed==[entries[0]['file']]
    excluded=source/'excluded-photo.png';photo.save(excluded);original=excluded.read_bytes()
    exclusions=fixture/'tools/gallery-exclusions.json'
    exclusions.write_text(json.dumps(['travel-excluded-photo.webp']),encoding='utf-8')
    after,_=make_gallery.build(fixture)
    assert after==retained and excluded.read_bytes()==original
    assert not (fixture/'assets/images/gallery/travel-excluded-photo.webp').exists()
    assert not (fixture/'assets/images/gallery/travel-excluded-photo-full.webp').exists()
    for invalid in ({},['../escape.webp'],[123]):
        exclusions.write_text(json.dumps(invalid),encoding='utf-8')
        try:make_gallery.build(fixture)
        except ValueError:pass
        else:raise AssertionError('Invalid exclusions accepted')
print('Decoded all pixels; orientation, metadata stripping, edited entries, additions and removals verified.')
"""
        result = subprocess.run([str(interpreter), "-c", code, str(ROOT)], capture_output=True, text=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
    def test_no_pictographic_characters(self):
        ui = set(source_files())
        errors = []
        for path in repository_text_files():
            text = path.read_text(encoding="utf-8")
            # Development fixtures may contain escaped test glyphs, never literal emoji.
            if path not in ui:
                text = "".join(c for c in text if ord(c) > 127)
            errors.extend(f"{path.relative_to(ROOT)}: {error}" for error in pictograph_errors(text))
        self.assertEqual(errors, [], "\n" + "\n".join(errors))

    def test_palette_only(self):
        css = ROOT / "css/styles.css"
        errors = [f"{css.relative_to(ROOT)}: {e}" for e in css_palette_errors(css.read_text(encoding="utf-8"))]
        for path in source_files():
            text = path.read_text(encoding="utf-8")
            if path.suffix == ".svg":
                errors.extend(f"{path.relative_to(ROOT)}: {e}" for e in svg_palette_errors(text))
            elif path.suffix == ".html":
                for style in re.findall(r"<style[^>]*>(.*?)</style>", text, flags=re.S):
                    errors.extend(f"{path.relative_to(ROOT)}: {e}" for e in css_palette_errors(style))
                for _, attrs in Document(text).elements:
                    if "style" in attrs:
                        errors.extend(f"{path.relative_to(ROOT)}: {e}" for e in css_palette_errors(attrs["style"]))
                for inline in re.findall(r"<svg\b.*?</svg>", text, flags=re.S):
                    errors.extend(f"{path.relative_to(ROOT)}: {e}" for e in svg_palette_errors(inline))
        self.assertEqual(errors, [], "\n" + "\n".join(errors))

    def test_design_guards_reject_invalid_inputs(self):
        for codepoint in (0x1f000, 0x1faff, 0x2600, 0x27bf, 0x2b00, 0x2bff, 0xfe0f, 0x1f1e6, 0x231a, 0x23f0, 0x25b6, 0x2197, 0x2022, 0x20e3):
            self.assertTrue(pictograph_errors(chr(codepoint)))
        self.assertTrue(pictograph_errors("&#x1f680;"))
        self.assertTrue(pictograph_errors(r"\ud83d\ude80"))
        self.assertTrue(pictograph_errors(r"\u{1f680}"))
        self.assertFalse(pictograph_errors("vg, 01A, Georgia, Inter, – and ©"))
        self.assertTrue(pictograph_errors(r"\2197 "))
        self.assertTrue(pictograph_errors("&#xFE0F;"))
        self.assertTrue(pictograph_errors(r"\uFE0F"))
        for color in ("#808080", "#123", "#12345678", "gray", "white", "#FF0000", "#FAF9F6",
                      "rgb(1 2 3 / .2)", "hsl(0 0% 50%)", "color(srgb 0 0 0)"):
            self.assertTrue(css_palette_errors(f".example {{ background: {color}; }}"), color)
            self.assertTrue(svg_palette_errors(f'<svg xmlns="http://www.w3.org/2000/svg"><path fill="{color}"/></svg>'), color)
        for color in ("#FFFFFF", "#fff", "rgba(255,255,255,.15)", "#f7f5f0", "#7A1F2B", "#B8485A", "#121212", "#1A1A1A", "#2A2A2A", "#F2EEE6", "#BDB8AE", "#EFECE5", "#D9D5CC22", "#5E5E5E", "rgba(247,245,240,.15)", "#F5F5F4", "#E6E6E3", "#111111", "#6B6B6B", "rgba(0,0,0,.12)",
                      "rgb(11 11 11 / 25%)", "transparent", "#F7F5F0 !important"):
            self.assertFalse(color_errors(color), color)
        self.assertTrue(css_palette_errors(".example { --bad: pink; color: var(--bad); }"))
        self.assertTrue(css_palette_errors(".example { color: var(--missing, brown); }"))
        self.assertFalse(color_errors("url(#face)"))
        self.assertTrue(css_palette_errors("""a { background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg'%3E%3Cpath fill='%23808080'/%3E%3C/svg%3E"); }"""))
        # Prove the actual build checks fail and report the offending file.
        checks = ROOT / ".checks"
        checks.mkdir(exist_ok=True)
        original_root = ROOT
        with tempfile.TemporaryDirectory(dir=checks) as temporary:
            fixture = Path(temporary)
            (fixture / "css").mkdir()
            (fixture / "css/styles.css").write_text("body { color: #808080; }", encoding="utf-8")
            (fixture / "bad.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg"><text>' + chr(0x1f680) + '</text></svg>',
                encoding="utf-8",
            )
            try:
                globals()["ROOT"] = fixture
                for name, evidence in (("test_no_pictographic_characters", "bad.svg"), ("test_palette_only", "#808080")):
                    result = unittest.TestResult()
                    SiteChecks(name).run(result)
                    self.assertEqual(len(result.failures), 1)
                    self.assertFalse(result.errors)
                    self.assertIn(evidence, result.failures[0][1])
            finally:
                globals()["ROOT"] = original_root

    def test_assets_and_no_deleted_references(self):
        for name in ("laptop", "coffee", "camera", "stamp", "stamp-ink", "saturn", "moon", "mail", "pen"):
            path = ROOT / f"assets/images/objects/{name}.webp"
            info = webp_info(path, metadata_free=True)
            self.assertTrue(info["alpha"], name)
            self.assertLessEqual(max(info["width"], info["height"]), 900)
        self.assertEqual(list((ROOT / "assets/icons").glob("*")), [])
        self.assertEqual(list((ROOT / "assets/graphics").glob("*")), [])
        grain = ET.parse(ROOT / "assets/textures/film-grain.svg")
        self.assertEqual(len(grain.findall(".//{*}feTurbulence")), 1)
        self.assertEqual(grain.find(".//{*}feColorMatrix").attrib["values"], "0")
        css = (ROOT / "css/styles.css").read_text(encoding="utf-8")
        for value in ('film-grain.svg', 'gradient(', 'film-strip.svg'):
            self.assertNotIn(value, css)
        self.assertIn("mix-blend-mode: multiply", css)
        for selector, declarations in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            if "mix-blend-mode: screen" in declarations:
                self.assertIn(selector.strip(), {".orbit-saturn", ".orbit-moon"})
        self.assertIn('pointer-events: none', css)
        for match in re.finditer(r'url\(["\']?([^)"\']+)["\']?\)', css):
            url = match[1]
            if urlsplit(url).scheme or url.startswith("#"):
                continue
            self.assertTrue((ROOT / "css" / unquote(url)).resolve().is_file(), url)
        result = subprocess.run(["git", "-C", str(ROOT), "diff", "--name-only", "--diff-filter=D", "HEAD"],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        deleted = [line for line in result.stdout.splitlines() if line]
        for path in source_files():
            text = path.read_text(encoding="utf-8")
            for name in deleted:
                self.assertNotIn(name, text, f"{path.relative_to(ROOT)} references deleted {name}")
    def test_home_sections_and_exact_copy(self):
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"<section[^>]*aria-labelledby=\"([^\"]+)\"", home), [
            "hero-title", "about-title", "work-title", "off-clock-title", "contact-strip-title",
        ])
        self.assertNotIn('class="section-rail"', home)
        about = re.search(r'<div class="about-copy">(.*?)</div>', home, re.S)[1]
        self.assertEqual([plain_text(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", about, re.S)], [
            "I'm an Industrial Engineering student at Columbia University in New York, with a minor in Economics and AI. My coursework focuses on data analytics, stochastics, and optimization, which I'm interested in applying to products and operations.",
            "At Kraft Heinz, I focused on operations and continuous improvement, driving projects across functional teams. Previously, I gained hands-on engineering experience at Trophy Foods, and I founded SnackSpot, a direct-to-consumer snack kit company.",
            "On campus, I co-lead Columbia's INFORMS chapter, serve on Engineering Student Council, and connect students with New York's food community through Gourmand. Outside of work, I enjoy food and restaurant reviews, photography, travel, Pilates, golf, and hiking.",
        ])
        self.assertNotIn("<a ", about)
        self.assertNotIn("assets/images/vanessa-glowczewski.jpg", home)
        self.assertEqual(home.count('class="polaroid"'), 3)
        self.assertNotIn('class="about-personal"', home)
        self.assertNotIn('class="about-layout"', home)
        self.assertNotIn("currently-title", home)
        self.assertNotIn('class="sticky-note"', home)
        self.assertNotIn("data-project-grid", home)
        self.assertNotIn("js/projects.js", home)
        work = re.search(r'<section[^>]*id="selected-work".*?</section>', home, re.S)[0]
        self.assertNotIn("project-card", work)
        self.assertEqual(plain_text(re.search(r'<p class="projects-blurb">(.*?)</p>', work, re.S)[1]),
            "I'm interested in studying artificial intelligence (AI engineering), and I'm equally drawn to business. Through my economics courses, I explore how companies can stay competitive and develop strategies that adapt to an ever-changing world.")
        self.assertIn('href="projects.html"', work)
        self.assertIn('<body class="home-page">', home)
        interests = re.findall(r'<article class="interest-card"[^>]*>(.*?)</article>', home, re.S)
        self.assertEqual(len(interests), 3)
        self.assertEqual([plain_text(re.search(r"<p>(.*?)</p>", card)[1]) for card in interests], [
            "I have taken Spanish Pragmatics and Advanced Spanish through Columbia's LAIC department.",
            "I'm fascinated by space, especially space exploration and the search for other life.",
            "I love a good classic. Favorites include Pride and Prejudice, Dracula, Jane Eyre, and And Then There Were None.",
        ])
        for number, (card, title) in enumerate(zip(interests, ("Spanish", "Space", "Literature")), 1):
            self.assertIn(f"<h3>{title}</h3>", card)
            self.assertNotRegex(card, r"<img\b")
            self.assertIn(f'<span class="interest-number">{number:02}</span>', card)
            self.assertNotRegex(card, r"<a\b")
        self.assertEqual(re.findall(r"<em>(.*?)</em>", interests[2]), [
            "Pride and Prejudice", "Dracula", "Jane Eyre", "And Then There Were None",
        ])
        strip = home.split('id="get-in-touch"', 1)[1].split("</section>", 1)[0]
        self.assertIn("Get in touch.</h2>", strip)
        self.assertEqual({a["data-contact"]: a["href"] for t, a in Document(strip).elements if t == "a"}, {
            "email": "mailto:vanessaglowczewski@gmail.com",
            "linkedin": "https://www.linkedin.com/in/vanessa-glowczewski/",
        })

    def test_experience_groups_and_chronology(self):
        page = (ROOT / "experience.html").read_text(encoding="utf-8")
        self.assertIn("<title>Experience — Vanessa Glowczewski</title>", page)
        self.assertNotIn('class="about-copy"', page)
        self.assertNotIn('class="polaroid"', page)
        groups = re.findall(r'<section class="receipt-group".*?</section>', page, re.S)
        self.assertEqual(len(groups), 3)
        self.assertEqual([plain_text(re.search(r"<h2[^>]*>(.*?)</h2>", group)[1]) for group in groups], [
            "Work Experience", "Leadership & Involvement", "Education",
        ])
        expected_titles = [
            ["Supply Chain Development Innovation Intern, Kraft Heinz", "Engineering & EHS Intern, Trophy Foods"],
            ["Engineering Student Council · Campus Affairs", "Columbia Gourmand · Vice President", "Columbia INFORMS · Co-President", "Multicultural Business Association · Fellow", "Mentor, Society of Women Engineers"],
            ["Columbia University · Industrial Engineering"],
        ]
        expected_dates = [
            ["May – Aug 2026", "Jun – Aug 2025"],
            ["May 2025 – Present", "Jan 2025 – Present", "Sep 2024 – Present", "Oct 2026 – Present", "Sep 2024 – Present"],
            ["May 2028"],
        ]
        for group, titles, dates in zip(groups, expected_titles, expected_dates):
            self.assertEqual([plain_text(t) for t in re.findall(r"<h3>(.*?)</h3>", group)], titles)
            self.assertEqual(re.findall(r'<span class="receipt-date">(.*?)</span>', group), dates)
        self.assertIn("Mentor in SWE's mentorship program. Attended the 2026 SWE conference in Boston.", groups[1])
        self.assertEqual(re.findall(r"<p>(.*?)</p>", groups[0]), [
            "Operations projects.", "Engineering projects.",
        ])
        self.assertEqual(plain_text(re.search(r'<h1 id="page-title">(.*?)</h1>', page)[1]), "EXPERIENCE")
        for addition in ("CHECK #2026", "THANK YOU", 'class="receipt-slot"', 'class="receipt-barcode"'):
            self.assertIn(addition, page)
        self.assertEqual(plain_text(re.search(r'<div class="receipt-stamp".*?</div>', page)[0]), "")
        items = [a for t, a in Document(page).elements if "data-receipt-item" in a]
        self.assertEqual(len(items), 8)
        total = re.search(r"<!-- RECEIPT_TOTAL_START -->(\d+)<!-- RECEIPT_TOTAL_END -->", page)
        self.assertEqual(int(total[1]), len(items))
        css = (ROOT / "css/styles.css").read_text(encoding="utf-8")
        self.assertIn("max-width: 420px", css)
        self.assertIn("font: 400 .75rem/1.65 var(--font-mono)", css)
        for selector, declarations in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            if re.search(r"\b(?:dotted|dashed)\b", declarations):
                self.assertEqual(selector.strip(), ".receipt-leader")
                self.assertIn("1px dotted", declarations)
        self.assertIn(".site-footer { border-top: 1px solid var(--line); background: var(--background); }", css)
        self.assertIn("animation: receipt-print 1s", css)
        self.assertIn("animation: stamp-land 320ms 1s", css)
        self.assertIn("clip-path: polygon(", css)
        self.assertIn("box-shadow: 0 10px 24px", css)
        # Changing the HTML source must change TOTAL without a browser or hand edits.
        original = generate.ROOT
        with tempfile.TemporaryDirectory(dir=ROOT / ".checks") as temporary:
            fixture = Path(temporary)
            path = fixture / "experience.html"
            path.write_text(re.sub(r'<li class="receipt-item" data-receipt-item>.*?</li>', "", page, count=1, flags=re.S), encoding="utf-8")
            try:
                generate.ROOT = fixture
                generate.update_receipt_total()
                self.assertIn("<!-- RECEIPT_TOTAL_START -->7<!-- RECEIPT_TOTAL_END -->", path.read_text(encoding="utf-8"))
            finally:
                generate.ROOT = original

    def test_removed_sources_and_project_link_policy(self):
        sources = list(ROOT.glob("*.html")) + list(ROOT.glob("*.md")) + [ROOT / "sitemap.xml"]
        for folder in ("js", "css", "tools", "templates", "data", "assets"):
            sources.extend(p for p in (ROOT / folder).rglob("*") if p.suffix in {".html", ".md", ".js", ".css", ".py", ".json", ".svg"}
                           and not {".venv", "source", "screenshots", "__pycache__"}.intersection(p.relative_to(ROOT).parts))
        for path in sources:
            text = path.read_text(encoding="utf-8").lower()
            for removed in ("no" + "tion", "about" + ".html"):
                self.assertNotIn(removed, text, str(path.relative_to(ROOT)))
        self.assertEqual([[link["url"] for link in p["links"]] for p in generate.load_projects()], [
            ["https://snackspot.ca/"], [], [], ["https://github.com/vglowczewski/restaurant-alternatives"],
        ])

    def test_palette_contrast(self):
        css = (ROOT / "css/styles.css").read_text(encoding="utf-8")
        def palette(selector):
            block = re.search(re.escape(selector) + r"\s*\{(.*?)\}", css, re.S)[1]
            return {k: v for k, v in re.findall(r"--([\w-]+):\s*(#[0-9A-Fa-f]{6});", block)
                    if k in {"bg", "surface", "border", "text", "muted"}}
        light = palette(":root")
        self.assertEqual(light, {"bg": "#FFFFFF", "surface": "#F5F5F4", "border": "#E6E6E3",
                                 "text": "#111111", "muted": "#6B6B6B"})
        dark = palette('[data-theme="dark"]')
        self.assertEqual(dark, {"bg": "#0A0A0A", "surface": "#161616", "border": "#2A2A2A",
                                "text": "#F2F2F0", "muted": "#A0A0A0"})
        def luminance(color):
            channels = [int(color[i:i+2],16)/255 for i in (1,3,5)]
            return sum((c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4)*w for c,w in zip(channels,(.2126,.7152,.0722)))
        def contrast(a, b):
            a, b = luminance(a), luminance(b)
            return (max(a,b)+.05)/(min(a,b)+.05)
        for theme in (light, dark):
            for background in ("bg", "surface"):
                for foreground in ("text", "muted"):
                    self.assertGreaterEqual(contrast(theme[foreground], theme[background]), 4.5, (foreground, background))

    def test_theme_typography_and_shared_copy(self):
        css = (ROOT / "css/styles.css").read_text(encoding="utf-8")
        self.assertIn('--font-display: var(--font-body);', css)
        self.assertIn('--font-body: "Inter", sans-serif;', css)
        self.assertIn('--font-mono: "Courier Prime", monospace;', css)
        self.assertIn("font-variant-emoji: text", css)
        self.assertIn('[data-theme="dark"]', css)
        self.assertIn('font: 400 .8rem/1.4 var(--font-body)', css)
        for selector, declarations in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            if "var(--font-mono)" in declarations:
                self.assertIn(".receipt", selector)
            if "var(--accent)" in declarations:
                self.assertTrue(any(value in selector for value in (":hover", ":focus-within", ".stamp-ink", 'aria-current="page"')), selector)
        home = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertEqual(plain_text(re.search(r'<p class="hero-position">(.*?)</p>', home)[1]),
                         "Industrial Engineering student at Columbia, interested in product, AI, and operations.")
        pages = list(ROOT.glob("*.html")) + list((ROOT / "projects").glob("*.html")) + [ROOT / "templates/project.html"]
        for page in pages:
            text = page.read_text(encoding="utf-8")
            footer = re.search(r'<div class="footer-main">(.*?)</div></div>', text, re.S)[1]
            self.assertEqual(plain_text(footer), "Want to connect? Let's chat.")
            elements = Document(text).elements
            self.assertTrue(any(t == "meta" and a.get("name") == "theme-color" and a.get("content") == "#FFFFFF" for t, a in elements))
            self.assertTrue(any(t == "script" and a.get("src", "").endswith("js/theme.js") and "defer" in a for t, a in elements))
            for heading in re.findall(r"<h[12]\b.*?</h[12]>", text, re.S):
                self.assertNotRegex(heading, r"/(?:stamp|calculator)\.")
        for path in source_files():
            for url in re.findall(r'https://fonts\.googleapis\.com/[^"\'<>\s]+', path.read_text(encoding="utf-8")):
                families = re.findall(r"[?&]family=([^&]+)", html.unescape(url))
                self.assertTrue(families and all(f.startswith(("Inter:", "Courier+Prime:")) for f in families), str(path))
                if any(f.startswith("Courier+Prime:") for f in families):
                    self.assertIn(path.name, {"experience.html", "gallery.html"})

    def test_resume_is_not_publicly_downloadable(self):
        pages = list(ROOT.glob("*.html")) + list((ROOT / "projects").glob("*.html"))
        for page in pages:
            for tag, attrs in Document(page.read_text(encoding="utf-8")).elements:
                self.assertNotIn("data-resume", attrs, page.name)
                if tag == "a":
                    self.assertNotIn("download", attrs, page.name)
                    self.assertNotIn("resume", attrs.get("href", "").lower(), page.name)
        script = (ROOT / "js/site.js").read_text(encoding="utf-8")
        self.assertNotIn("showResumeNote", script)
        self.assertNotIn("data-resume", script)
        documents = [
            path for path in (ROOT / "assets").rglob("*")
            if "resume" in path.name.lower() and path.suffix.lower() in {".pdf", ".doc", ".docx"}
        ]
        self.assertEqual(documents, [], "Reference resumes must not be hosted in public assets")
        experience = Document((ROOT / "experience.html").read_text(encoding="utf-8"))
        self.assertIn("experience", experience.ids)

    def test_supplied_personal_details(self):
        expected = {
            "email": "mailto:vanessaglowczewski@gmail.com",
            "linkedin": "https://www.linkedin.com/in/vanessa-glowczewski/",
            "github": "https://github.com/vglowczewski/",
        }
        contact = (ROOT / "contact.html").read_text(encoding="utf-8")
        links = {attrs["data-contact"]: attrs.get("href") for tag, attrs in Document(contact).elements if tag == "a" and "data-contact" in attrs}
        self.assertEqual(links, expected, "Contact links must also work without JavaScript")
        self.assertNotIn("hello@example.com", contact)
        self.assertNotIn("TODO: Add LinkedIn", contact)
        self.assertNotIn("TODO: Add GitHub", contact)
        site_js = (ROOT / "js/site.js").read_text(encoding="utf-8")
        for url in expected.values():
            self.assertIn(url.removeprefix("mailto:"), site_js)
        experience = (ROOT / "experience.html").read_text(encoding="utf-8")
        for fact in ("Columbia University", "Industrial Engineering", "May 2028", "Trophy Foods", "INFORMS", "Gourmand", "Multicultural Business Association"):
            self.assertIn(fact, experience)
        self.assertNotIn("TODO: Dates", experience)
        portrait = ROOT / "assets/images/vanessa-glowczewski.jpg"
        self.assertTrue(portrait.read_bytes().startswith(b"\xff\xd8\xff"))
        self.assertNotIn('src="assets/images/vanessa-glowczewski.jpg"', (ROOT / "index.html").read_text(encoding="utf-8"))

    def test_project_data_and_generated_content(self):
        for project in generate.load_projects():
            page = (ROOT / "projects" / f'{project["slug"]}.html').read_text(encoding="utf-8")
            doc = Document(page)
            self.assertIn(generate.escape(project["title"]), page)
            for field in ("summary", "role", "problem", "approach", "outcome"):
                self.assertIn(generate.escape(project[field]), page)
            for section in ("overview", "problem", "approach", "outcome", "links"):
                self.assertIn(section, doc.ids)
            self.assertEqual('<dt class="label">Year</dt>' in page, bool(project["year"].strip()))
            if project.get("note"):
                self.assertIn(generate.escape(project["note"]), page)
                self.assertTrue(any(tag == "p" and attrs.get("class") == "note" for tag, attrs in doc.elements))
            for link in project["links"]:
                if link["url"]:
                    self.assertTrue(any(tag == "a" and attrs.get("href") == link["url"] and attrs.get("class") == "text-link" for tag, attrs in doc.elements))
            self.assertNotIn("TODO: This is a draft case study", page)

    def test_gallery_theme_backgrounds(self):
        css = (ROOT / "css/styles.css").read_text(encoding="utf-8")
        expected = (
            ".gallery-entry-pending body, .gallery-entry-active",
            ".gallery-entry-active .site-header", ".gallery-entry",
            ".gallery-flash", ".gallery-develop .gallery-photo",
        )
        for selector in expected:
            rule = re.search(re.escape(selector) + r"\s*\{([^}]+)\}", css)[1]
            self.assertIn("background: var(--background)", rule, selector)
        for selector, rule in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            if "gallery" in selector and "lightbox" not in selector:
                for value in re.findall(r"background(?:-color)?:\s*([^;]+)", rule):
                    self.assertNotRegex(value, r"(?i)#fff(?:fff)?\b|\bwhite\b|var\(--(?:paper|cards)\)")
        gallery_css = (ROOT / "css/gallery.css").read_text(encoding="utf-8")
        self.assertIn(".gallery-page { background: var(--bg); }", gallery_css)
        self.assertRegex(gallery_css, r"\.gallery-page \.gallery-lightbox\s*\{[^}]*background: var\(--surface\)")
        self.assertIn('<meta name="theme-color" content="#FFFFFF">', (ROOT / "gallery.html").read_text(encoding="utf-8"))
        for name in ("js/gallery.js", "js/gallery-experience.js", "js/lightbox.js"):
            self.assertNotRegex((ROOT / name).read_text(encoding="utf-8"), r"(?i)#[f]{3}(?:[f]{3})?\b")

    def test_coffee_favicons(self):
        expected = {"favicon.ico": "16x16 32x32 48x48", "favicon-32.png": "32x32",
                    "apple-touch-icon.png": "180x180", "icon-192.png": "192x192", "icon-512.png": "512x512"}
        for name, sizes in expected.items():
            content = (ROOT / "assets" / name).read_bytes()
            if name.endswith(".png"):
                self.assertEqual(content[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(struct.unpack(">II", content[16:24]), tuple(map(int, sizes.split("x"))))
            else:
                self.assertEqual(struct.unpack("<HHH", content[:6]), (0, 1, 3))
                actual = [tuple(content[offset:offset+2]) for offset in range(6, 54, 16)]
                self.assertEqual(actual, [(16, 16), (32, 32), (48, 48)])
        self.assertFalse((ROOT / "assets" / ("favicon" + ".svg")).exists())
        pages = list(ROOT.glob("*.html")) + list((ROOT / "projects").glob("*.html")) + [ROOT / "templates/project.html"]
        for page in pages:
            source = page.read_text(encoding="utf-8").replace("$favicon_links", generate.favicon_links("../"))
            links = [attrs for tag, attrs in Document(source).elements if tag == "link" and attrs.get("rel") in {"icon", "apple-touch-icon"}]
            self.assertEqual(len(links), len(expected), page.name)
            for name, sizes in expected.items():
                link = [a for a in links if a.get("href", "").endswith(f"assets/{name}?v=2")]
                self.assertEqual(len(link), 1, (page.name, name))
                self.assertEqual(link[0]["sizes"], sizes)
            self.assertRegex(source, r'<a class="wordmark"[^>]+>Vanessa Glowczewski</a>')

    def test_shared_social_preview(self):
        expected = "https://vglowczewski.github.io/assets/social-card.png?v=2"
        self.assertEqual(generate.SOCIAL_IMAGE, expected)
        image = (ROOT / "assets/social-card.png").read_bytes()
        self.assertTrue(image.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(struct.unpack(">II", image[16:24]), (1200, 630))
        self.assertLess(len(image), 1_000_000)
        self.assertFalse((ROOT / "assets/images" / ("social-" + "preview.png")).exists())
        source = (ROOT / "tools/social-preview.html").read_text(encoding="utf-8")
        self.assertNotRegex(source, r"(?i)<svg\b|data:image/svg")
        self.assertNotIn("Georgia, serif", source)
        self.assertIn("Inter, sans-serif", source)
        self.assertEqual(plain_text(re.search(r"<h1>(.*?)</h1>", source)[1]).replace("\n", ""), "VanessaGlowczewski")
        self.assertIn("Industrial Engineering student at Columbia, interested in product, AI, and operations.", source)
        objects = [Path(a["src"]).stem for tag, a in Document(source).elements if tag == "img"]
        self.assertCountEqual(objects, ["laptop", "camera", "mail", "pen", "coffee"])
        pages = list(ROOT.glob("*.html")) + list((ROOT / "projects").glob("*.html")) + [ROOT / "templates/project.html"]
        for page in pages:
            source = page.read_text(encoding="utf-8").replace("$site_meta", generate.site_meta(None, "projects/example.html"))
            elements = Document(source).elements
            with self.subTest(page=page.name):
                for key, name, value in (
                    ("property", "og:image", expected), ("name", "twitter:image", expected),
                    ("property", "og:image:width", "1200"), ("property", "og:image:height", "630"),
                    ("property", "og:image:alt", generate.SOCIAL_ALT),
                    ("name", "twitter:card", "summary_large_image"),
                ):
                    values = [attrs.get("content") for tag, attrs in elements if tag == "meta" and attrs.get(key) == name]
                    self.assertEqual(values, [value])

    def test_project_images_are_durable_local_assets(self):
        signatures = {
            ".png": b"\x89PNG\r\n\x1a\n",
            ".jpg": b"\xff\xd8\xff",
            ".jpeg": b"\xff\xd8\xff",
            ".gif": b"GIF8",
        }
        for project in generate.load_projects():
            for image in project["images"]:
                path = ROOT / image["src"]
                content = path.read_bytes()
                with self.subTest(image=image["src"]):
                    suffix = path.suffix.lower()
                    if suffix == ".svg":
                        self.assertEqual(ET.fromstring(content).tag, "{http://www.w3.org/2000/svg}svg")
                    elif suffix == ".webp":
                        self.assertEqual(content[:4], b"RIFF")
                        self.assertEqual(content[8:12], b"WEBP")
                        dimensions = None
                        offset = 12
                        while offset + 8 <= len(content):
                            kind = content[offset:offset + 4]
                            size = int.from_bytes(content[offset + 4:offset + 8], "little")
                            chunk = content[offset + 8:offset + 8 + size]
                            if kind == b"VP8 ":
                                self.assertEqual(chunk[3:6], b"\x9d\x01\x2a")
                                dimensions = tuple(n & 0x3fff for n in struct.unpack("<HH", chunk[6:10]))
                            elif kind == b"VP8L":
                                bits = int.from_bytes(chunk[1:5], "little")
                                dimensions = ((bits & 0x3fff) + 1, ((bits >> 14) & 0x3fff) + 1)
                            elif kind == b"VP8X":
                                dimensions = tuple(int.from_bytes(chunk[i:i + 3], "little") + 1 for i in (4, 7))
                            if dimensions:
                                break
                            offset += 8 + size + (size % 2)
                        self.assertEqual(dimensions, (image["width"], image["height"]), "Stored WebP dimensions must match project data")
                    elif suffix == ".avif":
                        self.assertEqual(content[4:8], b"ftyp")
                        self.assertIn(b"avif", content[8:32])
                    else:
                        self.assertIn(suffix, signatures, "Use a browser-supported image format")
                        self.assertTrue(content.startswith(signatures[suffix]))
        self.assertNotIn("X-Amz-", (ROOT / "data/projects.json").read_text(encoding="utf-8"))

    def test_pages_and_internal_links(self):
        files = list(ROOT.glob("*.html")) + list((ROOT / "projects").glob("*.html"))
        self.assertEqual(len(files), 5 + len(generate.load_projects()))
        for file in files:
            with self.subTest(page=file.name):
                text = file.read_text(encoding="utf-8")
                self.assertTrue(text.lower().startswith("<!doctype html>"))
                self.assertNotIn("</+", text)
                doc = Document(text)
                self.assertEqual(doc.errors, [], "HTML tags must be properly closed and nested")
                self.assertEqual(len(doc.ids), len(set(doc.ids)), "Duplicate IDs")
                self.assertEqual(sum(tag == "h1" for tag, _ in doc.elements), 1)
                for tag in ("header", "main", "footer", "title"):
                    self.assertTrue(any(t == tag for t, _ in doc.elements), f"Missing {tag}")
                for name, value in (("name", "description"), ("name", "viewport"), ("property", "og:title"), ("property", "og:description")):
                    self.assertTrue(any(t == "meta" and a.get(name) == value and a.get("content") for t, a in doc.elements))
                self.assertTrue(any(t == "html" and a.get("lang") == "en" for t, a in doc.elements))
                self.assertTrue(any(t == "a" and a.get("class") == "skip-link" for t, a in doc.elements))
                nav = re.search(r'<nav class="site-nav".*?</nav>', text, re.S)[0]
                self.assertEqual([plain_text(a).replace("\xa0", " ").removesuffix(" " + chr(0x2197)).strip() for a in re.findall(r"<a[^>]*>(.*?)</a>", nav)], ["Home", "Experience", "Projects", "Gallery", "Contact"])
                nav_links = [attrs["href"].split("/")[-1] for tag, attrs in Document(nav).elements if tag == "a"]
                self.assertEqual(nav_links, ["index.html", "experience.html", "projects.html", "gallery.html", "contact.html"])
                for tag, attrs in doc.elements:
                    for reference in ("aria-labelledby", "aria-controls", "aria-describedby"):
                        for identifier in attrs.get(reference, "").split():
                            self.assertIn(identifier, doc.ids, f"Missing accessible reference: {identifier}")
                    if tag == "img":
                        self.assertIn("alt", attrs)
                        self.assertTrue(attrs["alt"] or attrs.get("aria-hidden") == "true", "Decorative images need an empty alt and aria-hidden")
                        self.assertTrue(attrs.get("width") and attrs.get("height"))
                    for key in ("href", "src"):
                        url = attrs.get(key)
                        if not url or urlsplit(url).scheme or url.startswith("//"):
                            continue
                        parts = urlsplit(url)
                        target = (file.parent / unquote(parts.path)).resolve() if parts.path else file
                        self.assertTrue(target.is_file(), f"{file.name}: missing {url}")
                        if parts.fragment and target.suffix == ".html":
                            ids = Document(target.read_text(encoding="utf-8")).ids
                            self.assertIn(unquote(parts.fragment), ids, f"Missing anchor: {url}")

    def test_sitemap(self):
        doc = ET.parse(ROOT / "sitemap.xml")
        locations = [node.text for node in doc.findall(".//{*}loc")]
        projects = generate.load_projects()
        self.assertEqual(len(locations), 5 + len(projects))
        for project in projects:
            self.assertTrue(any(url.endswith(f'/projects/{project["slug"]}.html') for url in locations))

    def test_generator_edit_add_escape_and_domain_persistence(self):
        checks = ROOT / ".checks"
        checks.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=checks) as temporary:
            fixture = Path(temporary)
            for folder in ("assets", "data", "templates"):
                shutil.copytree(ROOT / folder, fixture / folder)
            for page in ("index.html", "experience.html", "projects.html", "gallery.html", "contact.html"):
                shutil.copy2(ROOT / page, fixture / page)
            original_root = generate.ROOT
            try:
                generate.ROOT = fixture
                projects = json.loads((fixture / "data/projects.json").read_text(encoding="utf-8"))
                projects[0]["summary"] = "Updated project text from the single source"
                added = copy.deepcopy(projects[0])
                added.update(
                    slug="test-new-project", title='A <new> & "real" project',
                    summary="Summary & evidence", images=[], links=[], year="",
                    note='Independent <concept> & "draft"',
                )
                projects.append(added)
                (fixture / "data/projects.json").write_text(json.dumps(projects), encoding="utf-8")
                gallery = json.loads((fixture / "data/gallery.json").read_text(encoding="utf-8"))[:2]
                gallery[0].update(location="Toronto, Canada", date="Aug 2026")
                gallery[1]["date"] = ""
                (fixture / "data/gallery.json").write_text(json.dumps(gallery), encoding="utf-8")
                with contextlib.redirect_stdout(io.StringIO()):
                    generate.generate("https://portfolio.example/repository")
                gallery_html = (fixture / "gallery.html").read_text(encoding="utf-8")
                self.assertIn("<!-- GALLERY_COUNT_START -->2 images<!-- GALLERY_COUNT_END -->", gallery_html)
                self.assertIn("(01) Toronto, Canada Aug 2026", plain_text(gallery_html))
                self.assertEqual(gallery_html.count('class="gallery-caption-date"'), 1)
                new_page = fixture / "projects/test-new-project.html"
                text = new_page.read_text(encoding="utf-8")
                self.assertIn("A &lt;new&gt; &amp; &quot;real&quot; project", text)
                self.assertNotIn("<new>", text)
                self.assertIn("Independent &lt;concept&gt; &amp; &quot;draft&quot;", text)
                self.assertNotIn('<dt class="label">Year</dt>', text)
                self.assertIn("No public project links yet.", text)
                self.assertNotIn("TODO: Add project links.", text)
                edited = fixture / "projects" / f'{projects[0]["slug"]}.html'
                self.assertIn(projects[0]["summary"], edited.read_text(encoding="utf-8"))
                self.assertIn("https://portfolio.example/repository/projects/test-new-project.html", text)
                self.assertNotIn("TODO: Set the final domain", (fixture / "sitemap.xml").read_text(encoding="utf-8"))
                self.assertNotIn("TODO: Set your real domain", (fixture / "robots.txt").read_text(encoding="utf-8"))
                self.assertIn("test-new-project.html", (fixture / "projects.html").read_text(encoding="utf-8"))
                before = {path.relative_to(fixture): path.read_bytes() for path in fixture.rglob("*") if path.is_file()}
                home_mtime = (fixture / "index.html").stat().st_mtime_ns
                with contextlib.redirect_stdout(io.StringIO()):
                    generate.generate()
                after = {path.relative_to(fixture): path.read_bytes() for path in fixture.rglob("*") if path.is_file()}
                self.assertEqual(before, after, "Regeneration must be idempotent and preserve domain/subpath")
                self.assertEqual(home_mtime, (fixture / "index.html").stat().st_mtime_ns,
                                 "An unchanged homepage must not be rewritten")
                projects[-1]["note"] = ["not plain text"]
                (fixture / "data/projects.json").write_text(json.dumps(projects), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "note must be plain text"):
                    generate.load_projects()
                projects[-1]["note"] = ""
                graphic = projects[-1]["graphic"]
                for invalid in ("https://example.com/icon.svg", "assets/../../README.md", "assets/missing.svg"):
                    projects[-1]["graphic"] = invalid
                    (fixture / "data/projects.json").write_text(json.dumps(projects), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "graphic must be empty"):
                        generate.load_projects()
                projects[-1]["graphic"] = graphic
                projects[-1]["slug"] = "../unsafe"
                (fixture / "data/projects.json").write_text(json.dumps(projects), encoding="utf-8")
                with self.assertRaises(ValueError):
                    generate.load_projects()
            finally:
                generate.ROOT = original_root


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--browser-target")
    options, remaining = parser.parse_known_args()
    BROWSER_TARGET = options.browser_target
    unittest.main(argv=[sys.argv[0], *remaining], verbosity=2)
