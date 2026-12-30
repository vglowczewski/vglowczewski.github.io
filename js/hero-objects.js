(() => {
  const objects = [
    { file: "laptop.png", alt: "Laptop, links to Projects", href: "projects.html", label: "Projects", left: 6, top: 14, width: 230, rotate: -4 },
    { file: "film_camera.png", alt: "Film camera, links to Gallery", href: "gallery.html", label: "Gallery", left: 78, top: 12, width: 170, rotate: 5 },
    { file: "pen.png", alt: "Pen, links to Experience", href: "experience.html", label: "Experience", left: 70, top: 80, width: 210, rotate: -12 },
    { file: "envelope.png", alt: "Envelope, links to Contact", href: "contact.html", label: "Contact", left: 12, top: 70, width: 170, rotate: 7 },
    { file: "croissant.png", alt: "", href: null, label: null, left: 30, top: 6, width: 170, rotate: -6 },
    { file: "record.png", alt: "", href: null, label: null, left: 61, top: 8, width: 130, rotate: 8 },
    { file: "matcha.png", alt: "", href: null, label: null, left: 93, top: 30, width: 70, rotate: 4 },
    { file: "headphones.png", alt: "", href: null, label: null, left: 80, top: 48, width: 135, rotate: -6 },
    { file: "succulent.png", alt: "", href: null, label: null, left: 2, top: 42, width: 110, rotate: -3 },
    { file: "book_stack.png", alt: "", href: null, label: null, left: 17, top: 46, width: 140, rotate: -2 },
    { file: "lemon.png", alt: "", href: null, label: null, left: 30, top: 80, width: 95, rotate: 12 },
    { file: "tea_cup.png", alt: "", href: null, label: null, left: 46, top: 74, width: 130, rotate: -5 },
  ];
  // Mobile left values anchor object centers. Desktop coordinates stay unchanged.
  const mobileObjects = {
    "laptop.png": { left: 25, top: 3, width: 140, rotate: -4 },
    "film_camera.png": { left: 75, top: 4, width: 100, rotate: 5 },
    "pen.png": { left: 25, top: 84, width: 140, rotate: -12 },
    "envelope.png": { left: 75, top: 82, width: 100, rotate: 7 },
    "croissant.png": { left: 50, top: 23, width: 85, rotate: -6 },
    "matcha.png": { left: 50, top: 64, width: 37, rotate: 4 },
  };
  const hero = document.querySelector(".hero");
  const copy = hero?.querySelector(".hero-copy");
  if (!copy) return;
  const mobile = window.matchMedia("(width < 700px)");
  const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const title = copy.querySelector("#hero-title"), bio = copy.querySelector(".hero-position");
  const letters = [...title.querySelectorAll(".hero-letter")];
  const timers = new Set();
  let caret, entering = false, seen = false;
  try {
    seen = sessionStorage.getItem("hero-intro-seen") === "1";
    sessionStorage.setItem("hero-intro-seen", "1");
  } catch { /* Storage restrictions must not prevent the hero from working. */ }
  entering = !seen && !motion.matches;
  if (entering) hero.classList.add("is-entering");

  const items = objects.map((config, index) => {
    const image = document.createElement("img");
    image.alt = config.alt;
    image.draggable = false;
    let node = image, visual, label;
    if (config.href) {
      node = document.createElement("a");
      node.className = "hero-object hero-object-link";
      node.href = config.href;
      node.setAttribute("aria-label", config.alt);
      node.draggable = false;
      visual = document.createElement("span");
      visual.className = "hero-object-image";
      visual.append(image);
      label = document.createElement("span");
      label.className = "hero-object-label";
      label.textContent = config.label;
      const content = document.createElement("span");
      content.className = "hero-object-content";
      content.append(visual, label);
      node.append(content);
    } else {
      node.className = "hero-object hero-object-decoration";
      node.setAttribute("aria-hidden", "true");
    }
    node.dataset.heroFile = config.file;
    node.hidden = true;
    node.style.setProperty("--hero-delay", `${index * 60}ms`);
    const initial = mobile.matches ? mobileObjects[config.file] || config : config;
    node.style.setProperty("--hero-rotate", `${initial.rotate}deg`);
    const item = { config, node, image, visual, label, position: null };
    if (config.href) enableDrag(item);
    image.addEventListener("load", layout);
    image.src = `assets/images/hero/${config.file}`;
    hero.append(node);
    return item;
  });

  function layout() {
    const area = hero.getBoundingClientRect(), text = copy.getBoundingClientRect();
    const compact = area.width < 1200 || area.height < 600;
    let visibleIndex = 0;
    items.forEach((item, index) => {
      const { config, node, image, visual, label } = item;
      const placement = mobile.matches ? mobileObjects[config.file] : config;
      node.hidden = !image.naturalWidth || !placement;
      if (node.hidden) return;
      node.style.setProperty("--hero-delay", `${visibleIndex++ * 60}ms`);
      const angle = Math.abs(placement.rotate) * Math.PI / 180;
      const ratio = image.naturalHeight / image.naturalWidth;
      const rotatedWidth = Math.cos(angle) + ratio * Math.sin(angle);
      const rotatedHeight = Math.sin(angle) + ratio * Math.cos(angle);
      const labelHeight = label ? label.getBoundingClientRect().height + 8 : 0;
      let width = Math.min(placement.width, image.naturalWidth);
      let left = placement.left / 100 * area.width, top = placement.top / 100 * area.height;
      if (mobile.matches) {
        const croissantTop = mobileObjects["croissant.png"].top / 100 * area.height;
        if (index < 2) {
          width = Math.min(width, (croissantTop - 12 - top - labelHeight) / rotatedHeight);
        } else if (config.file === "croissant.png") {
          width = Math.min(width, (text.top - area.top - 18 - top) / rotatedHeight);
        }
        width = Math.max(1, width);
        left -= width / 2;
      } else if (compact) {
        // Two rows above and two below the text, derived from the same config.
        const upper = index < 6, slot = index % 6;
        const start = upper ? 12 : text.bottom - area.top + 18;
        const end = upper ? text.top - area.top - 18 : area.height - 12;
        const cellWidth = area.width / 3, cellHeight = (end - start) / 2;
        width = Math.max(1, Math.min(width, (cellWidth - 24) / rotatedWidth,
          (cellHeight - labelHeight - 12) / rotatedHeight));
        left = (slot % 3 + .5) * cellWidth - width / 2;
        const height = width * rotatedHeight + labelHeight;
        top = start + Math.floor(slot / 3) * cellHeight + (cellHeight - height) / 2;
        if (!label) top += (width * rotatedHeight - width * ratio) / 2;
      }
      const hoverAngle = Math.abs(placement.rotate + 2) * Math.PI / 180;
      const hoverWidth = width * (Math.cos(hoverAngle) + ratio * Math.sin(hoverAngle));
      const hoverHeight = width * (Math.sin(hoverAngle) + ratio * Math.cos(hoverAngle));
      const extraX = (Math.max(width * rotatedWidth, label ? hoverWidth : 0,
        label ? label.getBoundingClientRect().width : 0) - width) / 2;
      const extraY = label ? 0 : (width * rotatedHeight - width * ratio) / 2;
      const hoverTop = label ? 6 + Math.max(0, (hoverHeight - width * rotatedHeight) / 2) : extraY;
      item.bounds = {
        minX: 12 + extraX, maxX: area.width - 12 - width - extraX,
        minY: 12 + hoverTop,
        maxY: area.height - 12 - width * rotatedHeight - labelHeight + extraY,
      };
      node.style.width = `${width}px`;
      node.style.setProperty("--hero-rotate", `${placement.rotate}deg`);
      if (visual) visual.style.height = `${width * rotatedHeight}px`;
      if (item.position) {
        left = item.position.left * area.width;
        top = item.position.top * area.height;
      }
      place(item, left, top, !!item.position);
    });
    positionCaret();
  }

  function place(item, left, top, remember) {
    const { bounds, node } = item;
    const { width, height } = hero.getBoundingClientRect();
    left = Math.max(bounds.minX, Math.min(left, bounds.maxX));
    top = Math.max(bounds.minY, Math.min(top, bounds.maxY));
    node.style.left = `${left / width * 100}%`;
    node.style.top = `${top / height * 100}%`;
    if (remember) item.position = { left: left / width, top: top / height };
  }

  function enableDrag(item) {
    const { node } = item;
    let active = null, suppressClick = false;
    node.addEventListener("focus", () => node.classList.add("is-interacting"));
    node.addEventListener("pointerdown", event => {
      if (event.button !== 0 || !event.isPrimary || active) return;
      suppressClick = false;
      node.classList.add("is-interacting");
      active = { id: event.pointerId, x: event.clientX, y: event.clientY,
        left: node.offsetLeft, top: node.offsetTop, dragged: false };
      node.setPointerCapture(event.pointerId);
    });
    function move(event) {
      if (!active || active.id !== event.pointerId) return;
      const dx = event.clientX - active.x, dy = event.clientY - active.y;
      if (Math.hypot(dx, dy) >= 6) active.dragged = true;
      if (!active.dragged) return;
      event.preventDefault();
      node.classList.add("is-dragging");
      place(item, active.left + dx, active.top + dy, true);
    }
    function end(event) {
      if (!active || active.id !== event.pointerId) return;
      if (event.type === "pointerup") move(event);
      suppressClick = active.dragged;
      active = null;
      node.classList.remove("is-dragging");
      if (node.hasPointerCapture(event.pointerId)) node.releasePointerCapture(event.pointerId);
    }
    node.addEventListener("pointermove", move, { passive: false });
    node.addEventListener("pointerup", end);
    node.addEventListener("pointercancel", end);
    node.addEventListener("lostpointercapture", end);
    node.addEventListener("click", event => {
      if (!suppressClick || event.detail === 0) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      suppressClick = false;
    }, true);
  }

  function later(callback, delay) {
    const timer = setTimeout(() => { timers.delete(timer); callback(); }, delay);
    timers.add(timer);
  }
  function positionCaret() {
    if (!caret) return;
    const visible = title.querySelectorAll(".hero-letter.is-visible");
    const letter = visible[visible.length - 1] || letters[0];
    caret.style.left = `${letter.offsetLeft + (visible.length ? letter.offsetWidth : 0)}px`;
  }
  function finishEntrance() {
    timers.forEach(clearTimeout);
    timers.clear();
    entering = false;
    hero.classList.remove("is-entering", "is-playing");
    caret?.remove();
    caret = null;
  }
  function startEntrance() {
    if (!entering || motion.matches) { finishEntrance(); return; }
    hero.classList.add("is-playing");
    caret = document.createElement("span");
    caret.className = "hero-caret";
    caret.setAttribute("aria-hidden", "true");
    title.append(caret);
    positionCaret();
    letters.forEach((letter, index) => later(() => {
      letter.classList.add("is-visible");
      positionCaret();
      if (index === letters.length - 1) {
        bio.classList.add("is-visible");
        later(() => {
          caret.classList.add("is-fading");
          later(finishEntrance, 300);
        }, 2000);
      }
    }, 250 + index * 90));
  }
  window.addEventListener("resize", layout);
  if ("ResizeObserver" in window) {
    const observer = new ResizeObserver(layout);
    observer.observe(hero);
    observer.observe(copy);
  }
  document.fonts?.ready.then(layout);
  motion.addEventListener("change", () => { if (motion.matches) finishEntrance(); });
  window.addEventListener("pageshow", event => { if (event.persisted) finishEntrance(); });
  if (document.readyState === "complete") startEntrance();
  else window.addEventListener("load", startEntrance, { once: true });
})();
