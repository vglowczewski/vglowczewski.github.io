"""Rendered moon/theme checks in an explicitly selected local preview tab."""
import argparse
import json

from browser_cdp import Browser


THEME = r"""
(async () => {
  const saved=localStorage.getItem('portfolio-theme'),intro=sessionStorage.getItem('hero-intro-seen'),report=[];
  const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
  const pages=__PAGES__;
  const check=(ok,message)=>{if(!ok)throw new Error(message)};
  const bounded=async(promise,label)=>{
    let timer;
    try{return await Promise.race([promise,new Promise((_,reject)=>timer=setTimeout(()=>reject(new Error('Timeout: '+label)),8000))])}
    finally{clearTimeout(timer)}
  };
  const settleColors=d=>{
    for(const animation of d.getAnimations())
      if(animation.constructor.name==='CSSTransition'&&animation.transitionProperty.includes('color'))animation.finish();
  };
  const until=async(test,label)=>{
    const end=Date.now()+7000;
    while(!test()){if(Date.now()>end)throw new Error('Timeout: '+label);await new Promise(r=>setTimeout(r,20))}
  };
  const colors=dark=>({bg:dark?'rgb(10, 10, 10)':'rgb(255, 255, 255)',
    surface:dark?'rgb(22, 22, 22)':'rgb(245, 245, 244)',text:dark?'rgb(242, 242, 240)':'rgb(17, 17, 17)',
    muted:dark?'rgb(160, 160, 160)':'rgb(107, 107, 107)',border:dark?'rgb(42, 42, 42)':'rgb(230, 230, 227)'});
  async function frame(page,pref,width) {
    if(pref===null)localStorage.removeItem('portfolio-theme');
    else localStorage.setItem('portfolio-theme',pref==='blocked'?'dark':pref);
    const f=document.createElement('iframe');
    f.style.cssText=`position:fixed;left:0;top:0;width:${width}px;height:880px;border:0;z-index:10000`;
    const html=await(await fetch('/'+page)).text();
    const shim=`<base href="http://127.0.0.1:8000/${page}"><script>
      window.__themeErrors=[];addEventListener('error',e=>{if(e.error)__themeErrors.push(e.message)});
      ${pref==='blocked'?`Storage.prototype.getItem=Storage.prototype.setItem=function(){throw new Error('Test storage unavailable')};`:''}
    <\/script>`;
    const probe=`<script>window.__themeBefore={dark:document.documentElement.dataset.theme==='dark',
      meta:document.querySelector('meta[name="theme-color"]').content};<\/script>`;
    f.srcdoc=html.replace('<head>','<head>'+shim).replace(/<link\b(?=[^>]*\brel="stylesheet")[^>]*>/,m=>probe+m);
    const loaded=new Promise(r=>f.onload=r);document.body.append(f);
    try {
      await bounded(loaded,'load '+page);
      const d=f.contentDocument,w=f.contentWindow;
      await bounded(d.fonts.ready,'fonts '+page);
      await Promise.race([new Promise(r=>w.requestAnimationFrame(()=>w.requestAnimationFrame(r))),
        new Promise(r=>setTimeout(r,250))]);
      return {f,d,w};
    }catch(error){f.remove();throw error}
  }
  function appearance(d,w,dark) {
    const c=colors(dark),style=e=>w.getComputedStyle(e);
    check((d.documentElement.dataset.theme==='dark')===dark,'incorrect root theme');
    if(!dark)check(!d.documentElement.hasAttribute('data-theme'),'light theme attribute remains');
    check(style(d.body).backgroundColor===c.bg&&style(d.body).color===c.text,'body palette');
    check(style(d.querySelector('.site-header')).backgroundColor===c.bg,'header palette');
    check(style(d.querySelector('.site-footer')).backgroundColor===c.bg,'footer palette');
    for(const node of d.querySelectorAll('.site-nav a'))
      check(style(node).color===(node.hasAttribute('aria-current')?c.text:c.muted),'navigation palette');
    check(d.querySelector('meta[name="theme-color"]').content===(dark?'#0A0A0A':'#FFFFFF'),'browser theme color');
    for(const node of d.querySelectorAll('.project-card,.interest-card'))
      check(style(node).backgroundColor===c.surface,'card palette');
    for(const node of d.querySelectorAll('.polaroid'))
      check(style(node).backgroundColor===c.bg&&style(node).color===c.text,'polaroid palette');
    for(const node of d.querySelectorAll('.button:not(.button-primary)'))
      check(style(node).color===c.text&&style(node).borderTopColor===c.text,'outline button palette');
    for(const node of d.querySelectorAll('.button-primary'))
      check(style(node).backgroundColor===c.text&&style(node).color===(dark?'rgb(17, 17, 17)':c.bg),'primary button palette');
    const receipt=d.querySelector('.receipt');
    if(receipt) {
      check(style(receipt).backgroundColor==='rgb(245, 245, 244)'&&style(receipt).color==='rgb(17, 17, 17)','receipt is not light paper');
      check(style(d.querySelector('.receipt-barcode span')).backgroundColor==='rgb(17, 17, 17)','receipt barcode');
    }
    const moon=d.querySelector('.orbit-moon');
    if(moon) {
      check(moon.getAttribute('aria-label')==='Toggle dark mode'&&moon.getAttribute('aria-pressed')===String(dark),'moon accessibility state');
      check(d.querySelector('#moon-hint').textContent===(dark?'Tap the moon to go back':'Tap the moon'),'moon hint');
      check(style(d.querySelector('.orbit-footer')).backgroundColor==='rgb(11, 11, 11)','moon band changed palette');
      check(style(moon).borderRadius==='50%'&&parseFloat(style(moon).borderTopWidth)>0,'moon circle');
      check(style(moon).animationName===(reduced?'none':'moon-orbit'),'orbit motion preference');
      const laptop=d.querySelector('[data-hero-file="laptop.png"] img');
      check(dark?style(laptop).filter.includes('255, 255, 255, 0.4'):!style(laptop).filter.includes('255, 255, 255'),'laptop outline');
    }
  }
  function geometry(d) {
    return [...d.querySelectorAll('.hero,.hero-copy,.hero-name-line,.hero-object img,img.hero-object,.polaroid-panel,.stage,.polaroid')]
      .map(e=>{const r=e.getBoundingClientRect();return [r.left,r.top,r.width,r.height]});
  }
  try {
    for(const width of [360,1280])for(const pref of [null,'dark','light','invalid','blocked']) {
      const selected=(reduced||!([null,'dark'].includes(pref)))?['index.html']:pages;
      for(const page of selected) {
        const {f,d,w}=await frame(page,pref,width);
        try {
          const dark=pref==='dark';
          check(w.__themeBefore.dark===dark&&w.__themeBefore.meta===(dark?'#0A0A0A':'#FFFFFF'),'theme not applied before styles');
          appearance(d,w,dark);
          check(d.documentElement.scrollWidth<=width,'horizontal overflow');
          if(page==='index.html') {
            const before=geometry(d),otherFilters=[...d.querySelectorAll('.hero-object:not([data-hero-file="laptop.png"]) img,img.hero-object')].map(e=>w.getComputedStyle(e).filter);
            const moon=d.querySelector('.orbit-moon');moon.click();
            settleColors(d);
            appearance(d,w,!dark);
            const after=geometry(d);
            check(before.every((r,i)=>r.every((n,j)=>Math.abs(n-after[i][j])<.1)),'theme changed hero or polaroid geometry');
            check(JSON.stringify(otherFilters)===JSON.stringify([...d.querySelectorAll('.hero-object:not([data-hero-file="laptop.png"]) img,img.hero-object')].map(e=>w.getComputedStyle(e).filter)),'other hero images changed');
            if(pref!=='blocked')check(localStorage.getItem('portfolio-theme')===(!dark?'dark':'light'),'preference not saved');
            moon.click();
            settleColors(d);
            appearance(d,w,dark);
            if(pref==='blocked')check(localStorage.getItem('portfolio-theme')==='dark','blocked storage unexpectedly changed');
          }
          if(page==='gallery.html') {
            check(w.getComputedStyle(d.querySelector('.gallery-entry')).backgroundColor===colors(dark).bg,'gallery entry palette');
            d.querySelector('[data-gallery-shutter]')?.click();
            await until(()=>d.querySelector('.gallery-entry').hidden,'gallery entrance');
            await until(()=>d.querySelector('[data-gallery-grid]').getAttribute('aria-busy')==='false','gallery data');
            d.querySelector('.gallery-photo').click();
            await until(()=>d.querySelector('.gallery-lightbox:not([hidden])'),'gallery lightbox');
            check(w.getComputedStyle(d.querySelector('.gallery-lightbox')).backgroundColor===colors(dark).surface,'lightbox palette');
            check(w.getComputedStyle(d.querySelector('.lightbox-button')).color===colors(dark).text,'lightbox control palette');
          }
          check(!w.__themeErrors.length,'theme script error: '+JSON.stringify(w.__themeErrors));
          report.push({page,width,pref,reduced,failures:[]});
        }catch(error){throw new Error(JSON.stringify({page,width,pref,reduced,error:error.message}))}
        finally{f.remove()}
      }
    }
    const {f,d,w}=await frame('index.html',null,1280);
    try {
      localStorage.setItem('portfolio-theme','dark');
      await until(()=>d.documentElement.dataset.theme==='dark','cross-document storage event');
      check(d.querySelector('.orbit-moon').getAttribute('aria-pressed')==='true','storage event aria state');
      localStorage.removeItem('portfolio-theme');
      await until(()=>!d.documentElement.hasAttribute('data-theme'),'preference removal');
      d.querySelector('.orbit-moon').click();
      const loaded=new Promise(r=>f.onload=r);
      f.src='/experience.html';f.removeAttribute('srcdoc');await loaded;
      check(f.contentDocument.documentElement.dataset.theme==='dark','real navigation lost dark mode');
      check(f.contentWindow.getComputedStyle(f.contentDocument.querySelector('.receipt')).backgroundColor==='rgb(245, 245, 244)','navigation receipt paper');
      report.push({mode:'storage sync and real navigation',reduced,failures:[]});
    }finally{f.remove()}
    return report;
  }finally{
    if(saved===null)localStorage.removeItem('portfolio-theme');else localStorage.setItem('portfolio-theme',saved);
    window.dispatchEvent(new StorageEvent('storage',{key:'portfolio-theme',newValue:saved}));
    if(intro===null)sessionStorage.removeItem('hero-intro-seen');else sessionStorage.setItem('hero-intro-seen',intro);
  }
})()
"""


