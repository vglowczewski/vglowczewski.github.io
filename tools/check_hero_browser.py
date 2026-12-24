"""Optional rendered hero checks in an explicitly selected local preview tab."""
import argparse
import json

from browser_cdp import Browser


LAYOUT = r"""
(async () => {
  const results = [];
  for (const width of [1440, 1024, 768, 640, 390, 320]) {
    const frame = document.createElement('iframe');
    frame.style.cssText = `position:fixed;left:0;top:0;width:${width}px;height:1200px;border:0;opacity:0;pointer-events:none`;
    const loaded = new Promise((resolve, reject) => {
      frame.onload = resolve;
      frame.onerror = reject;
    });
    frame.src = '/index.html';
    document.body.append(frame);
    try {
      await loaded;
      const d = frame.contentDocument, w = frame.contentWindow;
      d.getAnimations().forEach(a => {
        if (a.effect.getTiming().iterations !== Infinity) a.finish();
      });
      const reduced = w.matchMedia('(prefers-reduced-motion: reduce)').matches;
      for (const theme of ['light', 'dark']) {
        d.documentElement.dataset.theme = theme;
        const failures = [];
        const title = d.querySelector('#hero-title');
        const copyBox = d.querySelector('.hero-copy').getBoundingClientRect();
        if (title.textContent.trim().replace(/\s+/g,' ') !== 'Vanessa Glowczewski')
          failures.push('h1 source text changed');
        if (title.getAttribute('aria-label') !== 'Vanessa Glowczewski')
          failures.push('accessible name changed');
        const lines = [...d.querySelectorAll('.hero-name-line')];
        if (lines.length !== 2) failures.push('name is not two lines');
        lines.forEach(line => {
          const box = line.getBoundingClientRect(), style = w.getComputedStyle(line);
          if (box.left < copyBox.left-1 || box.right > copyBox.right+1)
            failures.push('name overflows its column');
          if (reduced && style.transform !== 'none') failures.push('reduced-motion name not finished');
          if (!reduced && style.animationIterationCount !== '1') failures.push('name entrance repeats');
        });
        if (d.documentElement.scrollWidth > width) failures.push('page overflows');
        const font = w.getComputedStyle(title);
        if (font.fontWeight !== '600' || font.textTransform !== 'uppercase')
          failures.push('incorrect name typography');
        const header = w.getComputedStyle(d.querySelector('#about-title'));
        if (font.fontFamily !== header.fontFamily || !font.fontFamily.includes('Georgia'))
          failures.push('name does not use shared serif font');
        const expectedText = theme === 'dark' ? 'rgb(242, 238, 230)' : 'rgb(11, 11, 11)';
        if (font.color !== expectedText) failures.push('incorrect theme name color');
        results.push({width, theme, reduced, no_js:!!frame.sandbox.length, failures});
      }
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
