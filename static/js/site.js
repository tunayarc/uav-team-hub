// Small enhancements for every page (DESIGN.md). Everything works without them.
(() => {
  const root = document.documentElement;

  // Phase bar: hovering, focusing or tapping a stage shows its dates in the readout.
  const readout = document.querySelector(".phases .readout");
  if (readout) {
    const show = (el) => { readout.textContent = el.dataset.readout; };
    const reset = () => { readout.textContent = readout.dataset.default; };
    document.querySelectorAll(".ph button").forEach((el) => {
      el.addEventListener("mouseenter", () => show(el));
      el.addEventListener("focus", () => show(el));
      el.addEventListener("click", () => show(el));
      el.addEventListener("mouseleave", () => { if (document.activeElement !== el) reset(); });
      el.addEventListener("blur", reset);
    });
  }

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
    try { localStorage.setItem("rail", root.dataset.rail || "expanded"); } catch (e) { /* private mode */ }
    sync();
  };
  toggle?.addEventListener("click", flipRail);
  sync();

  // Keyboard shortcuts: / search, N new log entry, [ collapse the rail.
  document.addEventListener("keydown", (event) => {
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
