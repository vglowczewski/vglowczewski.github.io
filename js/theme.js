(() => {
  const root = document.documentElement;
  const key = "portfolio-theme";
  let theme = root.dataset.theme === "dark" ? "dark" : "light";

  function apply(value) {
    theme = value === "dark" ? "dark" : "light";
    if (theme === "dark") root.setAttribute("data-theme", "dark");
    else root.removeAttribute("data-theme");
    document.querySelector('meta[name="theme-color"]')?.setAttribute("content", theme === "dark" ? "#0A0A0A" : "#FFFFFF");
    document.querySelectorAll("[data-theme-toggle]").forEach(button => {
      button.setAttribute("aria-pressed", String(theme === "dark"));
    });
    const hint = document.querySelector("#moon-hint");
    if (hint) hint.textContent = theme === "dark" ? "Tap the moon to go back" : "Tap the moon";
  }

  apply(theme);
  document.querySelectorAll("[data-theme-toggle]").forEach(button => {
    button.addEventListener("click", () => {
      apply(theme === "light" ? "dark" : "light");
      try { localStorage.setItem(key, theme); } catch { /* The toggle still works without storage. */ }
    });
  });
  window.addEventListener("storage", event => {
    if (event.key === key || event.key === null) apply(event.newValue);
  });
})();