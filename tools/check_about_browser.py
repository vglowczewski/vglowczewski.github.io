"""Rendered About checks, using an explicitly owned local preview tab."""
import argparse
import json

from browser_cdp import Browser


LAYOUT = r"""
(async () => {
  const results = [];
  for (const [width, height] of [[1440,900],[1024,768],[768,900],[767,900],[390,844],[320,740]]) {
    const frame = document.createElement('iframe');
    frame.style.cssText = `position:fixed;left:0;top:0;width:${width}px;height:${height}px;border:0;opacity:0;pointer-events:none`;
    const loaded = new Promise((resolve, reject) => { frame.onload = resolve; frame.onerror = reject; });
    frame.src = '/index.html';
    document.body.append(frame);
    try {
      await loaded;
      const d = frame.contentDocument, w = frame.contentWindow;
      const noJS = !!frame.sandbox.length;
      const reduced = w.matchMedia('(prefers-reduced-motion: reduce)').matches;
      if (!noJS) await w.AboutScene.init({manual:true});
      d.getAnimations().forEach(a => { if (a.effect.getTiming().iterations !== Infinity) a.finish(); });
      const stage = d.querySelector('.scene-stage');
      const skier = d.querySelector('.scene-skier'), hill = d.querySelector('.scene-hill');
      const glove = d.querySelector('.scene-glove'), king = d.querySelector('.scene-king');
      const gloveShadow = d.querySelector('.scene-glove-shadow');
      const title = d.querySelector('.scene-pronunciation-title');
      const board = d.querySelector('.scene-checker');
      const style = el => w.getComputedStyle(el);
      const box = el => el.getBoundingClientRect();
      const tileCenter = index => {
        const css = style(board), tile = board.children[index];
        const [ox,oy] = css.transformOrigin.split(' ').map(parseFloat);
        const tracks = css.gridTemplateColumns.split(' ').map(parseFloat);
        const x = board.clientLeft + tracks.slice(0,index).reduce((a,b)=>a+b,0) + tracks[index]/2;
        const y = board.clientTop + parseFloat(style(tile).height)/2;
        const point = new w.DOMPoint(x-ox,y-oy).matrixTransform(new w.DOMMatrix(css.transform));
        return {x:point.x/point.w+ox+parseFloat(css.left), y:point.y/point.w+oy+parseFloat(css.top)};
      };
      const words = [...d.querySelectorAll('[data-scene-word]')];
      const mask = new w.Image();
      const maskURL = style(hill).maskImage.match(/^url\(["']?(.*?)["']?\)$/);
      if (!maskURL) throw new Error('Hill edge mask is missing.');
      await new Promise((resolve,reject) => {
        mask.onload=resolve; mask.onerror=reject; mask.src=maskURL[1];
      });
      const edge = d.createElement('canvas');
      edge.width=mask.naturalWidth; edge.height=1;
      const edgeContext=edge.getContext('2d',{willReadFrequently:true});
      edgeContext.drawImage(mask,0,0,edge.width,1);
      const maskPixels=edgeContext.getImageData(0,0,edge.width,1).data;
      const alphaAt = x => maskPixels[Math.floor(x*(edge.width-1))*4+3];
      // The alpha at the image's lowest heel is an independent contact anchor.
      const heel = d.createElement('canvas');
      heel.width=glove.naturalWidth; heel.height=glove.naturalHeight;
      const heelContext=heel.getContext('2d',{willReadFrequently:true});
      heelContext.drawImage(glove,0,0);
      const heelRows=Math.ceil(heel.height*.02);
      const heelPixels=heelContext.getImageData(0,heel.height-heelRows,heel.width,heelRows).data;
      let heelX=0, heelCount=0;
      for(let i=3;i<heelPixels.length;i+=4) if(heelPixels[i]>128) {
        heelX+=(Math.floor(i/4)%heel.width)/heel.width; heelCount++;
      }
      const heelAnchor=heelX/heelCount;
      const bounds = failures => {
        const outer = box(stage);
        for (const el of stage.querySelectorAll('*')) {
          const b = box(el);
          if (b.left < outer.left-.5 || b.top < outer.top-.5 || b.right > outer.right+.5 || b.bottom > outer.bottom+.5) {
            const message = `out of stage: ${el.className || el.tagName}`;
            if (!failures.includes(message)) failures.push(message);
          }
        }
        if (d.documentElement.scrollWidth > width) failures.push('page overflows');
      };
      // Rasterize the actual DOM transforms and source alpha, independent of
      // the animator's crest math. Ignore skier opacity to prove real hill cover.
      const uncovered = () => {
        const canvas = d.createElement('canvas'), scale = 2;
        canvas.width = Math.ceil(stage.clientWidth * scale);
        canvas.height = Math.ceil(stage.clientHeight * scale);
        const ctx = canvas.getContext('2d', {willReadFrequently:true});
        ctx.scale(scale, scale);
        const draw = (image, target=ctx, owner=image) => {
          const css = style(owner);
          const [ox, oy] = css.transformOrigin.split(' ').map(parseFloat);
          const m = new w.DOMMatrix(css.transform);
          target.save();
          target.translate(ox, oy);
          target.transform(m.a, m.b, m.c, m.d, m.e, m.f);
          target.translate(-ox, -oy);
          target.drawImage(image, 0, 0, parseFloat(css.width), parseFloat(css.height));
          target.restore();
        };
        draw(skier);
        const cover = d.createElement('canvas');
        cover.width=canvas.width; cover.height=canvas.height;
        const coverContext=cover.getContext('2d');
        coverContext.scale(scale,scale);
        draw(hill,coverContext);
        coverContext.globalCompositeOperation='destination-in';
        draw(mask,coverContext,hill);
        ctx.globalCompositeOperation = 'destination-out';
        ctx.setTransform(1,0,0,1,0,0);
        ctx.drawImage(cover,0,0);
        const pixels = ctx.getImageData(0,0,canvas.width,canvas.height).data;
        let visible = 0;
        for (let i=3; i<pixels.length; i+=4) if (pixels[i] > 4) visible++;
        return visible;
      };
      for (const theme of ['light','dark']) {
        d.documentElement.dataset.theme = theme;
        const sweep = [];
        if (alphaAt(0)>1 || alphaAt(.1)<=0 || alphaAt(.1)>=255 || alphaAt(.2)!==255 || alphaAt(.9)!==255)
          sweep.push('hill left edge is not feathered while the ski region stays opaque');
        const swatch=d.createElement('canvas');
        swatch.width=swatch.height=1;
        const ink=swatch.getContext('2d',{willReadFrequently:true});
        ink.filter=style(hill).filter;
        ink.fillStyle='#FFFFFF'; ink.fillRect(0,0,1,1);
        const actual=[...ink.getImageData(0,0,1,1).data].slice(0,3);
        const expected=(theme==='light'?style(d.body).backgroundColor:style(d.body).color).match(/\d+/g).slice(0,3).map(Number);
        if(actual.some((n,i)=>Math.abs(n-expected[i])>3)) sweep.push(`hill white does not match theme: ${actual}`);
        const shadowStyle=style(gloveShadow), silhouette=w.getComputedStyle(gloveShadow,'::before');
        if(shadowStyle.boxShadow!=='none' || shadowStyle.backgroundColor!=='rgba(0, 0, 0, 0)' ||
           shadowStyle.filter!=='blur(2px)' || !silhouette.maskImage.includes('glove.png'))
          sweep.push('glove shadow is still a geometric pill instead of a soft silhouette');
        if(!noJS && !reduced) {
          w.AboutScene.setProgress(0);
          if(words.some(el=>Number(style(el).opacity)!==0)) sweep.push('words appear before pronunciation title');
        }
        if (!noJS) {
          // Includes the hop peak, squash, snow bursts and lean extrema,
          // not merely the four required snapshots.
          for (let i=0; i<=200; i++) { w.AboutScene.setProgress(i/200); bounds(sweep); }
        }
        for (const p of [.30,.60,.80,1]) {
          if (!noJS) w.AboutScene.setProgress(p);
          const failures = [...sweep];
          bounds(failures);
          if(title.textContent!=='Glowczewski' || Number(style(title).opacity)!==1 ||
             box(title).top<box(stage).bottom || box(title).bottom>box(words[0]).top)
            failures.push('pronunciation title is not visible between stage and words');
          const skiOpacity = Number(style(skier).opacity);
          if (!noJS && !reduced) {
            if ((p === .60 || p === 1) && (skiOpacity !== 0 || uncovered() !== 0))
              failures.push('skier is not completely hidden behind hill');
            if (p === .80 && (skiOpacity !== 1 || uncovered() < 25))
              failures.push('airborne skier is not visible');
            const visible = words.map(el => Number(style(el).opacity));
            const expected = p === .30 ? [1,0,0] : p === 1 ? [1,1,1] : [1,1,0];
            if (visible.some((n,i) => Math.abs(n-expected[i]) > .001)) failures.push('incorrect caption beat');
          } else {
            if (skiOpacity !== 1 || box(skier).bottom >= box(hill).top) failures.push('static skier is not at apex');
            if (words.some(el => Number(style(el).opacity) !== 1)) failures.push('static caption incomplete');
            if (d.querySelector('.about-section').classList.contains('is-animated')) failures.push('static scene has runway');
          }
          if (words.some(el => Math.abs(box(el).top - box(words[0]).top) > .5)) failures.push('caption wraps');
          const plane = new w.DOMMatrix(style(board).transform);
          if (plane.is2D || Math.abs(plane.m24)<.00001 ||
              box(board).height >= parseFloat(style(board).height)*.8)
            failures.push('checker strip is not foreshortened in perspective');
          if (p>=.60 || noJS || reduced) {
            const center = tileCenter(1), pose = new w.DOMMatrix(style(king).transform);
            const feetX = pose.e+parseFloat(style(king).left)+parseFloat(style(king).width)/2;
            const feetY = pose.f+parseFloat(style(king).top)+parseFloat(style(king).height);
            if (Math.abs(feetX-center.x)>1 || Math.abs(feetY-center.y)>1)
              failures.push('finished king is not on second tile');
          }
          results.push({width,height,theme,reduced,no_js:noJS,p,failures});
        }
        if (!noJS && !reduced) {
          const failures = [];
          // Exactly one hop, from the first tile to the second.
          const landings = [.33,.60].map(p => {
            w.AboutScene.setProgress(p);
            const m = new w.DOMMatrix(style(king).transform);
            return {x:(box(king).left+box(king).right)/2, y:m.f+parseFloat(style(king).height)};
          });
          const first=tileCenter(0), second=tileCenter(1);
          if (Math.abs(landings[1].x-landings[0].x-(second.x-first.x))>1)
            failures.push('king did not advance exactly one tile');
          w.AboutScene.setProgress(.465);
          // Measure the feet's bottom-center pivot, not a tilted corner.
          const kingPose = new w.DOMMatrix(style(king).transform);
          const feet = kingPose.f+parseFloat(style(king).height);
          if (Math.abs(landings[0].y-feet-14) > .2) failures.push('king hop is not 14px');
          let peaks=0, wasRising=true, previous=landings[0].y;
          for(let i=1;i<=100;i++) {
            w.AboutScene.setProgress(.33+.27*i/100);
            const m=new w.DOMMatrix(style(king).transform);
            const next=m.f+parseFloat(style(king).height), rising=next<previous;
            if(wasRising && !rising) peaks++;
            wasRising=rising; previous=next;
          }
          if(peaks!==1) failures.push('king hops more than once');
          w.AboutScene.setProgress(.252);
          const m = new w.DOMMatrix(style(glove).transform);
          if (Math.abs(m.a-1.08)>.001 || Math.abs(m.d-.92)>.001) failures.push('glove squash is not eight percent');
          w.AboutScene.setProgress(.15);
          const glovePose=new w.DOMMatrix(style(glove).transform);
          const gloveFoot=box(stage).left+glovePose.e+parseFloat(style(glove).width)*heelAnchor;
          const shadowCenter=(box(gloveShadow).left+box(gloveShadow).right)/2;
          if(Math.abs(gloveFoot-shadowCenter)>.5) failures.push('shadow does not follow glove');
          w.AboutScene.setProgress(-1); bounds(failures);
          w.AboutScene.setProgress(2); bounds(failures);
          results.push({width,height,theme,reduced,no_js:noJS,p:'beats',failures});
        }
      }
    } finally { frame.remove(); }
  }
  return results;
})()
"""

