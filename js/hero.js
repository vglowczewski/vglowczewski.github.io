(() => {
  const cluster = document.querySelector(".hero-art");
  if (!cluster) return;
  const cutouts = [...cluster.querySelectorAll("[data-drag-cutout]")];
  const desktop = window.matchMedia("(min-width: 1000px)");
  const positions = new Map(cutouts.map(cutout => [cutout, { x: 0, y: 0 }]));
  let active = null;
  let layer = 10;

  function move(cutout, x, y) {
    positions.set(cutout, { x, y });
    cutout.style.setProperty("--drag-x", `${x}px`);
    cutout.style.setProperty("--drag-y", `${y}px`);
  }

  function bounds(cutout) {
    cutout.getAnimations().forEach(animation => animation.finish());
    const area = cluster.getBoundingClientRect();
    const item = cutout.getBoundingClientRect();
    const origin = positions.get(cutout);
    return {
      left: origin.x + area.left - item.left + 12,
      right: origin.x + area.right - item.right - 12,
      top: origin.y + area.top - item.top + 12,
      bottom: origin.y + area.bottom - item.bottom - 12,
    };
  }

  function within(value, low, high) {
    return Math.max(Math.min(low, high), Math.min(Math.max(low, high), value));
  }

  function finish() {
    if (!active) return;
    const { cutout, pointerId } = active;
    active = null;
    cutout.classList.remove("is-dragging");
    if (cutout.hasPointerCapture(pointerId)) cutout.releasePointerCapture(pointerId);
  }

  cutouts.forEach(cutout => {
    cutout.addEventListener("pointerdown", event => {
      if (!desktop.matches || active || (event.pointerType === "mouse" && event.button !== 0)) return;
      event.preventDefault();
      active = {
        cutout, pointerId: event.pointerId,
        clientX: event.clientX, clientY: event.clientY,
        origin: positions.get(cutout), bounds: bounds(cutout),
      };
      cutout.style.zIndex = String(++layer);
      cutout.classList.add("is-dragging");
      cutout.focus({ preventScroll: true });
      // Document listeners remain a fallback if capture is unavailable.
      try { cutout.setPointerCapture(event.pointerId); } catch { /* No capture support. */ }
    });
    cutout.addEventListener("lostpointercapture", event => {
      if (active?.pointerId === event.pointerId) finish();
    });
    cutout.addEventListener("keydown", event => {
      if (!desktop.matches) return;
      if (event.key === "Escape" || event.key === "Home") {
        event.preventDefault();
        finish();
        move(cutout, 0, 0);
        return;
      }
      const directions = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
      const direction = directions[event.key];
      if (!direction) return;
      event.preventDefault();
      const origin = positions.get(cutout);
      const limit = bounds(cutout);
      const step = event.shiftKey ? 36 : 12;
      cutout.style.zIndex = String(++layer);
      move(cutout, within(origin.x + direction[0] * step, limit.left, limit.right),
        within(origin.y + direction[1] * step, limit.top, limit.bottom));
    });
  });

  document.addEventListener("pointermove", event => {
    if (!active || active.pointerId !== event.pointerId) return;
    const { cutout, origin, bounds: limit, clientX, clientY } = active;
    move(cutout, within(origin.x + event.clientX - clientX, limit.left, limit.right),
      within(origin.y + event.clientY - clientY, limit.top, limit.bottom));
  });
  for (const type of ["pointerup", "pointercancel"]) {
    document.addEventListener(type, event => {
      if (active?.pointerId === event.pointerId) finish();
    });
  }
  window.addEventListener("blur", finish);
  function reset() {
    finish();
    cutouts.forEach(cutout => {
      cutout.disabled = !desktop.matches;
      move(cutout, 0, 0);
    });
  }
  desktop.addEventListener("change", reset);
  window.addEventListener("resize", reset);
  reset();
})();
