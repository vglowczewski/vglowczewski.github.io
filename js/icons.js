export function icon(name = "external") {
  const paths = {
    external: "M7 17 17 7M7 7h10v10",
    left: "M19 12H5m7-7-7 7 7 7",
    right: "M5 12h14m-7-7 7 7-7 7",
    close: "m6 6 12 12M6 18 18 6",
  };
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "ui-icon");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("focusable", "false");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "1.5");
  const path = document.createElementNS(svg.namespaceURI, "path");
  path.setAttribute("d", paths[name] || paths.external);
  svg.append(path);
  return svg;
}