def keyboard_check(browser):
    try:
        browser.evaluate(r"""(async()=>{
          const state=window.__moonKeyboard={saved:localStorage.getItem('portfolio-theme'),intro:sessionStorage.getItem('hero-intro-seen')};
          localStorage.removeItem('portfolio-theme');
          const f=state.frame=document.createElement('iframe');
          f.style.cssText='position:fixed;left:0;top:0;width:800px;height:880px;border:0;z-index:10000';
          const loaded=new Promise(r=>f.onload=r);f.src='/index.html';document.body.append(f);
          let timer;
          try{await Promise.race([(async()=>{await loaded;await f.contentDocument.fonts.ready})(),
            new Promise((_,reject)=>timer=setTimeout(()=>reject(new Error('Timeout: keyboard fixture')),8000))])}
          finally{clearTimeout(timer)}
          f.contentWindow.focus();
          const moon=f.contentDocument.querySelector('.orbit-moon');
          moon.scrollIntoView({block:'center',behavior:'instant'});moon.focus();
          return true;
        })()""")
        for key, code, number, text in (("Enter", "Enter", 13, "\r"), (" ", "Space", 32, " ")):
            event = {"key": key, "code": code, "windowsVirtualKeyCode": number, "nativeVirtualKeyCode": number}
            browser.call("Input.dispatchKeyEvent", {"type": "keyDown", "text": text, "unmodifiedText": text, **event})
            if code == "Space":
                assert browser.evaluate("window.__moonKeyboard.frame.contentDocument.documentElement.dataset.theme==='dark'"), "Space activated before key release"
            browser.call("Input.dispatchKeyEvent", {"type": "keyUp", **event})
            dark = code == "Enter"
            state = browser.evaluate(r"""(()=>{
              const f=window.__moonKeyboard.frame,d=f.contentDocument,w=f.contentWindow,moon=d.querySelector('.orbit-moon'),style=w.getComputedStyle(moon);
              return {dark:d.documentElement.dataset.theme==='dark',pressed:moon.getAttribute('aria-pressed'),
                saved:localStorage.getItem('portfolio-theme'),focus:moon.matches(':focus-visible'),
                outline:parseFloat(style.outlineWidth)>=1&&style.outlineStyle==='solid',paused:style.animationPlayState==='paused'};
            })()""")
            assert state == {"dark": dark, "pressed": str(dark).lower(), "saved": "dark" if dark else "light",
                             "focus": True, "outline": True, "paused": True}, (key, state)
        return {"mode": "native Enter/Space activation and visible keyboard focus", "failures": []}
    finally:
        browser.evaluate(r"""(()=>{
          const s=window.__moonKeyboard;if(!s)return;
          s.frame?.remove();
          if(s.saved===null)localStorage.removeItem('portfolio-theme');else localStorage.setItem('portfolio-theme',s.saved);
          window.dispatchEvent(new StorageEvent('storage',{key:'portfolio-theme',newValue:s.saved}));
          if(s.intro===null)sessionStorage.removeItem('hero-intro-seen');else sessionStorage.setItem('hero-intro-seen',s.intro);
          delete window.__moonKeyboard;
        })()""")


