(() => {
  const objects = [
    { file: "laptop.png", alt: "Laptop, links to Projects", href: "projects.html", label: "Projects", left: 13.1944444444, top: 17.698019802, width: 225, rotate: 4 },
    { file: "film_camera.png", alt: "Film camera, links to Gallery", href: "gallery.html", label: "Gallery", left: 80.5555555556, top: 15.8415841584, width: 190, rotate: -5 },
    { file: "envelope.png", alt: "Envelope, links to Contact", href: "contact.html", label: "Contact", left: 13.8888888889, top: 70.297029703, width: 160, rotate: -7 },
    { file: "pen.png", alt: "Pen, links to Experience", href: "experience.html", label: "Experience", left: 81.9444444444, top: 74.0099009901, width: 220, rotate: -8 },
    { file: "iced_coffee.png", alt: "", href: null, label: null, left: 11.1111111111, top: 46.7821782178, width: 80, rotate: 4 },
    { file: "croissant.png", alt: "", href: null, label: null, left: 89.5833333333, top: 47.400990099, width: 118, rotate: 18 },
  ];
  // Centers are percentages of the 1440 x 808 hero, below its 72px header.
  // Intrinsic dimensions reserve mobile grid space before the PNGs load.
  const imageSizes = {
    "laptop.png": [405, 251], "film_camera.png": [390, 255],
    "envelope.png": [257, 133], "pen.png": [389, 43],
    "iced_coffee.png": [254, 480], "croissant.png": [480, 353],
  };
  const hero = document.querySelector(".hero");
  const copy = hero?.querySelector(".hero-copy");
  if (!copy) return;
  // Resolve the initial viewport before choosing rotations in an embedded preview.
  hero.getBoundingClientRect();
  const mobile = window.matchMedia("(width < 700px)");
  const rotationFor = config => mobile.matches ? Math.max(-5, Math.min(5, config.rotate)) : config.rotate;
  const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const root = document.documentElement;
  const title = copy.querySelector("#hero-title"), bio = copy.querySelector(".hero-position");
  const actions = copy.querySelector(".hero-actions");
  const letters = [...title.querySelectorAll(".hero-letter")];
  const timers = new Set();
  let seen = root.classList.contains("hero-seen");
  try { seen ||= sessionStorage.getItem("hero-intro-seen") === "1"; } catch {}
  let caret, entering = !seen && !motion.matches;
  if (entering) {
    root.classList.add("hero-animate");
    hero.classList.add("is-entering");
  }
  hero.style.setProperty("--hero-objects-start", `${250 + (letters.length - 1) * 90 * 0.6}ms`);
  const linkedGrid = document.createElement("div"), decorations = document.createElement("div");
  linkedGrid.className = "hero-linked-grid";
  decorations.className = "hero-decorations";
  hero.append(linkedGrid, decorations);

  const items = objects.map((config, index) => {
    const image = document.createElement("img");
    image.alt = config.alt;
    image.draggable = false;
    [image.width, image.height] = imageSizes[config.file];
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
    node.style.setProperty("--hero-rotate", `${rotationFor(config)}deg`);
    const slot = document.createElement("div");
    slot.className = "hero-object-slot";
    slot.append(node);
    const item = { config, node, image, visual, label, slot, position: null };
    if (config.href) enableDrag(item);
    image.addEventListener("load", layout);
    image.src = `assets/images/hero/${config.file}`;
    (config.href ? linkedGrid : decorations).append(slot);
    return item;
  });

  function layout() {
    const widthScale = Math.max(0.6, Math.min(1, window.innerWidth / 1440));
    const tablet = window.innerWidth >= 700 && window.innerWidth <= 1000;
    let visibleIndex = 0;
    items.forEach(item => {
      const { config, node, image, visual, label, slot } = item;
      node.hidden = slot.hidden = tablet && !config.href;
      if (node.hidden) return;
      node.style.setProperty("--hero-delay", `${visibleIndex++ * 60}ms`);
      const rotate = rotationFor(config);
      const hoverRotate = mobile.matches ? Math.max(-5, Math.min(5, rotate + 2)) : rotate + 2;
      const angle = Math.abs(rotate) * Math.PI / 180;
      const nativeWidth = image.naturalWidth || imageSizes[config.file][0];
      const ratio = (image.naturalHeight || imageSizes[config.file][1]) / nativeWidth;
      const rotatedWidth = Math.cos(angle) + ratio * Math.sin(angle);
      const rotatedHeight = Math.sin(angle) + ratio * Math.cos(angle);
      const labelHeight = label ? label.getBoundingClientRect().height + 20 : 0;
      const width = Math.min(config.width * widthScale, nativeWidth);
      const hoverAngle = Math.abs(hoverRotate) * Math.PI / 180;
      const hoverWidth = width * (Math.cos(hoverAngle) + ratio * Math.sin(hoverAngle));
      const hoverHeight = width * (Math.sin(hoverAngle) + ratio * Math.cos(hoverAngle));
      const extraX = (Math.max(width * rotatedWidth, label ? hoverWidth : 0,
        label ? label.getBoundingClientRect().width : 0) - width) / 2;
      const extraY = label ? 0 : (width * rotatedHeight - width * ratio) / 2;
      const hoverTop = label ? 6 + Math.max(0, (hoverHeight - width * rotatedHeight) / 2) : extraY;
      node.style.width = `${width}px`;
      node.style.setProperty("--hero-rotate", `${rotate}deg`);
      node.style.setProperty("--hero-hover-rotate", `${hoverRotate}deg`);
      if (visual) visual.style.height = `${width * rotatedHeight}px`;
      slot.style.height = mobile.matches ? `${width * rotatedHeight + labelHeight + 12}px` : "";
      item.metrics = { width, ratio, rotatedHeight, labelHeight, extraX, extraY, hoverTop };
    });
    const area = hero.getBoundingClientRect();
    items.forEach(item => {
      const { config, node, label, slot, metrics } = item;
      if (node.hidden) return;
      const { width, ratio, rotatedHeight, labelHeight, extraX, extraY, hoverTop } = metrics;
      item.bounds = {
        minX: 12 + extraX, maxX: area.width - 12 - width - extraX,
        minY: 12 + hoverTop,
        maxY: area.height - 12 - width * rotatedHeight - labelHeight + extraY,
      };
      let left = config.left / 100 * area.width - width / 2;
      let top = config.top / 100 * area.height - width * (label ? rotatedHeight : ratio) / 2;
      if (mobile.matches) {
        const cell = slot.getBoundingClientRect();
        left = cell.left - area.left + (cell.width - width) / 2;
        top = cell.top - area.top + 6 + (label ? 0 : extraY);
      }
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
    caret.style.top = `${letter.offsetTop + letter.offsetHeight / 2}px`;
  }
  function finishEntrance() {
    timers.forEach(clearTimeout);
    timers.clear();
    entering = false;
    clearTimeout(window.heroFallback);
    root.classList.remove("hero-animate");
    root.classList.add("hero-seen");
    hero.classList.remove("is-entering", "is-playing");
    caret?.remove();
    caret = null;
  }
  function startEntrance() {
    if (!entering || motion.matches) { finishEntrance(); return; }
    clearTimeout(window.heroFallback);
    try { sessionStorage.setItem("hero-intro-seen", "1"); } catch {}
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
        actions.classList.add("is-visible");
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
  layout();
  if (!entering) finishEntrance();
  else (document.fonts?.ready || Promise.resolve()).then(() => {
    if (!root.classList.contains("hero-animate")) { finishEntrance(); return; }
    layout();
    startEntrance();
  });
})();
