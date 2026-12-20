# vglowczewski.github.io

Personal website and portfolio. Live at https://vglowczewski.github.io

Plain HTML, CSS, and vanilla JS. No frameworks, just a small Python generator for project pages, the static gallery, and the Experience receipt total.

## Layout

```
index.html, experience.html,
projects.html, gallery.html,
contact.html          Pages
data/projects.json    Project content
data/gallery.json     Gallery photos, locations, focal points
css/, js/             Styles and scripts
assets/               Images and textures
tools/                Generators, checks, image scripts
```

## Running locally

```powershell
cd C:\code\personal-website
py -m http.server 8000 --bind 127.0.0.1
```

Then open http://localhost:8000. Keep the terminal open while viewing, and press `Ctrl+C` to stop the server. After editing, refresh with `Ctrl+F5` if the old styling is cached.

## Editing content

Project pages are generated from `data/projects.json`. After changing that file or the case-study template, regenerate and check:

```bash
python tools/generate.py
python tools/check.py
```

`check.py` validates content and navigation, image metadata, and the generated pages. It also fails on emoji or other pictographic characters and on any color outside the site palette (including inside SVGs).

Contact links are defined in the `CONTACT` object in `js/site.js`. The HTML fallback links need to be updated to match.

Experience items live in `experience.html`. Keep `data-receipt-item` on each role or education item, then regenerate to update TOTAL. The generated total works without JavaScript.

## Gallery

Originals go in `tools/source/gallery/` (git-ignored). Then:

```bash
python tools/make_gallery.py --source tools/source/gallery/travel --location "Oxford"
python tools/generate.py
```

Import new photos one location at a time, pointing `--source` at their folder and setting `--location` to the location shown below them. The script strips all image metadata, adds new photos to `data/gallery.json`, and keeps any entries you've edited by hand. Captions render only the `location` field; descriptive `alt` text is retained for accessibility. An import without `--location` can refresh existing photos but will reject new ones rather than guess a location from a filename. If a source photo has been removed, it reports it but doesn't delete the entry. Filenames in `tools/gallery-exclusions.json` are skipped on import, so deliberately removed photos don't come back.

To make the gallery black and white, change `--gallery-grayscale` from `0` to `1` in `css/styles.css`.

The camera entrance appears once per tab session, tracked by the `gallery-intro-seen` session-storage key. Photos develop into color as they enter the viewport. Reduced-motion, blocked storage, and script failures show the normal gallery directly. To preview the entrance again, remove only that key in browser developer tools, or start a new tab session.

## Image tools

`process_objects.py` (hero cutouts) and `make_gallery.py` need Pillow and NumPy. Install them in a virtual environment at `tools/.venv/` (git-ignored). The site itself and `generate.py` don't depend on either.

## Social preview

`tools/social-preview.html` is the source for the 1200×630 share card. `tools/render_social.py` renders it with the browser you point to with the `AGENT_BROWSER_CDP` environment variable. It also updates the sans-serif favicon, which uses a system fallback without an external font request. If the screenshot fails, it falls back to a canvas render and says so in the output.

## Notes

- Font: Inter with upright semibold headings; only the Experience receipt uses a system monospace font.
- The desktop hero cutouts can be dragged, or moved with arrow keys while focused (Shift for larger steps, Home/Escape to reset). They are hidden below 1000px. Settling transitions respect `prefers-reduced-motion`.
- The page and footer share `#FAF9F6`; pure white is reserved for the gallery entrance, shutter flash, and developing photo backgrounds.
- `tools/design-review.html` is a local-only type and artwork sheet (git-ignored). View it at `/tools/design-review.html` on the preview server.

## License

Content and images © Vanessa Glowczewski. All rights reserved.