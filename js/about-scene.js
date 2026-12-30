(() => {
  const SETTINGS = {
    cardOffsetMultiplier: { desktop: 0.9, mobile: 0.6 },
    endRotations: { glove: -13, chess: 0, ski: 13 },
    endVerticalOffsets: { glove: 16, chess: -6, ski: 16 },
    fanWindow: { start: 0.15, end: 0.85 },
  };
  let runway, wrapper, grid, panel, pin, stage, motion;
  let frame = 0, listening = false, pinTop = 0;
  const clamp = value => Math.max(0, Math.min(1, value));

  function setProgress(p) {
    if (!stage) return;
    const progress = clamp(Number(p) || 0);
    const t = clamp((progress - SETTINGS.fanWindow.start) /
      (SETTINGS.fanWindow.end - SETTINGS.fanWindow.start));
    const q = motion.matches ? 1 : t * t * (3 - 2 * t);
    stage.style.setProperty("--q", String(q));
    stage.classList.toggle("is-fanned", q === 1);
  }

  function update() {
    frame = 0;
    const distance = wrapper.offsetHeight - pin.offsetHeight;
    const p = distance > 0 ? clamp((pinTop - wrapper.getBoundingClientRect().top) / distance) : 0;
    setProgress(p);
  }

  function measure() {
    // Pin both columns when they fit; never trap unreadable text on a small screen.
    runway.classList.remove("is-panel-only");
    const panelOnly = window.matchMedia("(width < 700px)").matches ||
      grid.getBoundingClientRect().height > window.innerHeight;
    runway.classList.toggle("is-panel-only", panelOnly);
    pin = panelOnly ? panel : grid;
    wrapper = panelOnly ? panel.parentElement : runway;
    const height = pin.getBoundingClientRect().height;
    pinTop = Math.max(0, (window.innerHeight - height) / 2);
    runway.style.setProperty("--about-pin-height", `${height}px`);
    runway.style.setProperty("--about-pin-top", `${pinTop}px`);
  }

  function queueUpdate() {
    if (!frame) frame = requestAnimationFrame(update);
  }

  function resize() {
    measure();
    queueUpdate();
  }

  function configureMotion() {
    if (frame) cancelAnimationFrame(frame);
    frame = 0;
    if (listening) {
      window.removeEventListener("scroll", queueUpdate);
      window.removeEventListener("resize", resize);
      listening = false;
    }
    runway.classList.toggle("is-animated", !motion.matches);
    if (motion.matches) {
      runway.classList.remove("is-panel-only");
      setProgress(1);
      return;
    }
    measure();
    window.addEventListener("scroll", queueUpdate, { passive: true });
    window.addEventListener("resize", resize);
    listening = true;
    update();
  }

  function init() {
    if (stage) return;
    const polaroids = document.querySelector(".polaroids");
    runway = polaroids?.closest(".about-runway");
    grid = runway?.querySelector(".about-grid");
    panel = polaroids?.querySelector(".polaroid-panel");
    const target = panel?.querySelector(".stage");
    if (!target || !grid) return;
    stage = target;
    motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    stage.style.setProperty("--desktop-offset", SETTINGS.cardOffsetMultiplier.desktop);
    stage.style.setProperty("--mobile-offset", SETTINGS.cardOffsetMultiplier.mobile);
    for (const name of ["glove", "chess", "ski"]) {
      stage.style.setProperty(`--${name}-rotation`, `${SETTINGS.endRotations[name]}deg`);
      stage.style.setProperty(`--${name}-y`, `${SETTINGS.endVerticalOffsets[name]}px`);
    }
    motion.addEventListener("change", configureMotion);
    configureMotion();
    document.fonts.ready.then(() => {
      if (!motion.matches) resize();
    });
  }

  window.AboutScene = { setProgress, init };
  init();
})();
