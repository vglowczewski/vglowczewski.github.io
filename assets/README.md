# Your assets

- The supplied resume is reference material only. It is intentionally not hosted or downloadable; do not add it to this public directory.
- Your supplied portrait is saved as **`images/vanessa-glowczewski.jpg`**, a 640×640 optimized JPEG (about 40 KB) with metadata removed. Its source and alt text are in `index.html`.
- The public case-study screenshots are saved locally as optimized WebP files for SnackSpot, Beli, ClassPass, and Restaurant alternatives. Their dimensions, alt text, and captions live in `data/projects.json`.
- `images/restaurant-alternatives-results.webp` is the optimized 1146×641 screenshot (87,678 bytes). The supplied source PNG is preserved; the old restaurant illustration has been removed.
- Grayscale, transparent object cutouts live in `images/objects/`; their offline processor lives in `tools/`.
- Gallery thumbnails and full versions live in `images/gallery/`. Their captions, alt text, dimensions, and focus positions are in `data/gallery.json`. Originals are never published; all output metadata is stripped.
- `textures/` contains the subtle monochrome grain and slim film-strip divider.
- Add only public, non-confidential project images. Update `data/projects.json` with dimensions and alt text, then regenerate project pages.
- Keep project screenshots current using optimized WebP/AVIF files; update dimensions and alt text in `data/projects.json`, then regenerate.
- `social-card.png` is the shared 1200×630 social preview, linked with `?v=2` on every page.
- `tools/social-preview.html` is the 1200×630 social-preview composition source.
- `favicon.ico` (16/32/48px), `favicon-32.png`, `apple-touch-icon.png` (180px), `icon-192.png`, and `icon-512.png` contain the simplified coffee cup and saucer on an off-white rounded tile. Regenerate with `tools/make_favicons.py`; the header wordmark is unchanged.

Never put private information or credentials in this publicly served directory.
