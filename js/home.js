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

chooseQuote();
revealSections();
spaceParallax();
