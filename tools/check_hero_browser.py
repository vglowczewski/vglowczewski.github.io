"""Optional rendered hero checks in an explicitly selected local preview tab."""
import argparse
import json

from browser_cdp import Browser


LAYOUT = r"""
(async () => {
  const results = [];
  for (const [width, height] of [[1280,720], [1440,900], [1024,768], [768,1024], [390,844], [320,568], [1280,600]]) {
    const frame = document.createElement('iframe');
    frame.style.cssText = `position:fixed;left:0;top:0;width:${width}px;height:${height}px;border:0;opacity:0;pointer-events:none`;
    const loaded = new Promise((resolve, reject) => {
      frame.onload = resolve;
      frame.onerror = reject;
    });
    frame.src = '/index.html';
    document.body.append(frame);
    try {
      await loaded;
      const d = frame.contentDocument, w = frame.contentWindow;
      await Promise.race([d.fonts.ready, new Promise(resolve => setTimeout(resolve,1500))]);
      const reduced = w.matchMedia('(prefers-reduced-motion: reduce)').matches;
      const failures = [], noJS = !!frame.sandbox.length;
      const check = (ok, message) => { if (!ok) failures.push(message); };
      const title = d.querySelector('#hero-title'), hero = d.querySelector('.hero');
      const area = hero.getBoundingClientRect(), copy = d.querySelector('.hero-copy').getBoundingClientRect();
      const overlaps = (a,b,tolerance=0) => Math.min(a.right,b.right)-Math.max(a.left,b.left)>tolerance &&
        Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>tolerance;
      check(title.textContent.trim() === 'Vanessa', 'h1 source text changed');
      check(d.documentElement.scrollWidth <= width, 'page overflows');
      const font = w.getComputedStyle(title);
      check(font.fontWeight === '800' && font.textTransform === 'uppercase', 'incorrect name typography');
      check(font.fontFamily.includes('Inter') && font.color === 'rgb(17, 17, 17)', 'incorrect name font/color');
      check(Math.abs(copy.left + copy.width/2 - area.width/2) < 1, 'text not horizontally centered');
      check(Math.abs(copy.top + copy.height/2 - area.top - area.height*.46) < 1, 'text not vertically centered');
      const nodes = [...d.querySelectorAll('.hero-object')], parts = [];
      check(nodes.length === (noJS ? 0 : 12), 'incorrect object count');
      check(hero.getAnimations({subtree:true}).length === 0, 'hero animation');
      nodes.forEach(node => {
        const image = node.matches('img') ? node : node.querySelector('img');
        const label = node.querySelector('.hero-object-label');
        const rectangles = [image.getBoundingClientRect()];
        check(image.complete && image.naturalWidth > 0 && !node.hidden, 'image missing or hidden');
        check(image.clientWidth <= image.naturalWidth, 'image upscaled');
        if (label) {
          rectangles.push(label.getBoundingClientRect());
          check(w.getComputedStyle(node).transform === 'none', 'link/label rotated');
          check(label.getBoundingClientRect().top >= rectangles[0].bottom-1, 'label overlaps rotated image');
        } else {
          check(node.alt === '' && node.getAttribute('aria-hidden') === 'true' &&
            w.getComputedStyle(node).pointerEvents === 'none', 'decoration is interactive');
        }
        rectangles.forEach(rect => {
          check(rect.left >= area.left-.5 && rect.right <= area.right+.5 &&
            rect.top >= area.top-.5 && rect.bottom <= area.bottom+.5, `${node.dataset.heroFile}: outside hero`);
          check(!overlaps(rect,copy,.5), `${node.dataset.heroFile}: covers text block`);
        });
        parts.push({file:node.dataset.heroFile,rectangles});
      });
      for (let i=0;i<parts.length;i++) {
        for (let j=i+1;j<parts.length;j++) {
          check(!parts[i].rectangles.some(a => parts[j].rectangles.some(b => overlaps(a,b,3))),
            `${parts[i].file}/${parts[j].file}: objects overlap`);
        }
      }
      results.push({width,height,reduced,no_js:noJS,objects:nodes.length,failures});
    } finally { frame.remove(); }
  }
  return results;
})()
"""


def run_checks(target):
    browser = Browser()
    try:
        browser.session = browser.call("Target.attachToTarget", {"targetId": target, "flatten": True}, browser=True)["sessionId"]
        if not browser.evaluate("location.origin === 'http://127.0.0.1:8000'"):
            raise RuntimeError("Select the owned local preview tab at http://127.0.0.1:8000.")
        results = []
        try:
            for reduced in (False, True):
                browser.call("Emulation.setEmulatedMedia", {
                    "features": [{"name": "prefers-reduced-motion", "value": "reduce" if reduced else "no-preference"}]
                })
                results.extend(browser.evaluate(LAYOUT))
                no_js = LAYOUT.replace("frame.src =", "frame.sandbox = 'allow-same-origin';\n    frame.src =")
                results.extend(browser.evaluate(no_js))
        finally:
            browser.call("Emulation.setEmulatedMedia", {"features": []})
        return results
    finally:
        browser.socket.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, help="Owned local preview tab target ID")
    report = run_checks(parser.parse_args().target)
    print(json.dumps(report, indent=2))
    assert all(not item["failures"] for item in report), "Rendered hero checks failed"
    print("Rendered hero checks passed.")