SCROLL = r"""
(async () => {
  const results = [];
  for (const [width,height] of [[1440,900],[1024,768],[390,844],[320,740],[1024,500]]) {
    const frame = document.createElement('iframe');
    frame.style.cssText = `position:fixed;left:0;top:0;width:${width}px;height:${height}px;border:0;pointer-events:none`;
    const loaded = new Promise(resolve => { frame.onload=resolve; });
    frame.src='/index.html';
    document.body.append(frame);
    try {
      await loaded;
      const d=frame.contentDocument, w=frame.contentWindow;
      const framesRunning=await Promise.race([
        new Promise(resolve=>w.requestAnimationFrame(()=>resolve(true))),
        new Promise(resolve=>setTimeout(()=>resolve(false),250))
      ]);
      if(!framesRunning) {
        results.push({width,height,theme:'light',p:'scroll',failures:[],
          skipped:'Native scroll checks require animation frames; the preview pane is paused.'});
        continue;
      }
      const probe=d.createElement('div');
      probe.style.cssText='position:fixed;left:0;top:0;width:1px;height:1px';
      d.body.append(probe);
      let probeObserver;
      const intersectionsRunning=await Promise.race([
        new Promise(resolve=>{
          probeObserver=new w.IntersectionObserver(entries=>resolve(entries[0].isIntersecting));
          probeObserver.observe(probe);
        }),
        new Promise(resolve=>setTimeout(()=>resolve(false),250))
      ]);
      probeObserver?.disconnect(); probe.remove();
      if(!intersectionsRunning) {
        results.push({width,height,theme:'light',p:'scroll',failures:[],
          skipped:'Native scroll checks require active intersection delivery; the preview pane is paused.'});
        continue;
      }
      d.documentElement.style.scrollBehavior='auto';
      const wait = () => new Promise(resolve => setTimeout(resolve,80));
      const scene=d.querySelector('.about-scene'), section=d.querySelector('.about-section');
      const active = new Set(), options = [];
      const add=w.addEventListener.bind(w), remove=w.removeEventListener.bind(w);
      w.addEventListener=(type,fn,opts) => {
        if(type==='scroll' && fn.name==='queue') { active.add(fn); options.push(opts); }
        return add(type,fn,opts);
      };
      w.removeEventListener=(type,fn,opts) => {
        if(type==='scroll' && fn.name==='queue') active.delete(fn);
        return remove(type,fn,opts);
      };
      await w.AboutScene.init({manual:true});
      await wait();
      const failures=[];
      if(active.size) failures.push('manual mode attached a scroll listener');
      // Compare real native scrolling to the API's poses, including reversal.
      const actors=['.scene-glove','.scene-king','.scene-skier'];
      const pose=() => actors.map(sel => {
        const m=new w.DOMMatrix(w.getComputedStyle(d.querySelector(sel)).transform);
        return [m.a,m.b,m.c,m.d,m.e,m.f];
      });
      const points=[.30,.60,.80,1,.60], expected=[];
      for(const p of points) { w.AboutScene.setProgress(p); expected.push(pose()); }
      await w.AboutScene.init();
      await wait();
      const stageOnly=section.classList.contains('scene-stage-only');
      if(width<768 && !stageOnly) failures.push('mobile pins text');
      const runway=d.querySelector(stageOnly?'.about-stage-runway':'.about-runway');
      const pin=stageOnly?scene:d.querySelector('.about-pin');
      const start=runway.getBoundingClientRect().top+w.scrollY-24;
      const distance=runway.offsetHeight-pin.offsetHeight;
      if(Math.abs(runway.offsetHeight-height*1.6)>2) failures.push('runway is not 160vh');
      const snapshots=[];
      for(let i=0;i<points.length;i++) {
        w.scrollTo({top:start+distance*points[i],behavior:'instant'});
        await wait();
        d.getAnimations().forEach(a => { if(a.effect.getTiming().iterations!==Infinity) a.finish(); });
        await wait();
        const actual=pose();
        if(actual.some((row,j)=>row.some((v,k)=>Math.abs(v-expected[i][j][k])>.8)))
          failures.push(`scroll/API mismatch at ${points[i]}`);
        if(Math.abs(pin.getBoundingClientRect().top-24)>1) failures.push('pin does not hold');
        snapshots.push({p:points[i],pinTop:pin.getBoundingClientRect().top});
      }
      w.scrollTo({top:start+distance+height*.25,behavior:'instant'});
      await wait();
      if(pin.getBoundingClientRect().top>=23) failures.push('pin does not release');
      w.scrollTo({top:d.documentElement.scrollHeight,behavior:'instant'});
      await wait();
      if(active.size) failures.push('scroll listener remains active far away');
      if(!options.length || options.some(opts=>opts?.passive!==true)) failures.push('scroll listener is not passive');
      w.location.hash='about-me';
      await wait();
      if(w.location.hash!=='#about-me' || d.querySelector('#about-title').getBoundingClientRect().top < 0)
        failures.push('About anchor is broken');
      results.push({width,height,theme:'light',reduced:false,no_js:false,p:'scroll',stageOnly,snapshots,failures});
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
                if not reduced:
                    no_js = LAYOUT.replace("frame.src =", "frame.sandbox = 'allow-same-origin';\n    frame.src =")
                    results.extend(browser.evaluate(no_js))
                    if browser.evaluate("document.hidden"):
                        results.append({"width": 1440, "theme": "light", "p": "scroll",
                                        "skipped": "Native scroll checks require the preview tab to be visible.",
                                        "failures": []})
                    else:
                        results.extend(browser.evaluate(SCROLL))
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
    assert all(not item["failures"] for item in report), "Rendered About checks failed"
    print("Rendered About checks passed.")
