"""Regenerate project pages, gallery fallback, and sitemap. Standard library only."""
import argparse
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from string import Template
from urllib.parse import urlsplit
from media import webp_info

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {
    "slug", "title", "graphic", "tags", "summary", "year", "role",
    "problem", "approach", "outcome", "links", "images",
}
TAGS = {"Product", "Coded", "Case Study"}
SOCIAL_IMAGE = "https://vglowczewski.github.io/assets/social-card.png?v=2"
SOCIAL_ALT = "Vanessa Glowczewski, Industrial Engineering student at Columbia, with grayscale laptop, camera, mail, pen, and coffee cutouts."


def escape(value):
    return html.escape(str(value), quote=True)


def load_projects():
    projects = json.loads((ROOT / "data/projects.json").read_text(encoding="utf-8"))
    if not isinstance(projects, list) or not projects:
        raise ValueError("projects.json must contain a nonempty array.")
    slugs = set()
    for project in projects:
        if not REQUIRED.issubset(project):
            raise ValueError(f"Missing fields: {REQUIRED - project.keys()}")
        slug = project["slug"]
        if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or slug in slugs:
            raise ValueError(f"Invalid or duplicate slug: {slug}")
        slugs.add(slug)
        for field in REQUIRED - {"tags", "images", "links"}:
            if not isinstance(project[field], str) or (field not in {"year", "graphic"} and not project[field].strip()):
                raise ValueError(f"{slug}: {field} must be a string; only year and graphic may be empty.")
        if project["graphic"]:
            raise ValueError(f"{slug}: graphic must be empty; cards no longer use corner artwork.")
        if not isinstance(project.get("note", ""), str):
            raise ValueError(f"{slug}: note must be plain text.")
        if not project["tags"] or not set(project["tags"]).issubset(TAGS):
            raise ValueError(f"{slug}: use only {sorted(TAGS)} for tags.")
        if not isinstance(project["links"], list) or not isinstance(project["images"], list):
            raise ValueError(f"{slug}: links and images must be arrays.")
        for link in project["links"]:
            if not link.get("label") or not isinstance(link.get("url"), str):
                raise ValueError(f"{slug}: links need a label and URL (or empty URL).")
            url = link["url"]
            if url and (urlsplit(url).scheme != "https" or not urlsplit(url).netloc):
                raise ValueError(f"{slug}: project links must be full HTTPS URLs.")
        for image in project["images"]:
            src = image.get("src", "")
            local_path = (ROOT / src).resolve()
            if not src.startswith("assets/") or not local_path.is_relative_to(ROOT / "assets") or not local_path.is_file():
                raise ValueError(f"{slug}: image must exist inside assets/: {src}")
            if not image.get("alt") or not all(isinstance(image.get(key), int) and image[key] > 0 for key in ("width", "height")):
                raise ValueError(f"{slug}: images need alt text and positive integer dimensions.")
    return projects


def valid_focus(value):
    if not isinstance(value, str):
        return False
    tokens = value.split()
    return 1 <= len(tokens) <= 4 and all(
        token in {"center", "left", "right", "top", "bottom"}
        or bool(re.fullmatch(r"(?:\d{1,3}(?:\.\d+)?|\.\d+)%", token)) and 0 <= float(token[:-1]) <= 100
        for token in tokens
    )


