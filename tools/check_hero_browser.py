"""Optional rendered hero checks in an explicitly selected local preview tab."""
import argparse
import json

from browser_cdp import Browser


LAYOUT = r"""
(async () => {
  const results = [];
  const saved = sessionStorage.getItem('hero-intro-seen');
  sessionStorage.setItem('hero-intro-seen','1');
  try {
  for (const [width, height] of [[1440,880], [1440,900], [1920,1080], [1000,880], [1001,880], [1024,768], [1100,880], [1200,880], [1280,720], [1366,880], [768,1024], [700,900], [699,600], [640,800], [390,844], [360,600], [360,900], [375,667], [320,568], [1280,600]]) {
    const frame = document.createElement('iframe');
    frame.style.cssText = `position:fixed;left:0;top:0;width:${width}px;height:${height}px;border:0;pointer-events:none`;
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
      await new Promise((resolve,reject) => {
        const end=Date.now()+6000;
        const settled=() => {
          if(!hero.classList.contains('is-entering'))resolve();
          else if(Date.now()>end)reject(new Error('Hero entrance did not finish'));
          else setTimeout(settled,20);
        };
        settled();
      });
      const area = hero.getBoundingClientRect(), copy = d.querySelector('.hero-copy').getBoundingClientRect();
      const overlaps = (a,b,tolerance=0) => Math.min(a.right,b.right)-Math.max(a.left,b.left)>tolerance &&
        Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>tolerance;
      check(title.textContent.trim() === 'VANESSAGLOWCZEWSKI' && title.getAttribute('aria-label') === 'Vanessa Glowczewski', 'h1 name changed');
      check(JSON.stringify([...title.querySelectorAll('.hero-name-line')].map(e=>e.textContent))===
        JSON.stringify(['VANESSA','GLOWCZEWSKI']),'name does not have two reserved lines');
      check([...title.querySelectorAll('.hero-letter')].every(e=>{const r=e.getBoundingClientRect();return r.left>=area.left-.1&&r.right<=area.right+.1}),'name is clipped');
      check(d.documentElement.scrollWidth <= width, 'page overflows');
      const font = w.getComputedStyle(title);
      check(font.fontWeight === '800' && font.textTransform === 'uppercase', 'incorrect name typography');
      check(font.fontFamily.includes('Inter') && font.color === 'rgb(17, 17, 17)', 'incorrect name font/color');
      check(Math.abs(copy.left + copy.width/2 - area.width/2) < 1, 'text not horizontally centered');
      if(width>=700)check(Math.abs(copy.top + copy.height/2 - area.top - area.height*.5) < 1, 'text not vertically centered');
      if(width===1440&&height===880) {
        check(Math.abs(d.querySelector('.site-header').getBoundingClientRect().height-72)<.1,'reference header height');
        check(Math.abs(area.height-808)<.1,'reference hero height');
      }
      const nodes = [...d.querySelectorAll('.hero-object:not([hidden])')], parts = [];
      const tablet=width>=700&&width<=1000;
      check(nodes.length === (noJS ? 0 : tablet ? 4 : 6), 'incorrect visible object count');
      const desktop = {
        'laptop.png':[190,215,225,4], 'film_camera.png':[1160,200,190,-5],
        'envelope.png':[200,640,160,-7], 'pen.png':[1180,670,220,-8],
        'iced_coffee.png':[160,450,80,4], 'croissant.png':[1290,455,118,18],
      };
      const scale=Math.max(.6,Math.min(1,w.innerWidth/1440));
      if (!noJS) {
        check(d.querySelectorAll('.hero-object-link:not([hidden])').length === 4, 'four links not visible');
        if (width < 700) {
          const names = nodes.map(node => node.dataset.heroFile).sort().join(',');
          check(names === ['laptop.png','film_camera.png','pen.png','envelope.png','croissant.png','iced_coffee.png'].sort().join(','), 'incorrect mobile objects');
        }
      }
      const actions=[...d.querySelectorAll('.hero-actions a')];
      check(actions.length===2&&actions[0].getAttribute('href')==='projects.html'&&
        actions[1].getAttribute('href')==='contact.html','hero buttons');
      const protectedText=[title,d.querySelector('.hero-position'),...actions];
      if(width<700) {
        const bio=d.querySelector('.hero-position').getBoundingClientRect(),buttons=d.querySelector('.hero-actions').getBoundingClientRect();
        check(title.getBoundingClientRect().bottom<=bio.top+.1&&bio.bottom<=buttons.top+.1,'mobile text stacking');
        check(Math.abs(parseFloat(font.fontSize)-Math.max(40,Math.min(width*.12,56)))<.1,'mobile name size');
        if(!noJS) {
          const grid=d.querySelector('.hero-linked-grid').getBoundingClientRect(),decor=d.querySelector('.hero-decorations').getBoundingClientRect();
          check(buttons.bottom<grid.top&&grid.bottom<decor.top,'mobile object groups not below buttons');
          const cells=[...d.querySelectorAll('.hero-linked-grid .hero-object-slot')].map(e=>e.getBoundingClientRect());
          check(cells.length===4&&Math.abs(cells[0].left-cells[2].left)<.1&&Math.abs(cells[1].left-cells[3].left)<.1&&
            Math.abs(cells[0].top+cells[0].height/2-cells[1].top-cells[1].height/2)<.1&&cells[2].top>cells[0].bottom,'mobile 2x2 grid');
        }
      }
      const animations=hero.getAnimations({subtree:true});
      check(animations.length === 0, 'hero animation '+JSON.stringify(animations.map(a=>({
        type:a.constructor.name,property:a.transitionProperty,name:a.animationName,
        target:a.effect.target.outerHTML.slice(0,160),keys:a.effect.getKeyframes()}))));
      nodes.forEach(node => {
        const image = node.matches('img') ? node : node.querySelector('img');
        const label = node.querySelector('.hero-object-label');
        const rectangles = [image.getBoundingClientRect()];
        check(image.complete && image.naturalWidth > 0 && !node.hidden, 'image missing or hidden');
        check(image.clientWidth <= image.naturalWidth, 'image upscaled');
        const config=desktop[node.dataset.heroFile],actualWidth=parseFloat(w.getComputedStyle(node).width);
        check(Math.abs(actualWidth-Math.min(config[2]*scale,image.naturalWidth))<.1,'exact responsive width scaling');
        if(width>=700) {
          check(Math.abs(rectangles[0].left+rectangles[0].width/2-config[0]/1440*area.width)<1,'desktop center x');
          check(Math.abs(rectangles[0].top+rectangles[0].height/2-area.top-(config[1]-72)/808*area.height)<1,'desktop center y');
          check(parseFloat(node.style.getPropertyValue('--hero-rotate'))===config[3],'desktop rotation');
        }else check(Math.abs(parseFloat(node.style.getPropertyValue('--hero-rotate')))<=5,'mobile rotation');
        if (label) {
          rectangles.push(label.getBoundingClientRect());
          check(w.getComputedStyle(node).transform === 'none', 'link/label rotated');
          check(label.getBoundingClientRect().top >= rectangles[0].bottom+15.9, 'label gap below 16px');
          check(Math.abs(label.getBoundingClientRect().left+label.getBoundingClientRect().width/2-
            rectangles[0].left-rectangles[0].width/2)<.5,'label not centered');
          const matrix=new w.DOMMatrixReadOnly(w.getComputedStyle(label).transform);
          check(Math.abs(matrix.b)<.0001&&Math.abs(matrix.c)<.0001,'label not horizontal');
        } else {
          check(node.alt === '' && node.getAttribute('aria-hidden') === 'true' &&
            w.getComputedStyle(node).pointerEvents === 'none', 'decoration is interactive');
        }
        rectangles.forEach(rect => {
          check(rect.left >= area.left-.5 && rect.right <= area.right+.5 &&
            rect.top >= area.top-.5 && rect.bottom <= area.bottom+.5, `${node.dataset.heroFile}: outside hero`);
          check(!protectedText.some(e=>overlaps(rect,e.getBoundingClientRect(),.1)), `${node.dataset.heroFile}: covers name, bio or buttons`);
        });
        parts.push({file:node.dataset.heroFile,rectangles});
      });
      for (let i=0;i<parts.length;i++) {
        for (let j=i+1;j<parts.length;j++) {
          check(!parts[i].rectangles.some(a => parts[j].rectangles.some(b => overlaps(a,b,width < 700 ? .1 : 3))),
            `${parts[i].file}/${parts[j].file}: objects overlap`);
        }
      }
      results.push({width,height,reduced,no_js:noJS,objects:nodes.length,failures});
    } finally { frame.remove(); }
  }
  } finally {
    if (saved === null) sessionStorage.removeItem('hero-intro-seen');
    else sessionStorage.setItem('hero-intro-seen',saved);
  }
  return results;
})()
"""


