// Compatibility for the unchanged gallery markup's legacy script reference.
document.querySelector('meta[name="theme-color"]')?.setAttribute("content", "#FFFFFF");
document.addEventListener("DOMContentLoaded", () => {
  const wordmark = document.querySelector(".wordmark");
  if (wordmark) wordmark.textContent = "Vanessa Glowczewski";
}, { once: true });
