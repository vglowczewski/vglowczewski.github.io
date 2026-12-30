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
  const hero = document.querySelector(".hero");
  const copy = hero?.querySelector(".hero-copy");
  if (!copy) return;
  const items = objects.map(config => {
    const image = document.createElement("img");
    image.alt = config.alt;
    image.draggable = false;
    image.style.transform = `rotate(${config.rotate}deg)`;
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
      node.append(visual, label);
    } else {
      node.className = "hero-object hero-object-decoration";
      node.setAttribute("aria-hidden", "true");
    }
    node.dataset.heroFile = config.file;
    node.hidden = true;
    const item = { config, node, image, visual, label };
    image.addEventListener("load", () => {
      node.hidden = false;
      layout();
    });
    image.src = `assets/images/hero/${config.file}`;
    hero.append(node);
    return item;
  });

  function layout() {
    const area = hero.getBoundingClientRect(), text = copy.getBoundingClientRect();
    const compact = area.width < 1200 || area.height < 600;
    items.forEach(({ config, node, image, visual, label }, index) => {
      if (!image.naturalWidth) return;
      const angle = Math.abs(config.rotate) * Math.PI / 180;
      const ratio = image.naturalHeight / image.naturalWidth;
      const rotatedWidth = Math.cos(angle) + ratio * Math.sin(angle);
      const rotatedHeight = Math.sin(angle) + ratio * Math.cos(angle);
      const labelHeight = label ? label.getBoundingClientRect().height + 8 : 0;
      let width = Math.min(config.width, image.naturalWidth);
      let left = config.left / 100 * area.width, top = config.top / 100 * area.height;
      if (compact) {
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
      const extraX = (width * rotatedWidth - width) / 2;
      const extraY = label ? 0 : (width * rotatedHeight - width * ratio) / 2;
      left = Math.max(12 + extraX, Math.min(left, area.width - 12 - width - extraX));
      top = Math.max(12 + extraY, Math.min(top, area.height - 12 - width * rotatedHeight - labelHeight + extraY));
      node.style.left = `${left / area.width * 100}%`;
      node.style.top = `${top / area.height * 100}%`;
      node.style.width = `${width}px`;
      if (visual) visual.style.height = `${width * rotatedHeight}px`;
    });
  }
  window.addEventListener("resize", layout);
  if ("ResizeObserver" in window) {
    const observer = new ResizeObserver(layout);
    observer.observe(hero);
    observer.observe(copy);
  }
  document.fonts?.ready.then(layout);
})();
