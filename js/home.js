const root = new URL("../", import.meta.url);
const motion = window.matchMedia("(prefers-reduced-motion: reduce)");

async function chooseQuote() {
  const quote = document.querySelector("[data-literature-quote]");
  if (!quote) return;
  try {
    const response = await fetch(new URL("data/quotes.json", root));
    if (!response.ok) return;
    const quotes = await response.json();
    if (quotes.length !== 4 || !quotes.every(item => ["text", "author", "work"].every(key => typeof item[key] === "string" && item[key]))) return;
    const selected = quotes[Math.floor(Math.random() * quotes.length)];
    quote.querySelector("[data-quote-text]").textContent = selected.text;
    quote.querySelector("[data-quote-author]").textContent = selected.author;
    quote.querySelector("[data-quote-work]").textContent = selected.work;
  } catch { /* The generated first quote is also the no-JS fallback. */ }
}

function revealSections() {
  if (motion.matches || !("IntersectionObserver" in window)) return;
  const sections = [...document.querySelectorAll(".home-page main > section:not(.hero):not(.about-section)")];
  const revealAll = () => {
    sections.forEach(section => {
      section.classList.remove("reveal-pending");
      section.classList.add("reveal-visible");
    });
  };
  try {
    const observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        entry.target.classList.replace("reveal-pending", "reveal-visible");
        observer.unobserve(entry.target);
      });
    }, { threshold: .08 });
    sections.forEach(section => {
      observer.observe(section);
      section.classList.add("reveal-pending");
    });
    motion.addEventListener("change", () => {
      if (motion.matches) { observer.disconnect(); revealAll(); }
    });
    window.addEventListener("error", revealAll, { once: true });
  } catch { revealAll(); }
}

function spaceParallax() {
  const card = document.querySelector("[data-space-card]");
  const fine = window.matchMedia("(hover: hover) and (pointer: fine)");
  if (!card) return;
  function reset() {
    card.style.setProperty("--stars-x", "0px");
    card.style.setProperty("--stars-y", "0px");
  }
  card.addEventListener("pointermove", event => {
    if (motion.matches || !fine.matches || event.pointerType === "touch") return;
    const rect = card.getBoundingClientRect();
    card.style.setProperty("--stars-x", `${((event.clientX - rect.left) / rect.width - .5) * 9}px`);
    card.style.setProperty("--stars-y", `${((event.clientY - rect.top) / rect.height - .5) * 9}px`);
  });
  card.addEventListener("pointerleave", reset);
  motion.addEventListener("change", reset);
  fine.addEventListener("change", reset);
}

function travelFilm() {
  const viewport = document.querySelector("[data-film-viewport]");
  const group = viewport?.querySelector("[data-film-group]");
  if (!group || !group.children.length) return;
  const clone = group.cloneNode(true);
  clone.removeAttribute("data-film-group");
  clone.setAttribute("data-film-clone", "");
  clone.setAttribute("aria-hidden", "true");
  clone.querySelectorAll("a").forEach(link => link.tabIndex = -1);
  viewport.querySelector(".film-track").append(clone);
  let frame = 0, last = 0, position = viewport.scrollLeft, hovering = false, focused = false, touching = false;
  let visible = !("IntersectionObserver" in window), drag, suppressClick = false, resumeTimer;
  const span = () => group.getBoundingClientRect().width;
  function normalize(value) {
    const width = span();
    return width ? (value % width + width) % width : value;
  }
  function running() {
    return !motion.matches && !document.hidden && visible && !hovering && !focused && !touching && !drag;
  }
  function step(now) {
    frame = 0;
    if (!running()) { last = 0; return; }
    if (last) {
      position = normalize(position + Math.min(now - last, 80) * .014);
      viewport.scrollLeft = position;
    }
    last = now;
    frame = requestAnimationFrame(step);
  }
  function sync() {
    clone.hidden = motion.matches;
    if (frame) cancelAnimationFrame(frame);
    frame = 0;
    last = 0;
    position = viewport.scrollLeft;
    if (running()) frame = requestAnimationFrame(step);
  }
  function resumeTouch() {
    clearTimeout(resumeTimer);
    resumeTimer = setTimeout(() => { touching = false; sync(); }, 1000);
  }
  viewport.addEventListener("pointerenter", event => {
    if (event.pointerType === "touch") return;
    hovering = true;
    sync();
  });
  viewport.addEventListener("pointerleave", event => {
    if (event.pointerType === "touch") return;
    hovering = false;
    sync();
  });
  viewport.addEventListener("focusin", () => { focused = true; sync(); });
  viewport.addEventListener("focusout", event => {
    focused = viewport.contains(event.relatedTarget);
    sync();
  });
  viewport.addEventListener("dragstart", event => event.preventDefault());
  viewport.addEventListener("pointerdown", event => {
    if (event.isPrimary === false || event.button !== 0) return;
    if (event.pointerType === "touch") {
      touching = true;
    } else {
      drag = { id: event.pointerId, x: event.clientX, scroll: viewport.scrollLeft, moved: false };
      suppressClick = false;
    }
    sync();
  });
  document.addEventListener("pointermove", event => {
    if (!drag || drag.id !== event.pointerId) return;
    const delta = event.clientX - drag.x;
    if (!drag.moved && Math.abs(delta) < 6) return;
    if (!drag.moved) {
      drag.moved = true;
      viewport.classList.add("is-dragging");
      try { viewport.setPointerCapture(event.pointerId); } catch { /* Document listeners remain active. */ }
    }
    if (event.cancelable) event.preventDefault();
    viewport.scrollLeft = motion.matches ? drag.scroll - delta : normalize(drag.scroll - delta);
  }, { passive: false });
  function finish(event) {
    if (event.pointerType === "touch") resumeTouch();
    if (!drag || drag.id !== event.pointerId) return;
    suppressClick = drag.moved;
    drag = null;
    viewport.classList.remove("is-dragging");
    if (viewport.hasPointerCapture(event.pointerId)) viewport.releasePointerCapture(event.pointerId);
    setTimeout(() => { suppressClick = false; }, 0);
    sync();
  }
  for (const type of ["pointerup", "pointercancel", "lostpointercapture"]) document.addEventListener(type, finish);
  viewport.addEventListener("click", event => {
    if (!suppressClick) return;
    event.preventDefault();
    event.stopPropagation();
  }, true);
  viewport.addEventListener("scroll", () => { if (touching) resumeTouch(); }, { passive: true });
  document.addEventListener("visibilitychange", sync);
  motion.addEventListener("change", sync);
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(entries => { visible = entries[0].isIntersecting; sync(); }).observe(viewport);
  }
  sync();
}

chooseQuote();
revealSections();
spaceParallax();
travelFilm();