SWEEP = r"""
(async () => {
  const saved=sessionStorage.getItem('hero-intro-seen'),f=document.createElement('iframe'),failures=[];
  sessionStorage.setItem('hero-intro-seen','1');
  f.style.cssText='position:fixed;left:0;top:0;width:1000px;height:880px;border:0';
  const loaded=new Promise(resolve=>f.onload=resolve);
  f.src='/index.html';document.body.append(f);
  try {
    await loaded;const d=f.contentDocument,w=f.contentWindow;
    await d.fonts.ready;
    const title=d.querySelector('#hero-title'),sizes=[225,190,160,220,80,118];
    let originalFontClear=true;
    const intersects=(a,b)=>a.left<b.right-.1&&a.right>b.left+.1&&a.top<b.bottom-.1&&a.bottom>b.top+.1;
    for(const height of [600,880]) {
    f.style.height=height+'px';
    for(let width=1000;width<=1440;width++) {
      f.style.width=width+'px';void w.innerWidth;w.dispatchEvent(new w.Event('resize'));
      const name=title.getBoundingClientRect(),nodes=[...d.querySelectorAll('.hero-object')];
      nodes.forEach((node,i)=>{
        if(node.hidden)return;
        const image=node.matches('img')?node:node.querySelector('img');
        if(Math.abs(parseFloat(w.getComputedStyle(image).width)-sizes[i]*Math.max(.6,Math.min(1,width/1440)))>.1)
          failures.push(width+'x'+height+': width scaling '+node.dataset.heroFile);
        if(intersects(name,image.getBoundingClientRect()))failures.push(width+'x'+height+': name overlaps '+node.dataset.heroFile);
      });
      title.style.fontSize='clamp(1.7rem, 6.111111vw, 5.5rem)';
      const original=title.getBoundingClientRect();
      if(nodes.some(node=>!node.hidden&&intersects(original,(node.matches('img')?node:node.querySelector('img')).getBoundingClientRect())))
        originalFontClear=false;
      title.style.fontSize='';
    }
    }
    return [{mode:'every integer width 1000 through 1440',widths:441,heights:[600,880],original_font_clear:originalFontClear,failures}];
  }finally{
    f.remove();
    if(saved===null)sessionStorage.removeItem('hero-intro-seen');else sessionStorage.setItem('hero-intro-seen',saved);
  }
})()
"""


