// Small enhancements for every page (DESIGN.md). Everything works without them:
// tooltips open on hover and focus, events open with <details>, filters have an
// Apply button that this script hides.
(() => {
  const root = document.documentElement;
  const remember = (key, value) => {
    try { localStorage.setItem(key, value); } catch (e) { /* private mode */ }
  };

  // Phase bar: tap a dot to show its tooltip (hover and focus need no script);
  // the chevron opens the full list, remembered on this device like the rail.
  const dots = document.querySelectorAll(".dot");
  const hideTips = (except) => dots.forEach((d) => { if (d !== except) d.classList.remove("show"); });
  dots.forEach((dot) => {
    dot.querySelector("button").addEventListener("click", (event) => {
      event.stopPropagation();
      hideTips(dot);
      dot.classList.toggle("show");
    });
  });
  document.addEventListener("click", () => hideTips(null));

  // One tab stop for all the dots (roving tabindex): the dot for "now" (the
  // current date, else the next one) takes the stop; arrow keys, Home and End
  // move along the line. On a phone the phase-line button covers the dots and
  // opens the same dates as a list, so the dots leave the tab order there.
  const dotButtons = [...dots].map((d) => d.querySelector("button"));
  const phone = window.matchMedia("(max-width:760px)");
  let stop = Math.max(0, [...dots].findIndex((d) => !d.classList.contains("done")));
  const rove = () => dotButtons.forEach((b, i) => {
    b.tabIndex = !phone.matches && i === stop ? 0 : -1;
  });
  dotButtons.forEach((button, i) => {
    button.addEventListener("focus", () => { stop = i; rove(); });
    button.addEventListener("keydown", (event) => {
      const last = dotButtons.length - 1;
      const to = { ArrowRight: i + 1, ArrowDown: i + 1, ArrowLeft: i - 1, ArrowUp: i - 1, Home: 0, End: last }[event.key];
      if (to === undefined) return;
      event.preventDefault();
      dotButtons[Math.min(last, Math.max(0, to))].focus();
    });
  });
  phone.addEventListener("change", rove);
  rove();
  const phToggle = document.querySelector(".ph-toggle");
  const syncPhases = () => {
    const open = root.dataset.phases === "open";
    phToggle?.setAttribute("aria-expanded", String(open));
    phToggle?.setAttribute("aria-label", open ? "Hide the dates" : "Show all dates");
  };
  phToggle?.addEventListener("click", () => {
    if (root.dataset.phases === "open") delete root.dataset.phases;
    else root.dataset.phases = "open";
    remember("phases", root.dataset.phases || "closed");
    syncPhases();
  });
  syncPhases();

  // Rail: collapse or expand, remembered on this device.
  const toggle = document.querySelector(".railtoggle");
  const sync = () => {
    const collapsed = root.dataset.rail === "collapsed";
    toggle?.setAttribute("aria-expanded", String(!collapsed));
    toggle?.setAttribute("aria-label", collapsed ? "Expand the menu" : "Collapse the menu");
  };
  const flipRail = () => {
    if (root.dataset.rail === "collapsed") delete root.dataset.rail;
    else root.dataset.rail = "collapsed";
    remember("rail", root.dataset.rail || "expanded");
    sync();
  };
  toggle?.addEventListener("click", flipRail);
  sync();

  // Filters that apply themselves: fetch the filtered page and swap in the parts
  // named in data-swap; the address follows, so the view can be shared.
  document.querySelectorAll("form[data-auto]").forEach((form) => {
    const parts = (form.dataset.swap || "").split(",").filter(Boolean);
    const button = form.querySelector(".filtbtn");
    button?.addEventListener("click", () => {
      const open = form.classList.toggle("open");
      button.setAttribute("aria-expanded", String(open));
    });
    // Say how many are left; the list itself would be read out whole.
    const said = document.createElement("p");
    said.className = "sr";
    said.setAttribute("role", "status");
    form.append(said);
    let pending;
    form.addEventListener("change", async () => {
      const query = new URLSearchParams([...new FormData(form)].filter(([, v]) => v !== ""));
      const url = `${form.action}${query.size ? `?${query}` : ""}`;
      pending?.abort();
      pending = new AbortController();
      try {
        const response = await fetch(url, { signal: pending.signal, headers: { Accept: "text/html" } });
        if (!response.ok || response.redirected) { window.location.assign(url); return; }
        const page = new DOMParser().parseFromString(await response.text(), "text/html");
        for (const selector of parts) {
          const fresh = page.querySelector(selector);
          const old = document.querySelector(selector);
          if (fresh && old) old.replaceWith(fresh);
        }
        history.replaceState(null, "", url);
        said.textContent = document.getElementById("results")?.dataset.status || "";
        document.dispatchEvent(new CustomEvent("hub:swapped", { detail: { parts } }));
      } catch (error) {
        if (error.name !== "AbortError") window.location.assign(url);
      }
    });
  });

  // Warn before leaving a long form with unsaved changes (not when saving).
  document.querySelectorAll("form[data-guard]").forEach((form) => {
    let dirty = false;
    form.addEventListener("input", () => { dirty = true; });
    form.addEventListener("submit", () => { dirty = false; });
    window.addEventListener("beforeunload", (e) => { if (dirty) e.preventDefault(); });
  });

  // A form that failed shows its error inside itself (D55). Put focus on the field it is
  // about, so the page lands there and a screen reader reads the label and the error.
  const focusInvalid = () => {
    const bad = document.querySelector('[aria-invalid="true"]');
    if (bad) bad.focus();
  };
  const landed = () => requestAnimationFrame(focusInvalid);
  if (document.readyState === "complete") landed();
  else window.addEventListener("load", landed);
  document.addEventListener("hub:swapped", focusInvalid);

  // The status light's tooltip opens in CSS; Escape hides it until the pointer or focus leaves.
  const light = document.querySelector(".lights");
  for (const leave of ["pointerleave", "blur"]) {
    light?.addEventListener(leave, () => light.classList.remove("quiet"));
  }

  // A rulebook's PDF: fill in its name and hash here. The file is never sent.
  const pdf = document.querySelector("[data-pdf]");
  if (pdf && window.crypto?.subtle) {
    pdf.hidden = false;
    pdf.querySelector("input").addEventListener("change", async (event) => {
      const [file] = event.target.files;
      if (!file) return;
      const hash = await crypto.subtle.digest("SHA-256", await file.arrayBuffer());
      const hex = [...new Uint8Array(hash)].map((b) => b.toString(16).padStart(2, "0")).join("");
      const form = event.target.form;
      form.elements.source_name.value = file.name;
      form.elements.source_sha256.value = hex;
    });
  }

  // Keyboard shortcuts: / search, N new log entry, [ collapse the rail.
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") { hideTips(null); light?.classList.add("quiet"); }
    if (event.ctrlKey || event.metaKey || event.altKey || event.isComposing) return;
    const t = event.target;
    if (t.closest?.("input, textarea, select, [contenteditable]")) return;
    if (event.key === "/") {
      const box = document.getElementById("q");
      if (box && box.offsetParent !== null) { event.preventDefault(); box.focus(); box.select(); }
      else { const link = document.querySelector(".searchbtn"); if (link) { event.preventDefault(); link.click(); } }
    } else if (event.key === "n" || event.key === "N") {
      const link = document.querySelector("[data-key=n]");
      if (link) { event.preventDefault(); link.click(); }
    } else if (event.key === "[" && toggle && toggle.offsetParent !== null) {
      event.preventDefault(); flipRail();
    }
  });
})();
