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
  for (const [width, height] of [[1280,720], [1440,900], [1920,1080], [1024,768], [768,1024], [700,900], [699,600], [390,844], [360,600], [360,900], [375,667], [320,568], [1280,600]]) {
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
      check(title.textContent.trim() === 'VANESSA' && title.getAttribute('aria-label') === 'Vanessa', 'h1 name changed');
      check(d.documentElement.scrollWidth <= width, 'page overflows');
      const font = w.getComputedStyle(title);
      check(font.fontWeight === '800' && font.textTransform === 'uppercase', 'incorrect name typography');
      check(font.fontFamily.includes('Inter') && font.color === 'rgb(17, 17, 17)', 'incorrect name font/color');
      check(Math.abs(copy.left + copy.width/2 - area.width/2) < 1, 'text not horizontally centered');
      check(Math.abs(copy.top + copy.height/2 - area.top - area.height*.46) < 1, 'text not vertically centered');
      const nodes = [...d.querySelectorAll('.hero-object:not([hidden])')], parts = [];
      check(nodes.length === (noJS ? 0 : width < 700 ? 6 : 9), 'incorrect visible object count');
      const desktop = {
        'laptop.png':[5,12,235,-4], 'film_camera.png':[74,11,200,5],
        'pen.png':[67,77,250,-9], 'envelope.png':[17,72,190,7],
        'croissant.png':[34,7,150,-6], 'lemon.png':[57,8,95,12],
        'iced_coffee.png':[88,38,95,4], 'avocado_toast.png':[4,44,150,-8],
        'tea_cup.png':[47,75,145,-5],
      };
      const scale=Math.max(.6,Math.min(1,w.innerWidth/1440));
      if (!noJS) {
        check(d.querySelectorAll('.hero-object-link:not([hidden])').length === 4, 'four links not visible');
        if (width < 700) {
          const names = nodes.map(node => node.dataset.heroFile).sort().join(',');
          check(names === ['laptop.png','film_camera.png','pen.png','envelope.png','croissant.png','iced_coffee.png'].sort().join(','), 'incorrect mobile objects');
        }
      }
      check(hero.getAnimations({subtree:true}).length === 0, 'hero animation');
      nodes.forEach(node => {
        const image = node.matches('img') ? node : node.querySelector('img');
        const label = node.querySelector('.hero-object-label');
        const rectangles = [image.getBoundingClientRect()];
        check(image.complete && image.naturalWidth > 0 && !node.hidden, 'image missing or hidden');
        check(image.clientWidth <= image.naturalWidth, 'image upscaled');
        const config=desktop[node.dataset.heroFile],actualWidth=parseFloat(w.getComputedStyle(node).width);
        check(actualWidth<=Math.min(config[2]*scale,image.naturalWidth)+.1,'responsive width cap');
        if(width>=1200&&area.height>=600) {
          check(Math.abs(actualWidth-Math.min(config[2]*scale,image.naturalWidth))<.1,'desktop width scaling');
          check(Math.abs(node.offsetLeft-config[0]/100*area.width)<1,'desktop left position');
          check(Math.abs(node.offsetTop-config[1]/100*area.height)<1,'desktop top position');
          check(parseFloat(node.style.getPropertyValue('--hero-rotate'))===config[3],'desktop rotation');
        }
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
          check(!overlaps(rect,copy,.5), `${node.dataset.heroFile}: covers text block`);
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
    else sessionStorage.removeItem('hero-intro-seen');
    const f=document.createElement('iframe');
    f.style.cssText=`position:fixed;left:0;top:0;width:${width}px;height:844px;border:0;opacity:0`;
    const loaded=new Promise(resolve=>f.onload=resolve);
    const shim=`<base href="http://127.0.0.1:8000/index.html"><script>
      ${mode==='blocked'?`Storage.prototype.getItem=Storage.prototype.setItem=function(){throw new Error('Test storage unavailable')};`:''}
      window.__heroEvents=[];
      window.addEventListener('load',()=>{
        window.__heroLoad=performance.now();
        const title=document.querySelector('#hero-title');
        window.__heroBoxes=[...title.querySelectorAll('.hero-letter')].map(e=>[e.offsetLeft,e.offsetWidth]);
        new MutationObserver(records=>{
          for(const record of records) {
            const el=record.target;
            if(el.matches('.hero-letter')&&el.classList.contains('is-visible')) {
              const visible=title.querySelectorAll('.hero-letter.is-visible');
              const last=visible[visible.length-1],caret=title.querySelector('.hero-caret');
              window.__heroEvents.push({kind:'letter',count:visible.length,t:performance.now()-window.__heroLoad,
                caret:parseFloat(caret.style.left),edge:last.offsetLeft+last.offsetWidth,
                boxes:[...title.querySelectorAll('.hero-letter')].map(e=>[e.offsetLeft,e.offsetWidth])});
            }
            if(el.matches('.hero-position.is-visible'))window.__heroEvents.push({kind:'bio',t:performance.now()-window.__heroLoad});
            if(el.matches('.hero-caret.is-fading'))window.__heroEvents.push({kind:'fade',t:performance.now()-window.__heroLoad});
          }
        }).observe(document.querySelector('.hero'),{subtree:true,attributes:true,attributeFilter:['class']});
      });
    <\/script>`;
    f.srcdoc=html.replace('<head>','<head>'+shim);
    document.body.append(f);await loaded;
    return {f,d:f.contentDocument,w:f.contentWindow};
  }
  function settled(d,w) {
    check(!d.querySelector('.hero').classList.contains('is-entering'),'entrance not finished');
    check(!d.querySelector('.hero-caret'),'caret remains');
    check([...d.querySelectorAll('.hero-letter,.hero-position,.hero-object-content,.hero-object-decoration:not([hidden])')]
      .every(el=>w.getComputedStyle(el).opacity==='1'),'content not fully visible');
  }
  try {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
      const {f,d,w}=await frame('first');
      try {
        settled(d,w);
        check(d.querySelector('.hero').getAnimations({subtree:true}).length===0,'fresh reduced-motion visit animates');
        return [{mode:'fresh reduced-motion visit',failures:[]}];
      } finally {f.remove()}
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
          check(hero.getAnimations({subtree:true}).length===0,'repeat visit has animation');
        } else {
          check(d.querySelectorAll('.hero-letter.is-visible').length===0,'letters visible before typing');
          check([...d.querySelectorAll('.hero-letter')].every(e=>w.getComputedStyle(e).opacity==='0'),'initial letter opacity');
          const blink=d.querySelector('.hero-caret').getAnimations()[0].effect.getTiming();
          check(blink.duration===1000&&w.getComputedStyle(d.querySelector('.hero-caret')).animationTimingFunction==='steps(1)','caret blink timing');
          const arrivals=hero.getAnimations({subtree:true}).filter(a=>a.animationName==='hero-object-arrive');
          check(arrivals.length===6,'mobile entrance count');
          arrivals.forEach((a,i)=>{
            const timing=a.effect.getTiming(),keys=a.effect.getKeyframes();
            check(timing.duration===500&&Math.abs(timing.delay-574-i*60)<.01&&w.getComputedStyle(a.effect.target).animationTimingFunction==='ease-out','object entrance timing '+JSON.stringify({i,timing}));
            check(keys[0].transform.includes('-14px')&&keys[0].opacity==='0'&&keys.at(-1).opacity==='1','object entrance frames');
          });
          await until(()=>!hero.classList.contains('is-entering'),'typing and caret completion');
          settled(d,w);
          const events=w.__heroEvents,letters=events.filter(e=>e.kind==='letter');
          check(letters.length===7&&letters.every((e,i)=>e.count===i+1),'typing order');
          letters.forEach((e,i)=>{
            check(Math.abs(e.t-(250+i*90))<150,'typing time '+JSON.stringify(e));
            check(e.caret===e.edge,'caret not after revealed letter');
            check(JSON.stringify(e.boxes)===JSON.stringify(w.__heroBoxes),'letter layout shifted');
          });
          const bio=events.find(e=>e.kind==='bio'),fade=events.find(e=>e.kind==='fade');
          check(Math.abs(bio.t-letters[6].t)<30,'bio not after final letter');
          check(Math.abs(fade.t-letters[6].t-2000)<150,'caret linger time');
          check(w.performance.now()-w.__heroLoad>=letters[6].t+2300,'caret fade too short');
        }
        report.push({mode,failures:[]});
      } finally {f.remove()}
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
                results.extend(browser.evaluate(BEHAVIOR))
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
