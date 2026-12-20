(() => {
  const root = document.documentElement;
  const key = "portfolio-theme";
  let theme = "light";
  try {
    if (localStorage.getItem(key) === "dark") theme = "dark";
  } catch { /* Light remains the default when storage is unavailable. */ }

  function apply(value) {
    theme = value === "dark" ? "dark" : "light";
    root.dataset.theme = theme;
    document.querySelector('meta[name="theme-color"]')?.setAttribute("content", theme === "dark" ? "#0B0B0B" : "#F7F5F0");
    document.querySelectorAll("[data-theme-toggle]").forEach(button => {
      button.setAttribute("aria-pressed", String(theme === "dark"));
    });
  }

  apply(theme);
  document.addEventListener("DOMContentLoaded", () => {
    apply(theme);
    document.querySelectorAll("[data-theme-toggle]").forEach(button => {
      button.addEventListener("click", () => {
        apply(theme === "light" ? "dark" : "light");
        try { localStorage.setItem(key, theme); } catch { /* The toggle still works. */ }
      });
    });
  }, { once: true });
  window.addEventListener("storage", event => {
    if (event.key === key || event.key === null) apply(event.newValue);
  });
})();
