// The Architecture page (DESIGN.md §5): draws the layer diagram from #dia-data,
// selects an element without a reload, and ticks a step in one tap. The page works
// without it: the element list and plain forms do the same jobs.
//
// Safety (M3 security review): every node is built with createElementNS and its
// text set with textContent; no HTML string is ever parsed into this page except
// the server's own page, from which only the parts in SWAPPABLE are taken.
(() => {
  const NS = "http://www.w3.org/2000/svg";
  const SWAPPABLE = ["#details", "#elements", "#progress", "#dia-data", ".tblock", ".vmodel", ".ltabs"];
  const phone = window.matchMedia("(max-width:760px)");
  const SYMBOL = { done: "✓", in_progress: "◐", not_started: "○" };
  const STATUS = { done: "st-pass", in_progress: "st-partial", not_started: "st-todo" };
  const WORDS = { done: "done", in_progress: "in progress", not_started: "not started" };
  let data = null;
  let allLabels = false;

  const svgEl = (name, attrs = {}, text) => {
    const node = document.createElementNS(NS, name);
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, String(value));
    if (text !== undefined) node.textContent = text;
    return node;
  };

  // Geometry from the prototype: labels wrap to the box, edges leave the side
  // that faces the other node and bend as a cubic curve.
  const wrap = (text, width) => {
    const max = Math.max(8, Math.floor((width - 16) / 7));
    const lines = [];
    let line = "";
    for (const word of text.split(" ")) {
      if (`${line} ${word}`.trim().length > max && line) { lines.push(line); line = word; }
      else line = `${line} ${word}`.trim();
    }
    if (line) lines.push(line);
    return lines;
  };
  const centre = (n) => ({ x: n.x + n.w / 2, y: n.y + n.h / 2 });
  const port = (n, p) => {
    const c = centre(n);
    const dx = p.x - c.x;
    const dy = p.y - c.y;
    return Math.abs(dx) / n.w > Math.abs(dy) / n.h
      ? { x: c.x + Math.sign(dx) * n.w / 2, y: c.y, h: true, s: Math.sign(dx) || 1 }
      : { x: c.x, y: c.y + Math.sign(dy) * n.h / 2, h: false, s: Math.sign(dy) || 1 };
  };

  const nodeUrl = (key) => {
    const url = new URL(data.base, window.location.href);
    url.searchParams.set("node", key);
    url.hash = "details";
    return url.pathname + url.search + url.hash;
  };

  const describe = (n) => {
    const parts = [n.label];
    if (n.total) parts.push(`${n.done} of ${n.total} steps done, ${WORDS[n.status]}`);
    if (n.ownerName) parts.push(`owner ${n.ownerName}`);
    if (n.parts) parts.push(`${n.parts} inventory part${n.parts === 1 ? "" : "s"}`);
    if (!n.match) parts.push("not in this filter");
    return parts.join(", ");
  };

  function drawNode(n, interactive) {
    const classes = ["n", n.container ? "c" : "", n.state, n.match ? "" : "out"].filter(Boolean);
    const g = interactive && !n.container
      ? svgEl("a", { href: nodeUrl(n.key), class: classes.join(" "), "data-key": n.key, "aria-label": describe(n) })
      : svgEl("g", { class: classes.join(" "), "data-key": n.key });
    const rx = n.container ? 12 : n.kind === "actor" ? 28 : 8;
    g.append(svgEl("rect", { class: "box", x: n.x, y: n.y, width: n.w, height: n.h, rx }));
    if (n.container) {
      g.append(svgEl("text", { x: n.x + 14, y: n.y + 26 }, n.label));
    } else {
      const lines = wrap(n.label, n.w);
      const top = n.y + n.h / 2 - (lines.length - 1) * 8 + 5;
      lines.forEach((line, i) => {
        g.append(svgEl("text", { x: n.x + n.w / 2, y: top + i * 16, "text-anchor": "middle" }, line));
      });
    }
    if (n.total) {
      const text = `${SYMBOL[n.status]} ${n.done}/${n.total}`;
      const width = 12 + text.length * 6.6;
      const tag = svgEl("g", { class: `pgt ${STATUS[n.status]}`, "aria-hidden": "true" });
      tag.append(svgEl("rect", { x: n.x + 6, y: n.y - 9, width, height: 18, rx: 9 }));
      tag.append(svgEl("text", { x: n.x + 6 + width / 2, y: n.y + 4, "text-anchor": "middle" }, text));
      g.append(tag);
    }
    if (n.parts) { // inventory part types, on the bottom edge as the progress is on the top
      const text = `${n.parts} part${n.parts === 1 ? "" : "s"}`;
      const width = 12 + text.length * 6.2;
      const x = n.x + n.w - width - 6;
      const tag = svgEl("g", { class: "ptag", "aria-hidden": "true" });
      tag.append(svgEl("rect", { x, y: n.y + n.h - 9, width, height: 18, rx: 9 }));
      tag.append(svgEl("text", { x: x + width / 2, y: n.y + n.h + 4, "text-anchor": "middle" }, text));
      g.append(tag);
    }
    if (n.owner) {
      g.append(svgEl("circle", { class: `own sub-${n.owner}`, cx: n.x + n.w - 8, cy: n.y + 8, r: 5, "aria-hidden": "true" }));
    }
    return g;
  }

  function drawEdge(e, nodes) {
    const A = nodes.get(e.a);
    const B = nodes.get(e.b);
    if (!A || !B) return null;
    const a = port(A, centre(B));
    const b = port(B, centre(A));
    const k = Math.max(24, Math.hypot(b.x - a.x, b.y - a.y) * 0.35);
    const c1 = a.h ? [a.x + a.s * k, a.y] : [a.x, a.y + a.s * k];
    const c2 = b.h ? [b.x + b.s * k, b.y] : [b.x, b.y + b.s * k];
    const mx = (a.x + 3 * c1[0] + 3 * c2[0] + b.x) / 8;
    const my = (a.y + 3 * c1[1] + 3 * c2[1] + b.y) / 8;
    const g = svgEl("g", { class: e.neg ? "e neg" : "e", "data-a": e.a, "data-b": e.b, "aria-hidden": "true" });
    g.append(svgEl("path", { d: `M${a.x},${a.y} C${c1[0]},${c1[1]} ${c2[0]},${c2[1]} ${b.x},${b.y}`, "marker-end": "url(#ar)" }));
    g.append(svgEl("text", { x: mx, y: my + 4, "text-anchor": "middle" }, e.label));
    return g;
  }

  function draw() {
    const holder = document.getElementById("dia-canvas");
    const source = document.getElementById("dia-data");
    if (!holder || !source) return;
    data = JSON.parse(source.textContent);
    const interactive = !phone.matches;
    const nodes = new Map(data.nodes.map((n) => [n.key, n]));
    const svg = svgEl("svg", { viewBox: `0 0 1000 ${data.height}`, class: `dia-${data.layer}${allLabels ? " all" : ""}` });
    // On a phone the picture is an overview; the element list is the interactive view (D52).
    if (interactive) svg.setAttribute("role", "group");
    else svg.setAttribute("aria-hidden", "true");
    const defs = svgEl("defs");
    const marker = svgEl("marker", { id: "ar", viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto-start-reverse" });
    marker.append(svgEl("path", { class: "ar", d: "M0,0 L10,5 L0,10 z" }));
    defs.append(marker);
    svg.append(defs);
    data.nodes.filter((n) => n.container).forEach((n) => svg.append(drawNode(n, interactive)));
    data.edges.forEach((e) => { const g = drawEdge(e, nodes); if (g) svg.append(g); });
    data.nodes.filter((n) => !n.container).forEach((n) => svg.append(drawNode(n, interactive)));
    holder.replaceChildren(svg);
    highlight(data.selected);
  }

  // The selected element and its neighbours stay; everything else steps back.
  function highlight(key) {
    const svg = document.querySelector("#dia-canvas svg");
    if (!svg) return;
    const on = Boolean(key);
    const near = new Set(on ? [key] : []);
    svg.querySelectorAll(".e").forEach((e) => {
      const hit = on && (e.dataset.a === key || e.dataset.b === key);
      e.classList.toggle("hi", hit);
      e.classList.toggle("faded", on && !hit);
      if (hit) { near.add(e.dataset.a); near.add(e.dataset.b); }
    });
    svg.querySelectorAll(".n").forEach((g) => {
      g.classList.toggle("sel", g.dataset.key === key);
      g.classList.toggle("faded", on && !g.classList.contains("c") && !near.has(g.dataset.key));
      if (g.tagName === "a") {
        if (g.dataset.key === key) g.setAttribute("aria-current", "true");
        else g.removeAttribute("aria-current");
      }
    });
  }

  // Fetch the page for a state and swap in the named parts. Anything unexpected
  // (an error, a redirect to sign-in) falls back to a normal page load.
  async function fetchParts(url, parts, init = {}) {
    const headers = { "X-Requested-With": "fetch", Accept: "text/html", ...(init.headers || {}) };
    const response = await fetch(url, { credentials: "same-origin", ...init, headers });
    if (!response.ok || response.redirected) return null;
    const page = new DOMParser().parseFromString(await response.text(), "text/html");
    for (const selector of parts) {
      if (!SWAPPABLE.includes(selector)) continue;
      const fresh = page.querySelector(selector);
      const old = document.querySelector(selector);
      if (fresh && old) old.replaceWith(document.adoptNode(fresh));
    }
    return page;
  }

  // Every form that returns to this page carries the selected element.
  const rememberNode = (key) => {
    document.querySelectorAll('input[type="hidden"][name="node"]').forEach((input) => { input.value = key; });
  };

  async function select(key, url, byKeyboard) {
    highlight(key);
    rememberNode(key);
    if (data) data.selected = key;
    try {
      const page = await fetchParts(url, ["#details", "#elements"]);
      if (!page) { window.location.assign(url); return; }
      history.replaceState(null, "", url);
      if (byKeyboard) document.getElementById("details")?.focus();
    } catch (error) {
      window.location.assign(url);
    }
  }

  document.addEventListener("click", (event) => {
    const node = event.target.closest?.("#dia-canvas a.n");
    if (node && !event.ctrlKey && !event.metaKey && !event.shiftKey && event.button === 0) {
      event.preventDefault();
      select(node.dataset.key, node.getAttribute("href"), event.detail === 0);
      return;
    }
    const clear = event.target.closest?.("[data-clear]");
    if (clear && data && !event.ctrlKey && !event.metaKey) {
      event.preventDefault();
      select("", clear.getAttribute("href"), event.detail === 0);
      return;
    }
    const labels = event.target.closest?.("[data-labels]");
    if (labels) {
      allLabels = !allLabels;
      labels.setAttribute("aria-pressed", String(allLabels));
      document.querySelector("#dia-canvas svg")?.classList.toggle("all", allLabels);
    }
  });

  // Tick in one tap: post, then swap the rail and everything its counts feed.
  document.addEventListener("submit", async (event) => {
    const form = event.target.closest?.("form[data-tick]");
    if (!form) return;
    event.preventDefault();
    const item = form.closest("li")?.id;
    const token = form.querySelector('[name="csrfmiddlewaretoken"]')?.value || "";
    form.querySelector("button")?.setAttribute("disabled", "");
    try {
      const page = await fetchParts(form.action, ["#progress", ".tblock", ".vmodel", ".ltabs", "#details", "#elements", "#dia-data"], {
        method: "POST",
        body: new FormData(form),
        headers: { "X-CSRFToken": token },
      });
      if (!page) { window.location.reload(); return; }
      draw();
      const row = item && document.getElementById(item);
      row?.querySelector(".tick")?.classList.add("just");
      (row?.querySelector("summary, a, button") || row)?.focus?.();
    } catch (error) {
      window.location.reload();
    }
  });

  // The owner filter (site.js) swapped the data: redraw, and let every form
  // return to the filtered view.
  document.addEventListener("hub:swapped", () => {
    const owner = new URL(window.location.href).searchParams.get("owner") || "";
    document.querySelectorAll('input[type="hidden"][name="owner"]').forEach((input) => { input.value = owner; });
    draw();
  });
  phone.addEventListener("change", draw);
  draw();
})();
