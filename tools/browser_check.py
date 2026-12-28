"""Opens every page in Safari's engine (WebKit), Firefox and Chrome at phone, tablet and desktop sizes.
Writes browser-check/report.txt and sample pictures. Runs in GitHub Actions."""
import http.server, threading, functools, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parent.parent
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8199), functools.partial(Quiet, directory=str(root)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
pages = ["/"] + sorted("/" + p.parent.name + "/" for p in root.glob("*/index.html") if p.parent.name not in ("sections", "stories", "places", "businesses", "hotels", "guides")) + sorted("/" + str(p.relative_to(root)) for d in ("sections", "stories", "places", "businesses", "hotels", ".")
                       for p in (root / d).glob("*.html") if p.name != "index.html")
pages = [u for u in pages if 'http-equiv="refresh"' not in (root / (u.lstrip("/") + ("index.html" if u.endswith("/") else ""))).read_text(encoding="utf-8")]
JS = """async () => {
  document.querySelectorAll('img').forEach(i => i.loading = 'eager');
  await Promise.all([...document.images].filter(i => i.src && !i.complete).map(i => new Promise(r => { i.onload = i.onerror = r; setTimeout(r, 8000); })));
  const out = [];
  if (document.documentElement.scrollWidth > innerWidth + 1) out.push('scrolls sideways by ' + (document.documentElement.scrollWidth - innerWidth));
  for (const i of document.images) if (i.getAttribute('src')) {
    const b = i.getBoundingClientRect();
    if (!i.naturalWidth) out.push('missing ' + i.src);
    else if (i.offsetParent && (b.width < 20 || b.height < 20)) out.push('collapsed ' + i.src);
  }
  if (getComputedStyle(document.querySelector('.site-head')).backgroundColor === 'rgba(0, 0, 0, 0)') out.push('styles did not load');
  if (!document.fonts.check('600 20px Kanit')) out.push('font missing');
  for (const e of document.querySelectorAll('h1,h2,h3:not(.sr),h4,.button,.actions a,.points li,.tiles span')) if (e.offsetParent && e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).display !== 'inline') out.push('text cut: ' + e.textContent.trim().slice(0, 40));
  // Anything tappable on a front page must be big enough for a thumb.
  if (innerWidth < 500) for (const e of document.querySelectorAll('.names a,.months button,.citybar a,.button,.pause,.menu-button')) if (e.offsetParent && e.getBoundingClientRect().height < 36) out.push('small to tap: ' + e.textContent.trim().slice(0, 30));
  return out;
}"""
out = root / "browser-check"; out.mkdir(exist_ok=True)
lines, bad = [], 0
with sync_playwright() as p:
    for engine in ("webkit", "firefox", "chromium"):
        b = getattr(p, engine).launch()
        for w, h in ((320, 568), (360, 740), (390, 844), (430, 932), (844, 390), (820, 1180), (1280, 800), (1920, 1080)):
            pg = b.new_page(viewport={"width": w, "height": h}); errs = []
            pg.on("pageerror", lambda e: errs.append("script error: " + str(e)[:120]))
            for u in pages:
                errs.clear(); pg.goto("http://127.0.0.1:8199" + u)
                found = pg.evaluate(JS) + errs
                for f in found: lines.append(f"{engine} {w} {u}: {f}"); bad += 1
                if engine != "chromium" and w in (390, 1280) and u in ("/", "/bangkok/", "/phuket/", "/chiang-mai/", "/sections/phuket-tailors.html", "/sections/shopping.html", "/stories/bangrak-bespoke-tailor.html", "/lists.html"):
                    pg.screenshot(path=str(out / f"{engine}-{w}-{u.strip('/').replace('/', '_') or 'home'}.png"), clip={"x": 0, "y": 0, "width": w, "height": h * 3}, full_page=True)
            pg.goto("http://127.0.0.1:8199/"); pg.wait_for_timeout(1500)
            lines.append(f"note: {engine} {w}: city video " + str(pg.evaluate("(() => { const v = document.querySelector('.layer.on video'); return v ? (v.classList.contains('ready') ? 'plays' : 'photo shown, video state ' + v.readyState + ' error ' + (v.error && v.error.code)) : 'not started'; })()")))
            if pg.evaluate("document.querySelector('.pause').classList.contains('off')"): lines.append(f"{engine} {w}: video button shows the wrong icon"); bad += 1
            pg.click(".pause")
            if pg.inner_text(".pause").strip() != "Play video" or pg.evaluate("[...document.querySelectorAll('video')].some(v => !v.paused)"): lines.append(f"{engine} {w}: video does not pause"); bad += 1
            fold = pg.evaluate("Math.round(document.querySelector('.names li:last-child').getBoundingClientRect().bottom) - innerHeight")
            if fold > 0 and h > w: lines.append(f"{engine} {w}: last city name is {fold}px below the screen"); bad += 1
            pg.click('.months button[data-month="7"]')
            if not pg.is_visible('.month[data-month="7"]'): lines.append(f"{engine} {w}: month picker does not change"); bad += 1
            if w < 1080:
                pg.click(".menu-button"); ok = pg.is_visible("#menu a")
                if not ok: lines.append(f"{engine} {w}: menu does not open"); bad += 1
            pg.goto("http://127.0.0.1:8199/sections/shopping.html"); pg.click(".photos a"); pg.wait_for_timeout(300)
            if not pg.is_visible("dialog.zoom"): lines.append(f"{engine} {w}: photo viewer does not open"); bad += 1
            pg.goto("http://127.0.0.1:8199/search.html?q=tailor"); pg.wait_for_timeout(600)
            if not pg.locator("#results li").count(): lines.append(f"{engine} {w}: search shows nothing"); bad += 1
            pg.close()
        b.close()
lines.insert(0, f"{len(pages)} pages, 3 browsers, 8 screen sizes, {bad} problems")
(out / "report.txt").write_text("\n".join(lines) + "\n"); print("\n".join(lines[:60]))