BEHAVIOR = r"""
(async () => {
  const saved = sessionStorage.getItem('hero-intro-seen'), report = [];
  const html = await (await fetch('/index.html')).text();
  const check = (ok,message) => { if (!ok) throw new Error(message); };
  const until = async (test,label,timeout=5000) => {
    const end=Date.now()+timeout;
    while(!test()) {
      if(Date.now()>end) throw new Error('Timeout: '+label);
      await new Promise(resolve=>setTimeout(resolve,20));
    }
  };
  async function frame(mode,width=390) {
    if(mode==='seen') sessionStorage.setItem('hero-intro-seen','1');
    else if(mode!=='keep') sessionStorage.removeItem('hero-intro-seen');
    const f=document.createElement('iframe');
    f.style.cssText=`position:fixed;left:0;top:0;width:${width}px;height:844px;border:0`;
    const loaded=new Promise(resolve=>f.onload=resolve);
    const shim=`<base href="http://127.0.0.1:8000/index.html"><script>
      ${mode==='blocked'?`Storage.prototype.getItem=Storage.prototype.setItem=function(){throw new Error('Test storage unavailable')};`:''}
      window.__heroEvents=[];
      const nativeTimeout=window.setTimeout.bind(window);
      window.setTimeout=(callback,delay,...args)=>{
        if(delay===250&&!window.__heroStart){
          window.__heroStart=performance.now();
          const title=document.querySelector('#hero-title'),hero=document.querySelector('.hero'),caret=title.querySelector('.hero-caret');
          window.__heroInitial={count:title.querySelectorAll('.is-visible').length,
            opacity:[...title.querySelectorAll('.hero-letter')].map(e=>getComputedStyle(e).opacity),
            height:title.getBoundingClientRect().height,copyHeight:document.querySelector('.hero-copy').getBoundingClientRect().height,
            blink:caret.getAnimations()[0].effect.getTiming().duration,
            arrivals:hero.getAnimations({subtree:true}).filter(a=>a.animationName==='hero-object-arrive').map(a=>({
              timing:a.effect.getTiming(),keys:a.effect.getKeyframes(),ease:getComputedStyle(a.effect.target).animationTimingFunction}))};
        }
        return nativeTimeout(callback,delay,...args);
      };
      new MutationObserver(records=>{
          for(const record of records) {
            const el=record.target;
            if(el.matches('.hero-letter')&&el.classList.contains('is-visible')) {
              const title=document.querySelector('#hero-title');
              const visible=title.querySelectorAll('.hero-letter.is-visible');
              const last=visible[visible.length-1],caret=title.querySelector('.hero-caret');
              window.__heroEvents.push({kind:'letter',count:visible.length,t:performance.now()-window.__heroStart,
                caret:parseFloat(caret.style.left),edge:last.offsetLeft+last.offsetWidth,
                caretTop:parseFloat(caret.style.top),edgeTop:last.offsetTop+last.offsetHeight/2,
                height:title.getBoundingClientRect().height,copyHeight:document.querySelector('.hero-copy').getBoundingClientRect().height});
            }
            if(el.matches('.hero-position.is-visible'))window.__heroEvents.push({kind:'bio',t:performance.now()-window.__heroStart});
            if(el.matches('.hero-actions.is-visible'))window.__heroEvents.push({kind:'buttons',t:performance.now()-window.__heroStart});
            if(el.matches('.hero-caret.is-fading'))window.__heroEvents.push({kind:'fade',t:performance.now()-window.__heroStart});
          }
        }).observe(document.documentElement,{subtree:true,attributes:true,attributeFilter:['class']});
    <\/script>`;
    f.srcdoc=html.replace('<head>','<head>'+shim);
    f.srcdoc=f.srcdoc.replace('</body>',`<script>window.__heroBefore={seen:document.documentElement.classList.contains('hero-seen'),
      opacity:[...document.querySelectorAll('.hero-letter,.hero-position,.hero-actions')].map(e=>getComputedStyle(e).opacity)};<\/script></body>`);
    document.body.append(f);await loaded;
    await until(()=>f.contentWindow.__heroStart||!f.contentDocument.querySelector('.hero').classList.contains('is-entering'),'entrance initialization');
    return {f,d:f.contentDocument,w:f.contentWindow};
  }
  function settled(d,w) {
    check(!d.querySelector('.hero').classList.contains('is-entering'),'entrance not finished');
    check(!d.querySelector('.hero-caret'),'caret remains');
    check([...d.querySelectorAll('.hero-letter,.hero-position,.hero-actions,.hero-object-content,.hero-object-decoration:not([hidden])')]
      .every(el=>w.getComputedStyle(el).opacity==='1'),'content not fully visible');
  }
  try {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
      for(const mode of ['first','seen','blocked']) {
        const {f,d,w}=await frame(mode);
        try {
          settled(d,w);
          check(d.querySelector('.hero').getAnimations({subtree:true}).length===0,'reduced-motion visit animates');
          report.push({mode:mode+' reduced-motion visit',failures:[]});
        } finally {f.remove()}
      }
      return report;
    }
    for(const mode of ['first','seen','blocked','back']) {
      const {f,d,w}=await frame(mode);
      try {
        const hero=d.querySelector('.hero');
        if(mode==='back') {
          w.dispatchEvent(new w.PageTransitionEvent('pageshow',{persisted:true}));
          settled(d,w);
          check(hero.getAnimations({subtree:true}).length===0,'restored page resumes entrance');
        } else if(mode==='seen') {
          settled(d,w);
          check(w.__heroBefore.seen&&w.__heroBefore.opacity.every(v=>v==='1'),'repeat visit not visible before deferred scripts');
          check(hero.getAnimations({subtree:true}).length===0,'repeat visit animates');
        } else {
          const initial=w.__heroInitial;
          check(initial&&initial.count===0&&initial.opacity.every(v=>v==='0'),'initial letter opacity');
          check(!w.__heroBefore.seen&&w.__heroBefore.opacity.every(v=>v==='0'),'fresh visit not hidden before deferred scripts');
          if(mode==='first')check(w.sessionStorage.getItem('hero-intro-seen')==='1','session not marked at sequence start');
          check(initial.blink===1000,'caret blink timing');
          const arrivals=initial.arrivals;
          check(arrivals.length===6,'mobile entrance count');
          arrivals.forEach((a,i)=>{
            const timing=a.timing,keys=a.keys;
            check(timing.duration===500&&Math.abs(timing.delay-1168-i*60)<.01&&a.ease==='ease-out','object entrance timing '+JSON.stringify({i,timing}));
            check(keys[0].transform.includes('-14px')&&keys[0].opacity==='0'&&keys.at(-1).opacity==='1','object entrance frames');
          });
          await until(()=>!hero.classList.contains('is-entering'),'typing and caret completion');
          settled(d,w);
          const events=w.__heroEvents,letters=events.filter(e=>e.kind==='letter');
          check(letters.length===18&&letters.every((e,i)=>e.count===i+1),'typing order');
          letters.forEach((e,i)=>{
            check(Math.abs(e.t-(250+i*90))<150,'typing time '+JSON.stringify(e));
            check(e.caret===e.edge,'caret not after revealed letter');
            check(e.caretTop===e.edgeTop,'caret on incorrect name line');
            check(Math.abs(e.height-initial.height)<.1&&Math.abs(e.copyHeight-initial.copyHeight)<.1,'reserved name/copy height shifted');
          });
          check(letters[7].caretTop>letters[6].caretTop,'caret did not enter the second line');
          const bio=events.find(e=>e.kind==='bio'),buttons=events.find(e=>e.kind==='buttons'),fade=events.find(e=>e.kind==='fade');
          check(Math.abs(bio.t-letters[17].t)<30&&Math.abs(buttons.t-letters[17].t)<30,'bio/buttons not after final letter');
          check(Math.abs(fade.t-letters[17].t-2000)<150,'caret linger time');
          check(w.performance.now()-w.__heroStart>=letters[17].t+2300,'caret fade too short');
        }
        report.push({mode,failures:[]});
      } finally {f.remove()}
    }
    {
      const first=await frame('first'),again=await frame('keep');
      try {
        check(first.w.sessionStorage.getItem('hero-intro-seen')==='1','early-reload session flag');
        settled(again.d,again.w);
        check(again.w.__heroBefore.seen&&again.w.__heroBefore.opacity.every(v=>v==='1'),'early reload replayed or flashed');
        report.push({mode:'reload during typing skips replay',failures:[]});
      }finally{first.f.remove();again.f.remove()}
    }
    for(const width of [390,1280]) {
      const {f,d,w}=await frame('seen',width);
      try {
        const hero=d.querySelector('.hero'),links=[...d.querySelectorAll('.hero-object-link')];
        const inside=node=>{
          const area=hero.getBoundingClientRect();
          [node.querySelector('img'),node.querySelector('.hero-object-label')].forEach(el=>{
            const r=el.getBoundingClientRect();
            check(r.left>=area.left-.5&&r.right<=area.right+.5&&r.top>=area.top-.5&&r.bottom<=area.bottom+.5,'drag outside hero');
          });
        };
        let pointerId=1;
        function gesture(node,type,dx,dy,end='pointerup',back=false) {
          const r=node.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+10,id=pointerId++;
          const send=(name,mx,my)=>node.dispatchEvent(new w.PointerEvent(name,{
            bubbles:true,cancelable:true,button:0,buttons:name===end?0:1,isPrimary:true,
            pointerType:type,pointerId:id,clientX:mx,clientY:my,
          }));
          send('pointerdown',x,y);send('pointermove',x+dx,y+dy);
          if(back)send('pointermove',x,y);
          send(end,back?x:x+dx,back?y:y+dy);
        }
        function follows(node,detail=1) {
          let allowed=false;
          const intercept=event=>{allowed=!event.defaultPrevented;event.preventDefault()};
          node.addEventListener('click',intercept);
          node.dispatchEvent(new w.MouseEvent('click',{bubbles:true,cancelable:true,detail}));
          node.removeEventListener('click',intercept);
          return allowed;
        }
        for(const node of links) {
          // Synthetic pointer events cannot create native pointer capture.
          const capture=node.setPointerCapture,has=node.hasPointerCapture;
          node.setPointerCapture=()=>{};node.hasPointerCapture=()=>false;
          try {
            for(const type of ['mouse','touch']) {
              const before=node.style.left+node.style.top;
              gesture(node,type,5.9,0);
              check(follows(node),'sub-threshold click suppressed');
              check(before===node.style.left+node.style.top,'sub-threshold pointer moved object');
              gesture(node,type,6,0);
              check(!follows(node),'threshold drag navigates');
              const placed=node.style.left+node.style.top;
              w.dispatchEvent(new w.Event('resize'));
              check(placed===node.style.left+node.style.top,'resize resets dragged object');
              gesture(node,type,12,0,'pointerup',true);
              check(!follows(node),'returning to origin navigates after drag');
              gesture(node,type,12,0,'pointercancel');
              check(!follows(node),'cancelled drag navigates');
              gesture(node,type,12,0,'lostpointercapture');
              check(!follows(node),'lost capture drag navigates');
              check(follows(node,0),'keyboard link activation suppressed');
              for(const [dx,dy] of [[-5000,-5000],[5000,5000],[-5000,5000],[5000,-5000]]) {
                gesture(node,type,dx,dy);check(!follows(node),'bounded drag navigates');inside(node);
              }
              gesture(node,type,0,0);
              check(follows(node),'click after drag suppressed');
            }
          } finally {node.setPointerCapture=capture;node.hasPointerCapture=has}
        }
        report.push({mode:'mouse/touch threshold, repeated drag, cancel, capture, bounds, keyboard click',width,links:4,failures:[]});
      } finally {f.remove()}
    }
    return report;
  } finally {
    if(saved===null)sessionStorage.removeItem('hero-intro-seen');else sessionStorage.setItem('hero-intro-seen',saved);
  }
})()
"""


