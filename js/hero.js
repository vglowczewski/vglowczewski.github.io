(() => {
  const cluster = document.querySelector(".hero-art");
  if (!cluster) return;
  const cutouts = [...cluster.querySelectorAll("[data-drag-cutout]")];
  const positions = new Map(cutouts.map(cutout => [cutout, { x: 0, y: 0 }]));
  const suppressedClicks = new WeakSet();
  let active;
  let layer = 10;

  function move(cutout, x, y) {
    positions.set(cutout, { x, y });
    cutout.style.setProperty("--drag-x", `${x}px`);
    cutout.style.setProperty("--drag-y", `${y}px`);
  }
  function bounds(cutout) {
    cutout.getAnimations({ subtree: true }).forEach(animation => {
      if (animation.effect?.getTiming().iterations !== Infinity) animation.finish();
    });
    const area = cluster.getBoundingClientRect();
    const item = cutout.getBoundingClientRect();
    const origin = positions.get(cutout);
    return {
      left: origin.x + area.left - item.left + 5,
      right: origin.x + area.right - item.right - 5,
      top: origin.y + area.top - item.top + 5,
      bottom: origin.y + area.bottom - item.bottom - 5,
    };
  }
  const clamp = (value, low, high) => Math.max(Math.min(low, high), Math.min(Math.max(low, high), value));

  function finish() {
    if (!active) return;
    const { cutout, pointerId, dragged } = active;
    active = null;
    cutout.classList.remove("is-dragging");
    if (dragged) {
      // The browser dispatches the pointer-generated click after pointerup.
      suppressedClicks.add(cutout);
      setTimeout(() => suppressedClicks.delete(cutout), 0);
    }
    if (cutout.hasPointerCapture(pointerId)) cutout.releasePointerCapture(pointerId);
  }
  cutouts.forEach(cutout => {
    cutout.draggable = false;
    cutout.addEventListener("dragstart", event => event.preventDefault());
    cutout.addEventListener("pointerdown", event => {
      if (active || event.button !== 0 || event.isPrimary === false) return;
      suppressedClicks.delete(cutout);
      active = {
        cutout, pointerId: event.pointerId, dragged: false,
        clientX: event.clientX, clientY: event.clientY,
        origin: positions.get(cutout), bounds: bounds(cutout),
      };
    });
    cutout.addEventListener("click", event => {
      if (!suppressedClicks.has(cutout)) return;
      event.preventDefault();
      event.stopImmediatePropagation();
    }, true);
    cutout.addEventListener("lostpointercapture", event => {
      if (active?.pointerId === event.pointerId) finish();
    });
    cutout.addEventListener("keydown", event => {
      if (event.altKey || event.ctrlKey || event.metaKey) return;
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
      move(cutout, clamp(origin.x + direction[0] * step, limit.left, limit.right),
        clamp(origin.y + direction[1] * step, limit.top, limit.bottom));
    });
  });
  document.addEventListener("pointermove", event => {
    if (!active || active.pointerId !== event.pointerId) return;
    const dx = event.clientX - active.clientX, dy = event.clientY - active.clientY;
    if (!active.dragged && Math.hypot(dx, dy) < 6) return;
    if (!active.dragged) {
      active.dragged = true;
      active.cutout.style.zIndex = String(++layer);
      active.cutout.classList.add("is-dragging");
      if (active.cutout.matches("a")) active.cutout.focus({ preventScroll: true });
      try { active.cutout.setPointerCapture(event.pointerId); } catch { /* Document listeners are the fallback. */ }
    }
    if (event.cancelable) event.preventDefault();
    const { cutout, origin, bounds: limit } = active;
    move(cutout, clamp(origin.x + dx, limit.left, limit.right), clamp(origin.y + dy, limit.top, limit.bottom));
  }, { passive: false });
  for (const type of ["pointerup", "pointercancel"]) {
    document.addEventListener(type, event => {
      if (active?.pointerId === event.pointerId) finish();
    });
  }
  window.addEventListener("blur", finish);
  window.addEventListener("resize", () => {
    finish();
    cutouts.forEach(cutout => move(cutout, 0, 0));
  });
})();
