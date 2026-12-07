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

  const title = form.querySelector("[name=title]");
  if (title && matchMedia("(min-width: 761px)").matches) title.focus();
})();