def run_checks(target):
    browser = Browser()
    browser.socket.settimeout(60)
    try:
        browser.session = browser.call("Target.attachToTarget", {"targetId": target, "flatten": True}, browser=True)["sessionId"]
        if not browser.evaluate("location.origin === 'http://127.0.0.1:8000'"):
            raise RuntimeError("Select the owned local preview tab at http://127.0.0.1:8000.")
        results = []
        try:
            # Keep iframe timers active when the embedded preview is not focused.
            browser.call("Emulation.setFocusEmulationEnabled", {"enabled": True})
            # Keep genuine hover transitions out of the automatic-intro checks.
            browser.call("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 0, "y": 0})
            for reduced in (False, True):
                browser.call("Emulation.setEmulatedMedia", {
                    "features": [{"name": "prefers-reduced-motion", "value": "reduce" if reduced else "no-preference"}]
                })
                results.extend(browser.evaluate(LAYOUT))
                no_js = LAYOUT.replace("frame.src =", "frame.sandbox = 'allow-same-origin';\n    frame.src =")
                results.extend(browser.evaluate(no_js))
                results.extend(browser.evaluate(BEHAVIOR))
                if not reduced:
                    results.extend(browser.evaluate(SWEEP))
        finally:
            browser.call("Emulation.setEmulatedMedia", {"features": []})
            browser.call("Emulation.setFocusEmulationEnabled", {"enabled": False})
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
