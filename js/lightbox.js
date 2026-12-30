import { icon } from "./icons.js";

export function initLightbox(grid) {
  if (!grid) return;
  const overlay = document.createElement("div");
  overlay.className = "gallery-lightbox";
  overlay.hidden = true;
  overlay.setAttribute("role", "dialog");
  overlay.setAttribute("aria-modal", "true");
  overlay.setAttribute("aria-labelledby", "lightbox-caption");
  function button(className, label, glyph) {
    const element = document.createElement("button");
    element.type = "button";
    element.className = `lightbox-button ${className}`;
    element.setAttribute("aria-label", label);
    element.append(icon(glyph));
    return element;
  }
  const closeButton = button("lightbox-close", "Close photo", "close");
  const previous = button("lightbox-previous", "Previous photo", "left");
  const next = button("lightbox-next", "Next photo", "right");
  const figure = document.createElement("figure");
  figure.className = "lightbox-figure";
  const image = document.createElement("img");
  image.className = "lightbox-image";
  image.alt = "";
  image.draggable = false;
  const caption = document.createElement("figcaption");
  caption.className = "lightbox-caption";
  caption.id = "lightbox-caption";
  const status = document.createElement("p");
  status.className = "lightbox-status";
  status.setAttribute("role", "status");
  status.setAttribute("aria-live", "polite");
  figure.append(image, caption, status);
  overlay.append(closeButton, previous, figure, next);
  document.body.append(overlay);
  let links = [], index = 0, returnFocus, background = [], pointer, suppressClick = false;
  let rootWasLocked = false, bodyWasLocked = false;

  function render(value) {
    index = (value % links.length + links.length) % links.length;
    const link = links[index], thumbnail = link.querySelector("img");
    const full = link.href;
    image.alt = thumbnail.alt;
    image.width = thumbnail.width;
    image.height = thumbnail.height;
    image.onerror = () => {
      if (image.src === full) { image.onerror = null; image.src = thumbnail.src; }
    };
    image.src = full;
    const source = link.closest(".gallery-card").querySelector(".gallery-caption");
    caption.replaceChildren(...[...source.childNodes].map(node => node.cloneNode(true)));
    status.textContent = `${index + 1} of ${links.length}`;
    previous.disabled = next.disabled = links.length < 2;
  }
  function open(link) {
    if (!overlay.hidden) return;
    links = [...grid.querySelectorAll(".gallery-card:not([hidden]) .gallery-photo")];
    const selected = links.indexOf(link);
    if (selected < 0) return;
    returnFocus = link;
    rootWasLocked = document.documentElement.classList.contains("lightbox-open");
    bodyWasLocked = document.body.classList.contains("lightbox-open");
    background = [...document.body.children].filter(element => element !== overlay).map(element => ({
      element, inert: element.inert, ariaHidden: element.getAttribute("aria-hidden"),
    }));
    background.forEach(({ element }) => {
      element.inert = true;
      element.setAttribute("aria-hidden", "true");
    });
    document.documentElement.classList.add("lightbox-open");
    document.body.classList.add("lightbox-open");
    render(selected);
    overlay.hidden = false;
    closeButton.focus({ preventScroll: true });
  }
  function close() {
    if (overlay.hidden) return;
    overlay.hidden = true;
    pointer = null;
    background.forEach(({ element, inert, ariaHidden }) => {
      element.inert = inert;
      if (ariaHidden === null) element.removeAttribute("aria-hidden");
      else element.setAttribute("aria-hidden", ariaHidden);
    });
    background = [];
    if (!rootWasLocked) document.documentElement.classList.remove("lightbox-open");
    if (!bodyWasLocked) document.body.classList.remove("lightbox-open");
    const destination = returnFocus?.isConnected ? returnFocus
      : [...grid.querySelectorAll(".gallery-photo")].find(link => link.href === returnFocus?.href);
    (destination || document.querySelector("#page-title"))?.focus({ preventScroll: true });
  }
  grid.addEventListener("click", event => {
    const link = event.target.closest(".gallery-photo");
    if (!link || !grid.contains(link) || event.button > 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    open(link);
  });
  closeButton.addEventListener("click", close);
  previous.addEventListener("click", () => render(index - 1));
  next.addEventListener("click", () => render(index + 1));
  overlay.addEventListener("click", event => {
    if (event.target === overlay || event.target === figure) close();
  });
  document.addEventListener("keydown", event => {
    if (overlay.hidden) return;
    if (event.key === "Escape") {
      event.preventDefault();
      event.stopPropagation();
      close();
    } else if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
      event.preventDefault();
      render(index + (event.key === "ArrowRight" ? 1 : -1));
    } else if (event.key === "Tab") {
      const buttons = [...overlay.querySelectorAll("button:not(:disabled)")];
      const current = buttons.indexOf(document.activeElement);
      const target = event.shiftKey ? (current <= 0 ? buttons.length - 1 : current - 1) : (current + 1) % buttons.length;
      event.preventDefault();
      buttons[target].focus();
    }
  }, true);
  document.addEventListener("focusin", event => {
    if (!overlay.hidden && !overlay.contains(event.target)) closeButton.focus();
  });
  figure.addEventListener("pointerdown", event => {
    if (event.pointerType === "mouse" || event.isPrimary === false) return;
    pointer = { id: event.pointerId, x: event.clientX, y: event.clientY };
  });
  document.addEventListener("pointerup", event => {
    if (!pointer || pointer.id !== event.pointerId) return;
    const dx = event.clientX - pointer.x, dy = event.clientY - pointer.y;
    pointer = null;
    if (Math.abs(dx) < 40 || Math.abs(dx) < Math.abs(dy) * 1.3) return;
    if (event.cancelable) event.preventDefault();
    suppressClick = true;
    setTimeout(() => { suppressClick = false; }, 0);
    render(index + (dx < 0 ? 1 : -1));
  });
  document.addEventListener("pointercancel", () => { pointer = null; });
  overlay.addEventListener("click", event => {
    if (!suppressClick) return;
    event.preventDefault();
    event.stopPropagation();
  }, true);
}
