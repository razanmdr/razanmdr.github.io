const L = Object.assign({ menu: "Menü", close: "Schließen", more: "Mehr lesen", less: "Weniger" }, window.I18N);

// Thesis console: switch the language of the tool description
(() => {
  const out = document.getElementById("schema-desc");
  if (!out) return;
  const desc = {
    de: "Sucht Produkte im Katalog nach Kategorie und Preis.",
    en: "Searches the product catalog by category and price.",
  };
  const buttons = document.querySelectorAll(".toggle button");
  buttons.forEach((b) =>
    b.addEventListener("click", () => {
      buttons.forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
      out.innerHTML = '<span class="k">search_products</span>: "' + desc[b.dataset.lang] + '"';
    })
  );
})();

// Focus by role (data / ai / qa): filters projects and career; ?fokus=data|ki|qa makes a direct link
(() => {
  const buttons = [...document.querySelectorAll(".focus button")];
  const items = [...document.querySelectorAll("[data-roles]")];
  const list = [...document.querySelectorAll("#project-list > li")];
  const more = document.getElementById("show-all");
  const LIMIT = window.matchMedia("(max-width: 640px)").matches ? 4 : 8;
  const toKey = { data: "data", ki: "ai", ai: "ai", qa: "qa" };
  const toParam = { data: "data", ai: "ki", qa: "qa" };
  let focus = toKey[new URLSearchParams(location.search).get("fokus")] || "all";
  let expanded = false;
  const render = () => {
    buttons.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.focus === focus)));
    items.forEach((el) => { el.hidden = focus !== "all" && !el.dataset.roles.split(" ").includes(focus); });
    if (focus === "all") {
      let shown = 0;
      list.forEach((li) => { li.hidden = !expanded && shown++ >= LIMIT; });
    }
    if (more) more.hidden = expanded || focus !== "all" || list.length <= LIMIT;
    const wrap = document.getElementById("weitere");
    if (wrap) wrap.hidden = list.length > 0 && list.every((li) => li.hidden);
  };
  buttons.forEach((b) =>
    b.addEventListener("click", () => {
      focus = b.dataset.focus;
      const url = new URL(location.href);
      if (focus === "all") url.searchParams.delete("fokus"); else url.searchParams.set("fokus", toParam[focus]);
      history.replaceState(null, "", url);
      render();
    })
  );
  if (more) more.addEventListener("click", () => { expanded = true; render(); list[LIMIT] && list[LIMIT].querySelector("a")?.focus(); });
  render();
})();

// Mobile menu
(() => {
  const btn = document.getElementById("menu-toggle");
  const nav = document.getElementById("nav-links");
  if (!btn || !nav) return;
  const setOpen = (open) => {
    nav.classList.toggle("open", open);
    btn.setAttribute("aria-expanded", String(open));
    btn.textContent = open ? L.close : L.menu;
  };
  btn.addEventListener("click", () => setOpen(!nav.classList.contains("open")));
  nav.querySelectorAll("a").forEach((a) => a.addEventListener("click", () => setOpen(false)));
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && nav.classList.contains("open")) { setOpen(false); btn.focus(); }
  });
})();

// Career ruler: on narrow screens start at the most recent years
(() => {
  const sc = document.querySelector(".ruler-scroll");
  if (sc && sc.scrollWidth > sc.clientWidth) sc.scrollLeft = sc.scrollWidth;
})();

// Career list on phones: tasks fold out per role
document.querySelectorAll(".tasks-btn").forEach((b) =>
  b.addEventListener("click", () => {
    const li = b.closest("li");
    const open = li.classList.toggle("open");
    b.setAttribute("aria-expanded", String(open));
    b.textContent = open ? L.less : L.more;
  })
);
