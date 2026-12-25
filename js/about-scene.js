(() => {
  "use strict";

  // SETTINGS: all beat timings, animated distances and layout measurements.
  // Layout fractions use stage width unless otherwise noted; distances are CSS px.
  const SETTINGS = {
    beats: { glove: [0, .30], chess: [.30, .60], ski: [.60, 1] },
    runwayHeight: 160, stickyTop: 24, mobileBreakpoint: 768,
    nearViewport: "60% 0px", captionFade: .025,
    layout: {
      floor: .86, gloveX: .025, gloveWidth: .25,
      boardX: .33, boardWidth: .27, kingHeight: .208,
      hillX: .625, hillWidth: .35, skierHeight: .15,
      kingShadowHeight: 5, gloveShadowHeight: .075, gloveShadowWidth: .62, kingShadowWidth: .95
    },
    glove: {
      travel: 120, lift: 24, tilt: 12, opacityEnd: .08,
      contact: .76, squashAt: .84, bounceEnd: 1,
      squash: .08, bounce: 5, shadowSpread: .25,
      shadowFaint: .025, shadowDown: .16, shadowAnchor: .60, shadowOffsetY: 1, bounceShadowFade: .3
    },
    chess: {
      reveal: .10, scaleFrom: .86, squares: 4, advance: 1, hop: 14, tilt: 4,
      planeTilt: 58, planeSkew: -14, perspective: 1.6,
      shadowDown: .13, shadowFaint: .05
    },
    ski: { arcHeight: 1, drift: .035, tilt: 18, cover: 3 },
    snow: {
      size: 7, travel: 18, lifetime: .16, landing: .84, scaleFrom: .4, opacity: .5,
      directions: [[-1, -1], [-.7, -1.3], [-.35, -1.1], [0, -.8]]
    }
  };

  const script = document.currentScript;
  const crestURL = new URL("../assets/images/objects/hill-crest.json", script.src);
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const clamp = value => Math.max(0, Math.min(1, value));
  const lerp = (a, b, t) => a + (b - a) * t;
  const phase = (p, bounds) => clamp((p - bounds[0]) / (bounds[1] - bounds[0]));
  const smooth = t => t * t * (3 - 2 * t);
  const easeOut = t => 1 - (1 - t) ** 3;
  const radians = degrees => degrees * Math.PI / 180;
  let state, crestPromise, generation = 0, progress = 1, dispose = () => {};

  function size(element, width, height) {
    element.style.width = `${width}px`;
    element.style.height = `${height}px`;
  }

  function place(element, x, y, angle = 0, scaleX = 1, scaleY = scaleX) {
    element.style.transform = `translate(${x}px, ${y}px) rotate(${angle}deg) scale(${scaleX}, ${scaleY})`;
  }

  function geometry(s, profile) {
    const w = s.stage.clientWidth, h = s.stage.clientHeight, L = SETTINGS.layout;
    const floor = h * L.floor;
    const glove = { x: w * L.gloveX, width: w * L.gloveWidth };
    glove.height = glove.width * Number(s.glove.getAttribute("height")) / Number(s.glove.getAttribute("width"));
    glove.shadowWidth = glove.width * L.gloveShadowWidth;
    glove.shadowHeight = glove.width * L.gloveShadowHeight;
    const board = { x: w * L.boardX, width: w * L.boardWidth };
    board.square = board.width / SETTINGS.chess.squares;
    board.y = floor - board.square;
    board.centerY = board.y + board.square / 2;
    const border = s.board.clientLeft;
    board.tileWidth = (board.width - 2 * border) / SETTINGS.chess.squares;
    board.firstCenter = board.x + border + board.tileWidth / 2;
    const king = { height: w * L.kingHeight };
    king.width = king.height * Number(s.king.getAttribute("width")) / Number(s.king.getAttribute("height"));
    const hill = { x: w * L.hillX, width: w * L.hillWidth };
    hill.height = hill.width * profile.height / profile.width;
    hill.y = floor - hill.height;
    const skier = { height: w * L.skierHeight };
    skier.width = skier.height * Number(s.skier.getAttribute("width")) / Number(s.skier.getAttribute("height"));
    const crest = profile.points.filter(point => point[1] !== null).map(([x, y]) =>
      ({ x: hill.x + x * hill.width, y: hill.y + y * hill.height }));
    const peak = hill.x + profile.highest_point.x * hill.width;
    const cover = SETTINGS.ski.cover;
    // Reserve the entire rotated pose inside the hill's horizontal footprint.
    // Its highest pixel is at the cropped right edge: use it as the anchor,
    // then fit the complete skier immediately behind that edge, never outside it.
    const radius = (skier.width * Math.cos(radians(SETTINGS.ski.tilt)) +
      skier.height * Math.sin(radians(SETTINGS.ski.tilt))) / 2;
    const coveredTop = x => Math.max(...crest.filter(point =>
      Math.abs(point.x - x) <= skier.width / 2 + cover).map(point => point.y)) + cover;
    const candidates = crest.filter(point =>
      point.x >= hill.x + radius + cover &&
      point.x <= hill.x + hill.width - radius - cover &&
      coveredTop(point.x) + skier.height <= floor - cover);
    if (!candidates.length) throw new Error("No fully covered ski launch pose.");
    const nearest = x => candidates.reduce((a, b) => Math.abs(a.x - x) <= Math.abs(b.x - x) ? a : b);
    skier.launch = nearest(peak);
    skier.landing = nearest(skier.launch.x - w * SETTINGS.ski.drift);
    skier.startY = coveredTop(skier.launch.x);
    skier.endY = coveredTop(skier.landing.x);
    skier.apexY = skier.launch.y - skier.height * (1 + SETTINGS.ski.arcHeight);
    skier.arc = (skier.startY + skier.endY) / 2 - skier.apexY;
    size(s.glove, glove.width, glove.height);
    size(s.board, board.width, board.square);
    size(s.king, king.width, king.height);
    size(s.hill, hill.width, hill.height);
    size(s.skier, skier.width, skier.height);
    size(s.gloveShadow, glove.shadowWidth, glove.shadowHeight);
    size(s.kingShadow, king.width * L.kingShadowWidth, L.kingShadowHeight);
    s.snow.forEach(puff => size(puff, SETTINGS.snow.size, SETTINGS.snow.size));
    place(s.hill, hill.x, hill.y);
    return { floor, glove, board, king, skier };
  }

  function render() {
    if (!state?.g) return;
    const s = state, { floor, glove, board, king, skier } = s.g;
    const reduced = motion.matches;
    const g = reduced ? 1 : phase(progress, SETTINGS.beats.glove);
    const c = reduced ? 1 : phase(progress, SETTINGS.beats.chess);
    const u = reduced ? .5 : phase(progress, SETTINGS.beats.ski);
    const G = SETTINGS.glove, C = SETTINGS.chess;
    const approach = easeOut(clamp(g / G.contact));
    const squash = g < G.contact ? 0 : g < G.squashAt ?
      phase(g, [G.contact, G.squashAt]) : 1 - phase(g, [G.squashAt, G.bounceEnd]);
    const bounce = g <= G.squashAt ? 0 : Math.sin(Math.PI * phase(g, [G.squashAt, G.bounceEnd]));
    const gloveX = glove.x + G.travel * (1 - approach);
    place(s.glove, gloveX,
      floor - glove.height - G.lift * (1 - approach) - G.bounce * bounce,
      G.tilt * (1 - approach), 1 + G.squash * squash, 1 - G.squash * squash);
    const gloveOpacity = smooth(clamp(g / G.opacityEnd));
    s.glove.style.opacity = gloveOpacity;
    place(s.gloveShadow, gloveX + glove.width * G.shadowAnchor - glove.shadowWidth / 2,
      floor - glove.shadowHeight / 2 + G.shadowOffsetY,
      0, 1 + G.shadowSpread * (1 - approach), 1);
    s.gloveShadow.style.opacity = gloveOpacity * lerp(G.shadowFaint, G.shadowDown, approach) *
      (1 - G.bounceShadowFade * bounce);

    const reveal = smooth(clamp(c / C.reveal));
    const boardScale = lerp(C.scaleFrom, 1, reveal);
    s.board.style.transform = `translate(${board.x}px, ${board.y}px) perspective(${board.width * C.perspective}px) rotateX(${C.planeTilt}deg) skewX(${C.planeSkew}deg) scale(${boardScale})`;
    s.board.style.opacity = reveal;
    const t = phase(c, [C.reveal, 1]);
    const hop = Math.sin(Math.PI * t);
    // The tiles' depth midline is invariant under this perspective transform.
    // Keep the king upright, with its feet on that midline, one tile apart.
    const boardCenter = board.x + board.width / 2;
    const kingX = boardCenter + (board.firstCenter - boardCenter +
      board.tileWidth * C.advance * smooth(t)) * boardScale - king.width / 2;
    place(s.king, kingX, board.centerY - king.height - C.hop * hop, C.tilt * hop);
    s.king.style.opacity = reveal;
    place(s.kingShadow, kingX + (king.width - s.kingShadow.clientWidth) / 2,
      board.centerY - s.kingShadow.clientHeight / 2);
    s.kingShadow.style.opacity = reveal * lerp(C.shadowDown, C.shadowFaint, hop);

    const skiX = lerp(skier.launch.x, skier.landing.x, u);
    const skiY = lerp(skier.startY, skier.endY, u) - 4 * u * (1 - u) * skier.arc;
    place(s.skier, skiX - skier.width / 2, skiY, -SETTINGS.ski.tilt * Math.sin(2 * Math.PI * u));
    s.skier.style.opacity = reduced || (u > 0 && u < 1) ? 1 : 0;
    const N = SETTINGS.snow;
    const landing = u >= N.landing;
    const snowT = landing ? phase(u, [N.landing, 1]) : phase(u, [0, N.lifetime]);
    const origin = landing ? skier.landing : skier.launch;
    s.snow.forEach((puff, i) => {
      const [dx, dy] = N.directions[i];
      place(puff, origin.x - N.size / 2 + dx * N.travel * snowT,
        origin.y - N.size / 2 + dy * N.travel * snowT, 0, lerp(N.scaleFrom, 1, snowT));
      puff.style.opacity = !reduced && u > 0 && u < 1 ?
        N.opacity * Math.sin(Math.PI * snowT) : 0;
    });
    for (const [word, bounds] of Object.entries(SETTINGS.beats)) {
      s.words[word].style.opacity = reduced ? 1 : smooth(phase(progress, [bounds[1] - SETTINGS.captionFade, bounds[1]]));
    }
  }

  function setProgress(value) {
    const next = Number(value);
    if (!Number.isFinite(next)) return;
    progress = clamp(next);
    render();
  }

  async function init(options = {}) {
    const ownGeneration = ++generation;
    dispose();
    const figure = document.querySelector("[data-about-scene]");
    if (!figure) return;
    if (!crestPromise) crestPromise = fetch(crestURL).then(response => {
      if (!response.ok) throw new Error("Hill crest could not load.");
      return response.json();
    }).catch(error => { crestPromise = null; throw error; });
    const profile = await crestPromise;
    if (ownGeneration !== generation) return;
    const get = name => figure.querySelector(`.scene-${name}`);
    const section = figure.closest(".about-section");
    const s = state = {
      figure, section, stage: get("stage"), glove: get("glove"), board: get("checker"),
      king: get("king"), hill: get("hill"), skier: get("skier"),
      gloveShadow: get("glove-shadow"), kingShadow: get("king-shadow"),
      snow: [...figure.querySelectorAll(".scene-snow")],
      words: Object.fromEntries([...figure.querySelectorAll("[data-scene-word]")].map(el => [el.dataset.sceneWord, el]))
    };
    const manual = Boolean(options.manual);
    let frame = 0, near = false, listening = false, observer, runway, pinned;
    const stopFrame = () => { cancelAnimationFrame(frame); frame = 0; };
    const drawScroll = () => {
      frame = 0;
      if (!manual && !motion.matches && runway) {
        const distance = runway.offsetHeight - pinned.offsetHeight;
        progress = distance > 0 ? clamp((SETTINGS.stickyTop - runway.getBoundingClientRect().top) / distance) : 1;
      }
      render();
    };
    const queue = () => {
      if (!frame && near && !document.hidden) frame = requestAnimationFrame(drawScroll);
    };
    const listen = enabled => {
      if (enabled === listening) return;
      listening = enabled;
      if (enabled) window.addEventListener("scroll", queue, { passive: true });
      else { window.removeEventListener("scroll", queue); stopFrame(); }
    };
    const configure = () => {
      observer?.disconnect();
      listen(false);
      near = false;
      if (section) {
        section.style.setProperty("--scene-runway", `${SETTINGS.runwayHeight}vh`);
        section.style.setProperty("--scene-sticky-top", `${SETTINGS.stickyTop}px`);
        section.classList.toggle("is-animated", !manual && !motion.matches);
        section.classList.remove("scene-stage-only");
        const pin = section.querySelector(".about-pin");
        // A short landscape viewport must not pin unreadable text below its edge.
        const stageOnly = innerWidth < SETTINGS.mobileBreakpoint ||
          pin.offsetHeight > innerHeight - 2 * SETTINGS.stickyTop;
        section.classList.toggle("scene-stage-only", stageOnly);
        runway = section.querySelector(stageOnly ? ".about-stage-runway" : ".about-runway");
        pinned = stageOnly ? figure : pin;
      }
      s.g = geometry(s, profile);
      s.stage.classList.add("is-drawn");
      drawScroll();
      if (!manual && !motion.matches && runway && "IntersectionObserver" in window) {
        observer = new IntersectionObserver(entries => {
          near = entries[0].isIntersecting;
          listen(near);
          if (near) queue();
          else drawScroll();
        }, { rootMargin: SETTINGS.nearViewport });
        observer.observe(runway);
      } else if (!manual && !motion.matches) {
        // Fail open to the static finished stage on older browsers.
        section?.classList.remove("is-animated");
        setProgress(1);
      }
    };
    const visibility = () => document.hidden ? stopFrame() : queue();
    const resize = new ResizeObserver(configure);
    dispose = () => {
      observer?.disconnect();
      resize.disconnect();
      listen(false);
      motion.removeEventListener("change", configure);
      window.removeEventListener("resize", configure);
      document.removeEventListener("visibilitychange", visibility);
      section?.classList.remove("is-animated", "scene-stage-only");
    };
    motion.addEventListener("change", configure);
    window.addEventListener("resize", configure, { passive: true });
    document.addEventListener("visibilitychange", visibility);
    configure();
    resize.observe(s.stage);
    if (section) resize.observe(section.querySelector(".about-text"));
  }

  window.AboutScene = { setProgress, init };
  if (!script.hasAttribute("data-manual")) init().catch(() => {
    // Keep the readable, finished HTML/CSS fallback if enhancement fails.
    dispose();
  });
})();
