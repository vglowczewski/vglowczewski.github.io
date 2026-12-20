(() => {
  const root = document.documentElement;
  const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const sessionKey = "gallery-intro-seen";
  let state = "ready";
  let failed = false;
  let observer;
  let flashTimer;
  let fadeTimer;
  let watchdog;
  let gate;
  let main;
  let footer;
  let shutter;
  let flash;
  const inView = new Set();

  function disableDevelopment() {
    observer?.disconnect();
    inView.clear();
    root.classList.remove("gallery-develop");
  }

  function develop(photo) {
    if (!photo) return;
    photo.classList.add("is-developed");
    observer?.unobserve(photo);
    inView.delete(photo);
  }

  function refresh() {
    if (failed || motion.matches || state !== "ready" || !("IntersectionObserver" in window)) return;
    observer?.disconnect();
    inView.clear();
    observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) {
          inView.delete(entry.target);
          return;
        }
        inView.add(entry.target);
        const image = entry.target.querySelector("img");
        if (image?.complete) develop(entry.target);
      });
    }, { threshold: 0.08 });
    root.classList.add("gallery-develop");
    document.querySelectorAll(".gallery-photo:not(.is-developed)").forEach(photo => observer.observe(photo));
  }

  function showContent(focus = false) {
    clearTimeout(watchdog);
    clearTimeout(flashTimer);
    clearTimeout(fadeTimer);
    state = "ready";
    root.classList.remove("gallery-entry-pending");
    document.body?.classList.remove("gallery-entry-active");
    (main || document.querySelector("#main"))?.removeAttribute("hidden");
    (footer || document.querySelector(".site-footer"))?.removeAttribute("hidden");
    if (gate) gate.hidden = true;
    if (flash) flash.hidden = true;
    const skip = document.querySelector(".skip-link");
    if (skip) skip.href = "#main";
    refresh();
    if (focus) document.querySelector("#page-title")?.focus({ preventScroll: true });
  }

  function failOpen() {
    failed = true;
    disableDevelopment();
    showContent(Boolean(shutter && document.activeElement === shutter));
  }

  function snap() {
    if (state !== "intro") return;
    if (motion.matches) {
      showContent(true);
      return;
    }
    state = "flash";
    shutter.disabled = true;
    flash.hidden = false;
    flashTimer = window.setTimeout(() => {
      flash.hidden = true;
      state = "ready";
      main.hidden = false;
      footer.hidden = false;
      gate.classList.add("is-leaving");
      refresh();
      fadeTimer = window.setTimeout(() => showContent(true), 220);
    }, 120);
  }

  function initialize() {
    try {
      gate = document.querySelector("[data-gallery-entry]");
      main = document.querySelector("#main");
      footer = document.querySelector(".site-footer");
      shutter = document.querySelector("[data-gallery-shutter]");
      flash = document.querySelector("[data-gallery-flash]");
      const grid = document.querySelector("[data-gallery-grid]");
      if (!gate || !main || !footer || !shutter || !flash || !grid) {
        failOpen();
        return;
      }
      shutter.addEventListener("click", snap);
      grid.addEventListener("load", event => {
        const photo = event.target.closest(".gallery-photo");
        if (inView.has(photo)) develop(photo);
      }, true);
      grid.addEventListener("error", event => develop(event.target.closest(".gallery-photo")), true);
      motion.addEventListener("change", () => {
        if (!motion.matches) return;
        disableDevelopment();
        showContent(Boolean(shutter && document.activeElement === shutter));
      });
      if (state !== "pending" || failed || motion.matches) {
        showContent();
        return;
      }
      // Mark an appearance, not just a click, so navigating away also counts.
      sessionStorage.setItem(sessionKey, "1");
      main.hidden = true;
      footer.hidden = true;
      gate.hidden = false;
      state = "intro";
      document.body.classList.add("gallery-entry-active");
      root.classList.remove("gallery-entry-pending");
      document.querySelector(".skip-link").href = "#gallery-shutter";
      clearTimeout(watchdog);
    } catch {
      failOpen();
    }
  }

  window.galleryExperience = { refresh, failOpen };
  window.addEventListener("error", event => {
    if (event instanceof ErrorEvent || event.target?.tagName === "SCRIPT") failOpen();
  }, true);
  window.addEventListener("unhandledrejection", failOpen);
  window.addEventListener("pageshow", event => {
    if (event.persisted) showContent();
  });
  document.addEventListener("DOMContentLoaded", initialize, { once: true });
  try {
    if (!motion.matches && sessionStorage.getItem(sessionKey) !== "1") {
      // Fail open even if a later script prevents normal initialization.
      watchdog = window.setTimeout(failOpen, 2000);
      state = "pending";
      root.classList.add("gallery-entry-pending");
    }
  } catch {
    // Storage-blocked browsers get the normal, immediately available gallery.
    failOpen();
  }
})();
