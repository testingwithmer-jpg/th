(() => {
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];

  // Menu
  const button = $(".menu-button"), menu = $("#menu");
  if (button) button.addEventListener("click", () => {
    const open = menu.classList.toggle("open");
    button.setAttribute("aria-expanded", open);
    button.textContent = open ? "Close" : "Menu";
  });

  const tab = $(".citybar [aria-current]");
  if (tab) tab.parentElement.scrollLeft = tab.offsetLeft - 40;

  // Photographs wait inside a template until they are needed, so a phone does not download them all at once.
  const ready = box => {
    const t = $("template", box);
    if (t) { box.append(t.content.cloneNode(true)); t.remove(); $$("img", box).forEach(i => { i.loading = "eager"; }); }
    const i = $("img", box);
    return i ? i.decode().catch(() => {}) : Promise.resolve();
  };
  // Front page: each city name brings up its photograph
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const hero = $("[data-hero]");
  if (hero) {
    const names = $$(".names a", hero), pics = $$(".cover-pics > div", hero), line = $(".cover-line", hero);
    let at = 0, held = false;
    const show = i => {
      at = i;
      names.forEach((n, k) => n.classList.toggle("on", k === i));
      ready(pics[i]).then(() => { if (at === i) { pics.forEach((p, k) => p.classList.toggle("on", k === i)); ready(pics[(i + 1) % pics.length]); } });
      $("span", line).textContent = names[i].dataset.thai;
      $("b", line).textContent = names[i].dataset.line;
    };
    if (!still) addEventListener("load", () => ready(pics[1]));
    names.forEach((n, i) => {
      n.addEventListener("pointerenter", e => { if (e.pointerType === "mouse") { held = true; show(i); } });
      n.addEventListener("focus", () => { if (n.matches(":focus-visible")) { held = true; show(i); } });
      n.addEventListener("blur", () => { held = false; });
    });
    $(".names", hero).addEventListener("pointerleave", () => { held = false; });
    if (!still) setInterval(() => { if (!held && !document.hidden && scrollY < innerHeight) show((at + 1) % names.length); }, 5000);
  }

  // A link to something inside a closed row opens that row first.
  const reveal = () => {
    let el = null; try { el = location.hash.length > 1 && document.getElementById(decodeURIComponent(location.hash.slice(1))); } catch {}
    if (!el) return;
    const entry = el.closest(".entry");
    if (el.matches("details")) el.open = true;
    else if (entry) $(".more", entry).open = true;
    else { const d = el.closest("details"); if (d) d.open = true; }
    if (el.closest("details") || entry) (entry || el).scrollIntoView();
  };
  addEventListener("hashchange", reveal); reveal();
  // The same link tapped twice does not change the address, so listen for the tap as well.
  document.addEventListener("click", e => { const a = e.target.closest('a[href*="#"]'); if (a && a.pathname === location.pathname && a.hash === location.hash) reveal(); });

  // Short lists on phones, with a button for the rest
  if (matchMedia("(max-width: 700px)").matches) {
    $$(".show-all").forEach(b => { const ol = b.previousElementSibling; ol.classList.add("short"); b.hidden = false; b.addEventListener("click", () => { ol.classList.remove("short"); b.remove(); }); });
    $$("[data-more]").forEach(g => {
      if (g.children.length <= Number(g.dataset.more)) return;
      g.classList.add("folded");
      const b = Object.assign(document.createElement("button"), { type: "button", className: "show-cards", textContent: "Show more articles" });
      b.addEventListener("click", () => { g.classList.remove("folded"); b.remove(); });
      g.after(b);
    });
    // On a phone every planning row starts closed.
    if (!location.hash) $$(".folds .fold[open]").forEach(d => { d.open = false; });
  }

  // Top 10 lists: the photograph follows the name, and moves down the list by itself while it is on screen.
  $$("[data-ranks]").forEach((panel, n) => {
    const names = $$("li a", panel), pics = $$(".shot div", panel);
    let at = 0, held = false, seen = false;
    const show = i => { at = i; names.forEach((a, k) => a.classList.toggle("on", k === i)); ready(pics[i]).then(() => { if (at === i) pics.forEach((p, k) => p.classList.toggle("on", k === i)); }); };
    names.forEach((a, i) => {
      a.addEventListener("pointerenter", e => { if (e.pointerType === "mouse") { held = true; show(i); } });
      a.addEventListener("focus", () => { if (a.matches(":focus-visible")) { held = true; show(i); } });
      a.addEventListener("blur", () => { held = false; });
    });
    panel.addEventListener("pointerleave", () => { held = false; });
    new IntersectionObserver(([e]) => { seen = e.isIntersecting; }, { threshold: .2 }).observe(panel);
    if (!still) setTimeout(() => setInterval(() => { if (seen && !held && !document.hidden) show((at + 1) % names.length); }, 3600), n * 1200);
  });

  // Front page map: the month colours the pins, and a pin brings up its card
  const now = String(new Date().getMonth() + 1), atlas = $("[data-seasons]");
  if (atlas) {
    const seasons = JSON.parse(atlas.dataset.seasons), word = { good: "Go", mixed: "Mixed", poor: "Avoid" };
    const pins = $$("[data-pin]", atlas), cards = $$("[data-card]", atlas), months = $$(".months button", atlas);
    const pick = id => { cards.forEach(c => { if (c.dataset.card === id) ready($(".shot", c)); c.classList.toggle("on", c.dataset.card === id); }); pins.forEach(p => p.classList.toggle("on", p.dataset.pin === id)); };
    const month = m => {
      months.forEach(b => b.setAttribute("aria-pressed", b.dataset.month === m));
      pins.forEach(p => { p.classList.remove("good", "mixed", "poor"); p.classList.add(seasons[p.dataset.pin][m - 1][0]); });
      cards.forEach(c => { const [lv, text] = seasons[c.dataset.card][m - 1], tag = $(".lv", c); tag.className = "lv " + lv; tag.textContent = word[lv]; $("p", c).textContent = text; });
    };
    month(now);
    months.forEach(b => b.addEventListener("click", () => {
      month(b.dataset.month);
      // If the open card is a poor choice for this month, move to a better one.
      const on = $(".on[data-pin]", atlas);
      if (on.classList.contains("poor")) pick((pins.find(p => p.classList.contains("good")) || on).dataset.pin);
    }));
    pins.forEach(p => {
      ["pointerenter", "focus"].forEach(t => p.addEventListener(t, () => pick(p.dataset.pin)));
      // On a phone the first tap shows the card, and the card opens the city.
      p.addEventListener("click", e => { if (matchMedia("(hover: none)").matches) { e.preventDefault(); pick(p.dataset.pin); } });
    });
  }
  $(`.year [data-month="${now}"]`)?.classList.add("now");

  // Back returns to the page the visitor came from on this site, or to the section if they arrived from elsewhere.
  const back = $(".back");
  if (back) back.addEventListener("click", e => {
    let same = false;
    try { same = new URL(document.referrer).origin === location.origin; } catch {}
    if (same && history.length > 1) { e.preventDefault(); history.back(); }
  });

  // Counting. Open any page with ?count=off to leave yourself out on this device, ?count=on to undo.
  const code = document.body.dataset.count;
  const store = { get(k) { try { return localStorage.getItem(k); } catch { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch {} } };
  const wish = new URLSearchParams(location.search).get("count");
  if (wish) store.set("count", wish);
  const local = /^(localhost|127\.|192\.168\.|10\.)/.test(location.hostname);
  const active = code && store.get("count") !== "off" && !location.pathname.startsWith("/reports") && (!local || window.TEST_COUNT);
  const queue = [];
  let timer = null;
  const send = (path, title, event) => {
    const q = new URLSearchParams({ p: path, t: title, e: event ? "true" : "false", r: event ? "" : document.referrer,
      s: screen.width, b: navigator.webdriver && !window.TEST_COUNT ? 151 : 0, q: event ? "" : location.search, rnd: Math.random().toString(36).slice(2, 8) });
    const url = (window.TEST_COUNT || `https://${code}.goatcounter.com/count`) + "?" + q;
    if (!(navigator.sendBeacon && navigator.sendBeacon(url))) new Image().src = url;
  };
  // The counter accepts four calls a second, so views wait in line. Clicks go straight away.
  const drain = () => {
    const next = queue.shift();
    if (!next) { timer = null; return; }
    send(...next);
    timer = setTimeout(drain, 400);
  };
  const later = (...args) => { queue.push(args); if (!timer) timer = setTimeout(drain, 400); };

  if (active) {
    const canonical = $('link[rel="canonical"]');
    send(canonical ? new URL(canonical.href).pathname : location.pathname, document.title, false);
    // One signal per visit, so the owner can see how many people came, not only how many pages they opened.
    let met = false; try { met = sessionStorage.getItem("met"); sessionStorage.setItem("met", "1"); } catch {}
    if (!met) send("viewer", "Viewer", true);
    const name = el => (el.closest(".entry") ? $("h2", el.closest(".entry")) : $("h1,h2,h3", el) || $("h1"))?.textContent.trim() || document.title;
    const watcher = new IntersectionObserver(entries => entries.forEach(e => {
      if (!e.isIntersecting) { clearTimeout(e.target.seenTimer); return; }
      // Seen means on screen for one second.
      e.target.seenTimer = setTimeout(() => { watcher.unobserve(e.target); later("seen/" + e.target.dataset.seen, name(e.target), true); }, 1000);
    }), { rootMargin: "-25% 0px -25% 0px" });
    $$("[data-seen]").forEach(el => watcher.observe(el));
    const click = e => {
      const a = e.target.closest("[data-click]");
      if (a && (e.type !== "auxclick" || e.button === 1)) send("click/" + a.dataset.click, a.textContent.trim() || a.getAttribute("aria-label") || "", true);
    };
    document.addEventListener("click", click, true);
    document.addEventListener("auxclick", click, true);
  }

  // Banners stop showing the day after they end, even before the next rebuild.
  const today = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Bangkok" }).format(new Date());
  $$("[data-until]").forEach(b => { if (b.dataset.until < today) b.remove(); });

  // Photo viewer
  if ($("[data-zoom]") && window.HTMLDialogElement) {
    const box = document.createElement("dialog");
    box.className = "zoom";
    box.innerHTML = '<img alt=""><form method="dialog"><p></p><button class="button">Close</button></form>';
    document.body.append(box);
    box.addEventListener("click", e => { if (e.target === box) box.close(); });
    $$("[data-zoom]").forEach(a => a.addEventListener("click", e => {
      if (e.metaKey || e.ctrlKey) return;
      e.preventDefault();
      const alt = $("img", a).alt;
      $("img", box).src = a.href;
      $("img", box).alt = alt;
      $("p", box).textContent = alt;
      box.showModal();
    }));
  }

  // Search
  const input = $("#q");
  if (input) {
    const out = $("#results"), count = $("#count");
    let index;
    const run = async () => {
      const words = input.value.toLowerCase().split(/\s+/).filter(w => w.length > 1);
      out.replaceChildren();
      count.textContent = "";
      if (!words.length) return;
      index ||= await (await fetch("/search.json")).json();
      const hits = index.map(x => {
        const t = x.t.toLowerCase(), rest = (x.d + " " + x.k).toLowerCase();
        return { x, score: words.every(w => t.includes(w) || rest.includes(w)) ? words.reduce((s, w) => s + (t.includes(w) ? 5 : 1), 0) : 0 };
      }).filter(h => h.score).sort((a, b) => b.score - a.score).slice(0, 25);
      count.textContent = hits.length ? `${hits.length} ${hits.length === 1 ? "result" : "results"}` : "Nothing matches. Try fewer words, or a place name.";
      out.append(...hits.map(({ x }) => {
        const li = document.createElement("li"), a = document.createElement("a"), p = document.createElement("p");
        a.href = x.u; a.textContent = x.t; p.textContent = x.d; li.append(a, p);
        return li;
      }));
    };
    input.value = new URLSearchParams(location.search).get("q") || "";
    input.addEventListener("input", run);
    $("form[role=search]").addEventListener("submit", e => { e.preventDefault(); history.replaceState(null, "", "?q=" + encodeURIComponent(input.value)); run(); });
    run();
  }
})();
