(() => {
  const SETTINGS = {
    cardOffsetMultiplier: { desktop: 0.9, mobile: 0.6 },
    endRotations: { glove: -13, chess: 0, ski: 13 },
    endVerticalOffsets: { glove: 16, chess: -6, ski: 16 },
    fanWindow: { start: 0.15, end: 0.85 },
  };
  let wrapper, stage, motion, frame = 0, listening = false;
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
    const distance = wrapper.offsetHeight - window.innerHeight;
    const p = distance > 0 ? clamp(-wrapper.getBoundingClientRect().top / distance) : 0;
    setProgress(p);
  }

  function queueUpdate() {
    if (!frame) frame = requestAnimationFrame(update);
  }

  function configureMotion() {
    if (frame) cancelAnimationFrame(frame);
    frame = 0;
    if (listening) {
      window.removeEventListener("scroll", queueUpdate);
      window.removeEventListener("resize", queueUpdate);
      listening = false;
    }
    wrapper.classList.toggle("is-animated", !motion.matches);
    if (motion.matches) {
      setProgress(1);
      return;
    }
    window.addEventListener("scroll", queueUpdate, { passive: true });
    window.addEventListener("resize", queueUpdate);
    listening = true;
    update();
  }

  function init() {
    if (stage) return;
    wrapper = document.querySelector(".polaroids");
    const target = wrapper?.querySelector(".stage");
    if (!target) return;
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
  }

  window.AboutScene = { setProgress, init };
  init();
})();
