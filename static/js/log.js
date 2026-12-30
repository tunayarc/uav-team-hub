// The log form (DESIGN.md §7.1). Everything works without it: the test section is always shown
// with a few empty rows. With it: the test section follows the chosen type, "Add" clones a row,
// and the title takes focus on a desktop (on a phone the keyboard would cover the type chips).
(() => {
  const form = document.getElementById("entry-form");
  if (!form) return;
  const MAX_ROWS = 20;

  const tests = document.getElementById("test-fields");
  const radios = form.querySelectorAll("input[name=type]");
  const sync = () => {
    const chosen = form.querySelector("input[name=type]:checked");
    const isTest = !chosen || chosen.value === "test";
    tests.hidden = !isTest;
    if (isTest && !tests.dataset.touched) tests.open = true;
  };
  tests.querySelector("summary").addEventListener("click", () => { tests.dataset.touched = "1"; });
  radios.forEach((r) => r.addEventListener("change", sync));
  sync();

  // "Add a row": copy the empty row of the Django formset, renumbered, up to the server's limit.
  form.querySelectorAll("[data-add]").forEach((button) => {
    const prefix = button.dataset.add;
    const total = form.querySelector(`[name=${prefix}-TOTAL_FORMS]`);
    const template = form.querySelector(`template[data-empty=${prefix}]`);
    const rows = form.querySelector(`[data-rows=${prefix}]`);
    button.hidden = false;
    button.addEventListener("click", () => {
      const n = Number(total.value);
      if (n >= MAX_ROWS) return;
      const row = template.content.firstElementChild.cloneNode(true);
      row.querySelectorAll("[name], [id], [for]").forEach((el) => {
        for (const attr of ["name", "id", "for"]) {
          const value = el.getAttribute(attr);
          if (value) el.setAttribute(attr, value.replace("__prefix__", String(n)));
        }
      });
      rows.append(row);
      total.value = String(n + 1);
      if (n + 1 >= MAX_ROWS) button.hidden = true;
      row.querySelector("select, input").focus();
    });
  });

  // Capability results as chips: one tap cycles none -> Success -> Partial -> Failed -> none.
  // The <select> stays in the form (same name, same values) and is what gets submitted; without
  // this script the selects are shown as they are.
  const STATES = [
    ["", "todo", "Not tested"],
    ["success", "pass", "Success"],
    ["partial", "partial", "Partial"],
    ["failed", "fail", "Failed"],
  ];
  const live = document.getElementById("results-live");
  const icon = (name) => {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("class", "i");
    svg.setAttribute("aria-hidden", "true");
    const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
    use.setAttribute("href", `#i-${name}`);
    svg.append(use);
    return svg;
  };
  form.querySelectorAll(".res-f").forEach((cell) => {
    const select = cell.querySelector("select");
    const label = cell.querySelector(".res-l");
    if (!select || !label) return;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "capchip";
    const name = document.createElement("span");
    name.textContent = label.firstChild.textContent.trim();
    // The spoken name must contain the visible one, or voice control cannot find the button.
    const seen = name.textContent, long = select.dataset.full || "";
    const full = long.toLowerCase().includes(seen.toLowerCase()) ? long : seen;
    const paint = (say) => {
      const state = STATES.find((s) => s[0] === select.value) || STATES[0];
      button.dataset.state = state[1];
      button.replaceChildren(icon(state[1]), name);
      button.setAttribute("aria-label", `${full}: ${state[2]}. Press to change.`);
      if (say && live) live.textContent = `${full}: ${state[2]}`;
    };
    button.addEventListener("click", () => {
      const at = STATES.findIndex((s) => s[0] === select.value);
      select.value = STATES[(at + 1) % STATES.length][0];
      paint(true);
    });
    label.hidden = true;
    label.after(button);
    paint(false);
  });

  // Warn before leaving with unsaved changes (not when saving).
  let dirty = false;
  form.addEventListener("input", () => { dirty = true; });
  form.addEventListener("click", (e) => { if (e.target.closest(".capchip, .add-row")) dirty = true; });
  form.addEventListener("submit", () => { dirty = false; });
  window.addEventListener("beforeunload", (e) => { if (dirty) e.preventDefault(); });

  const title = form.querySelector("[name=title]");
  if (title && matchMedia("(min-width: 761px)").matches) title.focus();
})();
