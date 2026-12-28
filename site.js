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

  // Remember the last city, and offer it on the front page.
  const memory = { get() { try { return localStorage.getItem("city"); } catch { return null; } }, set(v) { try { localStorage.setItem("city", v); } catch {} } };
  const here = document.body.dataset.city, last = $(".last");
  if (here) memory.set(here);
  if (last) {
    const door = memory.get() && $(`.names a[href="/${CSS.escape(memory.get())}/"]`);
    if (door) { const a = $("a", last); a.href = door.getAttribute("href"); a.textContent = "Back to " + door.dataset.name; last.hidden = false; }
  }
  const tab = $(".citybar [aria-current]");
  if (tab) tab.parentElement.scrollLeft = tab.offsetLeft - 40;

  // City videos. Nothing downloads until the picture is on screen, and people who save data or avoid motion keep the photo.
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches, saver = navigator.connection?.saveData;
  const pause = $(".pause");
  let stopped = Boolean(calm || saver);
  const play = box => {
    let v = $("video", box);
    if (stopped) return;
    if (!v) {
      v = document.createElement("video");
      v.muted = v.loop = v.playsInline = true;
      v.setAttribute("aria-hidden", "true");
      v.tabIndex = -1;
      v.src = box.dataset.loop + (innerWidth <= 800 ? "-small" : "") + ".mp4?v=" + box.dataset.v;
      v.addEventListener("playing", () => v.classList.add("ready"), { once: true });
      box.append(v);
    }
    v.play().catch(() => {});
  };
  const hush = box => $("video", box)?.pause();
  const board = $(".board"), stage = $(".stage .loop");
  let resume = () => {}, halt = () => {};
  if (stage) { resume = () => play(stage); halt = () => hush(stage); }
  if (board) {
    const names = $$(".names a"), layers = $$(".layer");
    let at = 0, timer = null, held = false;
    const show = i => {
      at = i;
      names.forEach((n, k) => n.classList.toggle("on", k === i));
      layers.forEach((l, k) => { l.classList.toggle("on", k === i); if (k === i) play($(".loop", l)); else setTimeout(() => { if (at !== k) hush($(".loop", l)); }, 700); });
    };
    const turn = () => { clearInterval(timer); if (!stopped) timer = setInterval(() => { if (!held) show((at + 1) % names.length); }, 6000); };
    names.forEach((n, i) => {
      n.addEventListener("pointerenter", e => { if (e.pointerType === "mouse") { held = true; show(i); } });
      n.addEventListener("focus", () => { held = true; show(i); });
      n.addEventListener("blur", () => { held = false; });
    });
    $(".names").addEventListener("pointerleave", () => { held = false; turn(); });
    resume = () => { play($(".loop", layers[at])); turn(); };
    halt = () => { clearInterval(timer); layers.forEach(l => hush($(".loop", l))); };
  }
  const screen1 = board || $(".stage");
  if (screen1) {
    new IntersectionObserver(([e]) => e.isIntersecting ? resume() : halt()).observe(screen1);
    const label = () => { pause.hidden = false; pause.classList.toggle("off", stopped); $("span", pause).textContent = stopped ? "Play video" : "Pause video"; };
    label();
    pause.addEventListener("click", () => { stopped = !stopped; label(); stopped ? halt() : resume(); });
  }

  // Month planner, opened at the visitor's own month
  const months = $$(".months button"), now = String(new Date().getMonth() + 1);
  const pick = m => { months.forEach(b => b.setAttribute("aria-pressed", b.dataset.month === m)); $$(".month").forEach(d => { d.hidden = d.dataset.month !== m; }); };
  if (months.length) { pick(now); months.forEach(b => b.addEventListener("click", () => pick(b.dataset.month))); }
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
    const name = el => (el.closest(".listing") ? $("h2", el.closest(".listing")) : $("h1,h2,h3", el) || $("h1"))?.textContent.trim() || document.title;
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