def run_checks(target):
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    pages = [p.relative_to(root).as_posix() for p in list(root.glob("*.html")) + list((root / "projects").glob("*.html"))]
    browser = Browser()
    browser.socket.settimeout(100)
    try:
        browser.session = browser.call("Target.attachToTarget", {"targetId": target, "flatten": True}, browser=True)["sessionId"]
        if not browser.evaluate("location.origin === 'http://127.0.0.1:8000'"):
            raise RuntimeError("Select the owned local preview tab at http://127.0.0.1:8000.")
        results = []
        try:
            browser.call("Emulation.setFocusEmulationEnabled", {"enabled": True})
            browser.call("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 0, "y": 0})
            for reduced in (False, True):
                browser.call("Emulation.setEmulatedMedia", {"features": [
                    {"name": "prefers-reduced-motion", "value": "reduce" if reduced else "no-preference"},
                    {"name": "prefers-color-scheme", "value": "dark"},
                ]})
                results.extend(browser.evaluate(THEME.replace("__PAGES__", json.dumps(pages))))
                if not reduced:
                    results.append(keyboard_check(browser))
        finally:
            browser.call("Emulation.setEmulatedMedia", {"features": []})
            browser.call("Emulation.setFocusEmulationEnabled", {"enabled": False})
        return results
    finally:
        browser.socket.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, help="Owned local preview tab target ID")
    results = run_checks(parser.parse_args().target)
    print(json.dumps(results, indent=2))
    assert all(not case["failures"] for case in results)
    print("Rendered moon/theme checks passed.")