def load_gallery():
    entries = json.loads((ROOT / "data/gallery.json").read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        raise ValueError("gallery.json must contain an array.")
    files = set()
    for entry in entries:
        file = entry.get("file", "")
        if not isinstance(file, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*\.webp", file) or file in files:
            raise ValueError("Gallery files must be unique local WebP filenames.")
        files.add(file)
        if {"caption", "title", "description"}.intersection(entry):
            raise ValueError(f"{file}: use location and date for the gallery caption.")
        for field in ("category", "location", "alt"):
            if not isinstance(entry.get(field), str) or not entry[field].strip():
                raise ValueError(f"{file}: gallery {field} must be nonempty text.")
        if not isinstance(entry.get("date"), str):
            raise ValueError(f"{file}: gallery date must be text or an empty string.")
        if not re.fullmatch(r"[a-z][a-z0-9-]*", entry["category"]):
            raise ValueError(f"{file}: invalid category.")
        if not valid_focus(entry.get("focus")):
            raise ValueError(f"{file}: invalid focus position.")
        for suffix, width_key, height_key in (("", "width", "height"), ("-full", "full_width", "full_height")):
            path = ROOT / "assets/images/gallery" / (Path(file).stem + suffix + ".webp")
            if not path.is_file():
                raise ValueError(f"{file}: missing gallery image {path.name}.")
            for key in (width_key, height_key):
                if not isinstance(entry.get(key), int) or isinstance(entry[key], bool) or entry[key] <= 0:
                    raise ValueError(f"{file}: {key} must be a positive integer.")
            info = webp_info(path, metadata_free=True)
            if (info["width"], info["height"]) != (entry[width_key], entry[height_key]):
                raise ValueError(f"{file}: dimensions do not match {path.name}.")
    return entries


def gallery_figure(entry, number):
    file = escape(entry["file"])
    full = escape(Path(entry["file"]).stem + "-full.webp")
    date = entry["date"].strip()
    date_caption = f' <span class="gallery-caption-date">{escape(date)}</span>' if date else ""
    return (
        f'<figure class="gallery-card" data-category="{escape(entry["category"])}">'
        f'<a class="gallery-photo" href="assets/images/gallery/{full}">'
        f'<img src="assets/images/gallery/{file}" alt="{escape(entry["alt"])}" '
        f'width="{entry["width"]}" height="{entry["height"]}" loading="lazy" decoding="async" '
        f'style="object-position: {escape(entry["focus"])}; aspect-ratio: {entry["width"]} / {entry["height"]}"></a>'
        f'<figcaption class="gallery-caption"><span class="gallery-caption-number">({number:02d})</span> '
        f'<span class="gallery-caption-location">{escape(entry["location"])}</span>{date_caption}</figcaption></figure>'
    )


def figure(image, eager=False):
    loading = "eager" if eager else "lazy"
    return (
        '<figure class="case-figure">'
        f'<img src="../{escape(image["src"])}" alt="{escape(image["alt"])}" '
        f'width="{image["width"]}" height="{image["height"]}" loading="{loading}" decoding="async">'
        f'<figcaption>{escape(image.get("caption", ""))}</figcaption></figure>'
    )


def favicon_links(prefix=""):
    icons = [
        ("icon", "favicon.ico", "image/x-icon", "16x16 32x32 48x48"),
        ("icon", "favicon-32.png", "image/png", "32x32"),
        ("apple-touch-icon", "apple-touch-icon.png", "image/png", "180x180"),
        ("icon", "icon-192.png", "image/png", "192x192"),
        ("icon", "icon-512.png", "image/png", "512x512"),
    ]
    return "\n  ".join(
        f'<link rel="{rel}" href="{prefix}assets/{name}?v=2" type="{kind}" sizes="{sizes}">'
        for rel, name, kind, sizes in icons
    )


def site_meta(site_url, path, include_preview=True):
    metadata = []
    if site_url:
        url = escape(f"{site_url}/{path}")
        metadata.extend((
            f'<link rel="canonical" href="{url}">',
            f'<meta property="og:url" content="{url}">',
        ))
    if include_preview:
        metadata.extend((
            f'<meta property="og:image" content="{escape(SOCIAL_IMAGE)}">',
            '<meta property="og:image:width" content="1200">',
            '<meta property="og:image:height" content="630">',
            f'<meta property="og:image:alt" content="{escape(SOCIAL_ALT)}">',
            f'<meta name="twitter:image" content="{escape(SOCIAL_IMAGE)}">',
            f'<meta name="twitter:image:alt" content="{escape(SOCIAL_ALT)}">',
            '<meta name="twitter:card" content="summary_large_image">',
        ))
    return "\n  ".join(metadata)


def load_quotes():
    quotes = json.loads((ROOT / "data/quotes.json").read_text(encoding="utf-8"))
    if not isinstance(quotes, list) or len(quotes) != 4:
        raise ValueError("quotes.json must contain exactly four quotes.")
    if any(not isinstance(quote, dict) or set(quote) != {"text", "author", "work"}
           or any(not isinstance(value, str) or not value.strip() for value in quote.values())
           for quote in quotes):
        raise ValueError("Each quote needs text, author, and work.")
    return quotes


def update_home_content(quotes):
    path = ROOT / "index.html"
    content = path.read_text(encoding="utf-8")
    quote = quotes[0]
    fallback = (
        '<blockquote class="literature-quote" data-literature-quote>'
        f'<p data-quote-text>{escape(quote["text"])}</p><cite>'
        f'<span data-quote-author>{escape(quote["author"])}</span>, '
        f'<span data-quote-work>{escape(quote["work"])}</span></cite></blockquote>'
    )
    content, count = re.subn(
        r"<!-- QUOTE_FALLBACK_START -->.*?<!-- QUOTE_FALLBACK_END -->",
        lambda _: f"<!-- QUOTE_FALLBACK_START -->{fallback}<!-- QUOTE_FALLBACK_END -->",
        content, flags=re.S,
    )
    if count != 1:
        raise ValueError("index.html must contain one QUOTE_FALLBACK marker.")
    if content != path.read_text(encoding="utf-8"):
        path.write_text(content, encoding="utf-8", newline="\n")

def update_receipt_total():
    class ItemCounter(HTMLParser):
        count = 0

        def handle_starttag(self, tag, attrs):
            if tag == "li" and "data-receipt-item" in dict(attrs):
                self.count += 1

    path = ROOT / "experience.html"
    content = path.read_text(encoding="utf-8")
    counter = ItemCounter()
    counter.feed(content)
    if not counter.count:
        raise ValueError("The experience receipt must contain line items.")
    content, count = re.subn(
        r"<!-- RECEIPT_TOTAL_START -->.*?<!-- RECEIPT_TOTAL_END -->",
        f"<!-- RECEIPT_TOTAL_START -->{counter.count}<!-- RECEIPT_TOTAL_END -->",
        content, flags=re.S,
    )
    if count != 1:
        raise ValueError("experience.html must contain one generated receipt-total marker.")
    path.write_text(content, encoding="utf-8", newline="\n")


def generate(site_url=None):
    projects = load_projects()
    gallery = load_gallery()
    quotes = load_quotes()
    update_home_content(quotes)
    update_receipt_total()
    # Preserve the deployment URL on subsequent plain runs.
    if not site_url and (ROOT / "sitemap.xml").exists():
        match = re.search(r"<loc>(https://[^<]+?)/index\.html</loc>", (ROOT / "sitemap.xml").read_text(encoding="utf-8"))
        if match and match[1] != "https://example.com":
            site_url = html.unescape(match[1])
    template = Template((ROOT / "templates/project.html").read_text(encoding="utf-8"))
    output = ROOT / "projects"
    output.mkdir(exist_ok=True)
    for number, project in enumerate(projects, start=1):
        values = {key: escape(project[key]) for key in REQUIRED - {"tags", "links", "images"}}
        images = project["images"]
        links = []
        for link in project["links"]:
            if link["url"]:
                links.append(f'<li><a class="text-link" href="{escape(link["url"])}">{escape(link["label"])} <svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true" focusable="false"><path d="M7 17 17 7M7 7h10v10"/></svg></a></li>')
            else:
                links.append(f'<li class="note">{escape(link.get("todo", "TODO: Add " + link["label"] + " URL."))}</li>')
        values.update(
            number=f"{number:02d}",
            tags="".join(f'<span class="tag">{escape(tag)}</span>' for tag in project["tags"]),
            hero_image=figure(images[0], eager=True) if images else "",
            extra_images=('<div class="case-gallery">\n' + "\n".join(figure(image) for image in images[1:]) + "\n</div>") if len(images) > 1 else "",
            links="\n".join(links) or '<li>No public project links yet.</li>',
            year_fact=f'<div><dt class="label">Year</dt><dd>{escape(project["year"])}</dd></div>' if project["year"].strip() else "",
            project_note=f'<p class="note">{escape(project["note"])}</p>' if project.get("note") else "",
            site_meta=site_meta(site_url, f'projects/{project["slug"]}.html'),
            favicon_links=favicon_links("../"),
        )
        rendered = "\n".join(line.rstrip() for line in template.substitute(values).splitlines()) + "\n"
        (output / f'{project["slug"]}.html').write_text(rendered, encoding="utf-8", newline="\n")

    # Keep the no-JavaScript index in sync with the same source of truth.
    index_path = ROOT / "projects.html"
    index = index_path.read_text(encoding="utf-8")
    entries = "\n".join(f'              <li><a href="projects/{p["slug"]}.html">{escape(p["title"])}</a></li>' for p in projects)
    replacement = f"<!-- PROJECT_INDEX_START -->\n            <ul>\n{entries}\n            </ul>\n            <!-- PROJECT_INDEX_END -->"
    index, count = re.subn(r"<!-- PROJECT_INDEX_START -->.*?<!-- PROJECT_INDEX_END -->", lambda _: replacement, index, flags=re.S)
    if count != 1:
        raise ValueError("projects.html must contain exactly one generated project-index marker.")
    index_path.write_text(index, encoding="utf-8", newline="\n")
    gallery_path = ROOT / "gallery.html"
    content = gallery_path.read_text(encoding="utf-8")
    fallback = "<!-- GALLERY_INDEX_START -->\n        " + "\n        ".join(gallery_figure(entry, number) for number, entry in enumerate(gallery, start=1)) + "\n        <!-- GALLERY_INDEX_END -->"
    content, count = re.subn(r"<!-- GALLERY_INDEX_START -->.*?<!-- GALLERY_INDEX_END -->", lambda _: fallback, content, flags=re.S)
    if count != 1:
        raise ValueError("gallery.html must contain exactly one generated gallery-index marker.")
    image_count = f'{len(gallery)} image{"" if len(gallery) == 1 else "s"}'
    content, count = re.subn(
        r"<!-- GALLERY_COUNT_START -->.*?<!-- GALLERY_COUNT_END -->",
        lambda _: f"<!-- GALLERY_COUNT_START -->{image_count}<!-- GALLERY_COUNT_END -->",
        content, flags=re.S,
    )
    if count != 1:
        raise ValueError("gallery.html must contain exactly one generated gallery-count marker.")
    gallery_path.write_text(content, encoding="utf-8", newline="\n")

    base = site_url or "https://example.com"
    pages = ["index.html", "experience.html", "projects.html", "gallery.html", "contact.html"]
    paths = pages + [f'projects/{p["slug"]}.html' for p in projects]
    urls = "\n".join(f"  <url><loc>{escape(base + '/' + path)}</loc></url>" for path in paths)
    sitemap_comment = "Generated by tools/generate.py." if site_url else "TODO: Set the final domain with tools/generate.py before publishing."
    robots_comment = "Generated by tools/generate.py" if site_url else "TODO: Set your real domain with tools/generate.py --site-url"
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<!-- {sitemap_comment} -->\n'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>\n',
        encoding="utf-8", newline="\n",
    )
    (ROOT / "robots.txt").write_text(
        "User-agent: *\nAllow: /\nDisallow: /templates/\nDisallow: /tools/\n\n"
        f"# {robots_comment}\nSitemap: {base}/sitemap.xml\n",
        encoding="utf-8", newline="\n",
    )
    if site_url:
        for page in pages:
            path = ROOT / page
            content = path.read_text(encoding="utf-8")
            marker = f"<!-- SITE_META_START -->\n  {site_meta(site_url, page)}\n  <!-- SITE_META_END -->"
            if "<!-- SITE_META_START -->" in content:
                content = re.sub(r"<!-- SITE_META_START -->.*?<!-- SITE_META_END -->", lambda _: marker, content, flags=re.S)
            else:
                content = content.replace("</head>", "  " + marker + "\n</head>", 1)
            if content != path.read_text(encoding="utf-8"):
                path.write_text(content, encoding="utf-8", newline="\n")
    print(f"Generated {len(projects)} project pages, project index, {len(gallery)} gallery photos, sitemap.xml, and robots.txt.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site-url", help="Your full HTTPS site URL, including a GitHub Pages subdirectory if needed.")
    args = parser.parse_args()
    if args.site_url:
        args.site_url = args.site_url.rstrip("/")
        parsed = urlsplit(args.site_url)
        if parsed.scheme != "https" or not parsed.netloc or parsed.query or parsed.fragment or parsed.username or parsed.password:
            parser.error("--site-url must be a public HTTPS URL without credentials, query, or fragment.")
    generate(args.site_url)
