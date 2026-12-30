# vglowczewski.github.io

Personal website and portfolio. Live at https://vglowczewski.github.io

Plain HTML, CSS, and vanilla JS. No frameworks, just a small Python generator for project pages, the static gallery, the home travel strip and quote fallback, and the Experience receipt total.

## Layout

```
index.html, experience.html,
projects.html, gallery.html,
contact.html          Pages
data/projects.json    Project content
data/gallery.json     Gallery photos, locations, focal points
data/quotes.json      Four Literature quotes, chosen randomly on load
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

`check.py` validates content and navigation, image metadata, generated content, theme contrast, and interaction safeguards. It also fails on emoji-presentation characters, variation selectors, text UI icons (including escaped forms), and colors outside the site palette (including SVGs). Normal copy punctuation and copyright text remain valid.

For optional rendered hero and theme checks, open the local preview in Factory's browser, find its target ID with `agent-browser tab list --json`, then run `py tools/check.py --browser-target TARGET_ID`. This checks responsive hero geometry, typing, dragging, reduced motion, site colors, saved preferences, blocked storage, and keyboard theme controls.

Contact links are defined in the `CONTACT` object in `js/site.js`. The HTML fallback links need to be updated to match.

Experience items live in `experience.html`. Keep `data-receipt-item` on each role or education item, then regenerate to update TOTAL. The generated total works without JavaScript.

Edit `data/quotes.json` to change the four Literature quotes. Regenerate to update the no-JavaScript fallback, which is always the first quote. The travel strip is generated from gallery entries in the `travel` category.

## Gallery

Originals go in `tools/source/gallery/` (git-ignored). Then:

```bash
python tools/make_gallery.py --source tools/source/gallery/travel --location "Oxford"
python tools/generate.py
```

Import new photos one location at a time, pointing `--source` at their folder and setting `--location` to the location shown below them. The script strips all image metadata, adds new photos to `data/gallery.json`, and keeps any entries you've edited by hand. Captions render only the `location` field; descriptive `alt` text is retained for accessibility. An import without `--location` can refresh existing photos but will reject new ones rather than guess a location from a filename. If a source photo has been removed, it reports it but doesn't delete the entry. Filenames in `tools/gallery-exclusions.json` are skipped on import, so deliberately removed photos don't come back.

Gallery photos render in full color without CSS color filters.

The camera entrance appears once per tab session, tracked by the `gallery-intro-seen` session-storage key. Photos develop into color as they enter the viewport. Reduced-motion, blocked storage, and script failures show the normal gallery directly. To preview the entrance again, remove only that key in browser developer tools, or start a new tab session.

Click a photo to open its enlarged lightbox. Use the SVG controls, arrow keys, or a horizontal swipe to navigate. Escape or clicking outside closes it and restores focus. Without JavaScript, the photo links still open their image files.

## Image tools

`process_objects.py` (hero cutouts) and `make_gallery.py` need Pillow and NumPy. Install them in a virtual environment at `tools/.venv/` (git-ignored). The site itself and `generate.py` don't depend on either.

Object originals are found in `tools/source/objects/` first, then in `assets/images/objects/` as PNG/JPEG fallbacks. Originals are never overwritten. Process selected objects, preserving the other geometry records, with:

```powershell
tools\.venv\Scripts\python.exe tools/process_objects.py --names mail pen --stamp-ink
```

The optional stamp mask preserves the processed stamp's texture and transparency so CSS can tint it with the theme accent.

## Social preview

`tools/social-preview.html` is the source for `assets/social-card.png`, the 1200×630 share card. Run `tools/.venv/Scripts/python.exe tools/render_social.py`. It uses headless Chromium when permitted and available, otherwise Pillow with local Georgia and Inter TTF files. The Pillow defaults are Windows Georgia Bold and `tools/source/fonts/Inter.ttf` (ignored); use `--georgia-font` and `--inter-font` for other local paths. Fonts are rendered into the image, not deployed as new site dependencies.

Run `tools/.venv/Scripts/python.exe tools/make_favicons.py` to regenerate the coffee cup icon set. The cup was inspected at 16px; `--plain` selects the small-size fallback. The generated head tags use `?v=2` for both icons and the social card. The site header keeps its `vg` wordmark.

## Notes

- Typography: Georgia headings (including the uppercase hero name), Inter body and labels, and Courier Prime only inside the Experience receipt.
- The hero is visible on mobile and desktop. Labeled objects link to Projects, Gallery, Experience, and Contact; coffee is decorative. Dragging suppresses navigation, while a normal click follows the link. Focused links support arrow keys, Shift for larger steps, and Home/Escape to reset.
- Light (`#FFFFFF` and `#111111`) is the default regardless of OS settings. The moon in the always-dark, home-only band above the footer toggles the site theme and saves it under `portfolio-theme`. Each page applies the saved choice inline before styles load. Blocked storage still permits toggling the current page. The Experience receipt remains light paper in both themes.
- The travel film loops slowly, pauses on hover/focus, supports mouse dragging and native touch scrolling, and links to the gallery. Reduced motion makes it a static horizontal strip. Name reveals, cutout tossing, steam, scroll reveals, stars, receipt printing, gallery development, and the moon orbit also respect reduced motion.
- `tools/design-review.html` is a local-only type and artwork sheet (git-ignored). View it at `/tools/design-review.html` on the preview server.

## License

Content and images © Vanessa Glowczewski. All rights reserved.