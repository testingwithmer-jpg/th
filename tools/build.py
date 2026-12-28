"""Builds thebkkguide.com from the files in content/ and templates/.

Run:  python tools/build.py          build everything
      python tools/build.py --check  check the content only, change nothing
"""
import datetime as dt
import hashlib, html, json, os, re, sys
from pathlib import Path
from urllib.parse import quote

import markdown, yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
CONTENT, ASSETS, SIZES = ROOT / "content", ROOT / "assets", ROOT / "assets" / "sizes"
WIDTHS = (480, 960, 1600)
TODAY = dt.date.fromisoformat(os.environ["BUILD_DATE"]) if os.environ.get("BUILD_DATE") else dt.datetime.now(dt.timezone(dt.timedelta(hours=7))).date()


def six_months_before(d):
    y, m = (d.year, d.month - 6) if d.month > 6 else (d.year - 1, d.month + 6)
    return dt.date(y, m, min(d.day, 28))
errors = []


def load(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


SITE = load(CONTENT / "site.yml")
DOMAIN = SITE["domain"].rstrip("/")


def day(value):
    return value if isinstance(value, dt.date) else dt.date.fromisoformat(str(value))


def nice_date(value):
    d = day(value)
    return f"{d.day} {d:%B %Y}"


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", html.unescape(re.sub("<[^>]+>", "", text)).lower()).strip("-")


# ---------------------------------------------------------------- pictures
_pics, _used = {}, set()


def picture(name):
    """Makes small, medium and large WebP copies of a picture in assets/ and remembers its size."""
    if name in _pics:
        return _pics[name]
    src = ASSETS / name
    if not src.is_file():
        errors.append(f"Picture not found: assets/{name}")
        _pics[name] = {"src": "", "srcset": "", "large": "", "w": 3, "h": 2}
        return _pics[name]
    data = src.read_bytes()
    base = f"{slugify(src.stem)}-{hashlib.md5(data).hexdigest()[:6]}"
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im)
        w, h = im.size
        widths = [x for x in WIDTHS if x < w] + ([min(w, WIDTHS[-1])] if w <= WIDTHS[-1] else [])
        SIZES.mkdir(exist_ok=True)
        files = []
        for width in widths:
            out = SIZES / f"{base}-{width}.webp"
            if not out.exists():
                im.convert("RGB").resize((width, round(h * width / w)), Image.Resampling.LANCZOS).save(
                    out, "WEBP", quality=80, method=5)
            files.append((width, f"/assets/sizes/{out.name}"))
            _used.add(out.name)
    mid = next((f for f in files if f[0] >= 960), files[-1])
    _pics[name] = {"src": mid[1], "srcset": ", ".join(f"{u} {x}w" for x, u in files),
                   "large": files[-1][1], "w": w, "h": h}
    return _pics[name]


def img(name, alt, sizes="(max-width: 700px) 100vw, 50vw", eager=False):
    p = picture(name)
    load_attr = 'loading="eager" fetchpriority="high"' if eager else 'loading="lazy"'
    return Markup(f'<img src="{p["src"]}" srcset="{p["srcset"]}" sizes="{sizes}" width="{p["w"]}" '
                  f'height="{p["h"]}" alt="{html.escape(alt or "", quote=True)}" {load_attr} decoding="async">')


# ---------------------------------------------------------------- content
CREDITS = load(CONTENT / "photo-credits.yml") or {}


def render_md(text):
    md = markdown.Markdown(extensions=["tables", "sane_lists", "smarty"],
                           extension_configs={"smarty": {"smart_dashes": False, "smart_ellipses": False}})
    out = md.convert(text)
    toc = []

    def add_id(m):
        ident = slugify(m.group(1))
        toc.append({"id": ident, "text": Markup(m.group(1))})
        return f'<h2 id="{ident}">{m.group(1)}</h2>'
    out = re.sub(r"<h2>(.*?)</h2>", add_id, out)
    out = out.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")
    out = re.sub(r'<a href="(https?://[^"]+)"', r'<a href="\1" target="_blank" rel="noopener"', out)
    return Markup(out), toc


def read_articles():
    items = []
    for path in sorted((CONTENT / "articles").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
        if not m:
            errors.append(f"{path.name}: the settings block between the --- lines is missing")
            continue
        a = yaml.safe_load(m.group(1))
        for key in ("title", "description", "section", "date", "image", "image_alt"):
            if not a.get(key):
                errors.append(f"{path.name}: '{key}' is missing")
        if a.get("draft"):
            continue
        a["slug"], a["url"] = path.stem, f"/stories/{path.stem}.html"
        a["date"], a["updated"] = day(a["date"]), day(a.get("updated") or a["date"])
        if a["date"] > TODAY:
            continue  # scheduled for later
        if a["section"] not in SITE["sections"]:
            errors.append(f"{path.name}: section '{a['section']}' does not exist")
        a["raw"] = m.group(2)
        a["html"], a["toc"] = render_md(m.group(2))
        a["credit"] = CREDITS.get(a["image"])
        a.setdefault("partner", False)
        # Older than six months goes to the archive, unless it is a client feature or marked keep: true.
        a["archived"] = not a["partner"] and not a.get("keep") and max(a["date"], a["updated"]) < six_months_before(TODAY)
        for key in ("faq", "sources", "places", "gallery"):
            a[key] = a.get(key) or []
        for key in ("author", "answer", "facts", "facts_title", "cta", "listing"):
            a.setdefault(key, None)
        items.append(a)
    items.sort(key=lambda a: (a["date"], a["updated"], a["slug"]), reverse=True)
    return items


PROFILE_SECTION = {"hotels": "hotels"}


def read_profiles():
    out = {}
    for path in sorted((CONTENT / "profiles").glob("*.yml")):
        p = load(path)
        p["slug"], p["url"] = path.stem, f"/{p['kind']}/{path.stem}.html"
        c = p["category"].lower()
        p["section"] = ("hotels" if c.startswith("hotel") else "wellness" if "massage" in c else
                        "food-drink" if c.startswith("food") else "neighbourhoods" if c.startswith("neigh") else
                        "shopping" if c.startswith(("shop", "tailor")) else "things-to-do")
        p["tailor"] = c.startswith("tailor")
        p["html"], _ = render_md(p["body"])
        p["credit"] = CREDITS.get(p["photo"]["file"])
        p["gallery"] = p.get("gallery") or []
        out[path.stem] = p
    return out


def read_lists():
    out = {}
    for path in sorted((CONTENT / "listings").glob("*.yml")):
        L = load(path)
        L.setdefault("show_prices", False)
        for n, item in enumerate(L["items"], 1):
            item["rank"] = n
            item["photos"] = item.get("photos") or []
            item.setdefault("turnaround", None)
            item.setdefault("area", item["category"].split(", ", 1)[-1])
            item["price"] = ", ".join(h for h in item["highlights"] if "฿" in h)
            for key in ("landmark", "hours", "address", "note", "headline", "old_anchor", "partner", "area_photo"):
                item.setdefault(key, None)
        out[L["key"]] = L
    return out


def read_ads():
    live = []
    for ad in load(CONTENT / "ads.yml") or []:
        if day(ad["start"]) <= TODAY <= day(ad["end"]):
            live.append(ad)
    return live


# ---------------------------------------------------------------- style check
BANNED = {"\u2014": "em dash", "\u2013": "en dash", "\u2192": "arrow", "\u2197": "arrow", "\u00b7": "middle dot",
          "\u2026": "ellipsis character"}
BANNED_WORDS = ["delve", "nestled", "tapestry", "bustling", "hidden gem", "vibrant", "a testament to", "look no further",
                "whether you're", "in conclusion", "unlock", "elevate your", "must-visit", "game-changer", "embark on"]


def style_check(articles, lists, profiles):
    files = [p for p in CONTENT.rglob("*") if p.suffix in (".md", ".yml")] + list((ROOT / "templates").glob("*.html"))
    for path in files:
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for ch, name in BANNED.items():
                if ch in line:
                    errors.append(f"{path.relative_to(ROOT)} line {n}: remove the {name}")
    cutoff = dt.date(2026, 12, 20)
    for a in articles:
        if a["date"] < cutoff or a["partner"]:
            continue
        low = a["raw"].lower() + " " + a["description"].lower()
        for word in BANNED_WORDS:
            if word in low:
                errors.append(f"articles/{a['slug']}.md: rewrite the sentence with '{word}'")
        if not a["answer"]:
            errors.append(f"articles/{a['slug']}.md: add an 'answer' of two to four sentences")
        if len(a["sources"]) < 2:
            errors.append(f"articles/{a['slug']}.md: list at least two sources")
        if len(a["raw"].split()) < 300:
            errors.append(f"articles/{a['slug']}.md: under 300 words, too thin to publish")
        if len(a["description"]) > 230:
            errors.append(f"articles/{a['slug']}.md: description is over 230 characters")
        for p in a["places"]:
            if p not in profiles:
                errors.append(f"articles/{a['slug']}.md: place '{p}' has no profile")


# ---------------------------------------------------------------- structured data
def ld(*blocks):
    data = {"@context": "https://schema.org", "@graph": [b for b in blocks if b]}
    return Markup('<script type="application/ld+json">' +
                  json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>")


ORG = {"@type": "Organization", "@id": DOMAIN + "/#publisher", "name": SITE["name"], "url": DOMAIN + "/",
       "email": SITE["email"], "logo": {"@type": "ImageObject", "url": DOMAIN + "/icon-512.png"},
       "alternateName": ["BKK Guide", "thebkkguide.com"],
       "publishingPrinciples": DOMAIN + "/editorial-policy.html"}


def crumbs(*pairs):
    pairs = (("Home", "/"),) + pairs
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": n, "item": DOMAIN + u} for i, (n, u) in enumerate(pairs, 1)]}


def section_url(key):
    return "/" + (SITE["sections"][key].get("url") or f"sections/{key}.html")


def faq_ld(items):
    return {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q["q"], "acceptedAnswer": {
        "@type": "Answer", "text": q["a"]}} for q in items]} if items else None


def article_ld(a):
    sec = SITE["sections"][a["section"]]
    art = {"@type": "Article", "headline": a["title"], "description": a["description"],
           "image": DOMAIN + picture(a["image"])["large"], "datePublished": str(a["date"]), "dateModified": str(a["updated"]),
           "author": {"@id": ORG["@id"]}, "publisher": {"@id": ORG["@id"]}, "mainEntityOfPage": DOMAIN + a["url"],
           "articleSection": sec["title"], "inLanguage": "en"}
    if a["sources"]:
        art["citation"] = [s["url"] for s in a["sources"]]
    faq = faq_ld(a["faq"])
    return ld(ORG, art, faq, crumbs((sec["title"], section_url(a["section"])), (a["title"], a["url"])))


def list_ld(L):
    kind = L["type"]
    items = []
    for it in L["items"]:
        links = {l["type"]: l["url"] for l in it["links"]}
        biz = {"@type": kind, "name": it["name"], "description": it["text"], "address": it["address"] or it["location"],
               "url": links.get("website", f"{DOMAIN}/{L['url']}#{it['id']}")}
        if it["photos"]:
            biz["image"] = DOMAIN + picture(it["photos"][0]["file"])["src"]
        if "call" in links:
            biz["telephone"] = links["call"][4:]
        same = [links[k] for k in ("instagram", "facebook", "tiktok") if k in links]
        if same:
            biz["sameAs"] = same
        items.append({"@type": "ListItem", "position": it["rank"], "item": biz})
    return ld(ORG, {"@type": "ItemList", "name": f"{L['title']} ({L['edition']})", "numberOfItems": len(items),
                    "itemListElement": items}, faq_ld(L["faq"]), {"@type": "WebPage", "name": L["title"], "description": L["answer"], "dateModified": str(L["updated"]),
                    "url": f"{DOMAIN}/{L['url']}", "publisher": {"@id": ORG["@id"]}, "inLanguage": "en"}, crumbs(("Top 10 lists", "/lists.html"), (L["title"], "/" + L["url"])))


def profile_ld(p):
    kind = {"hotels": "Hotel", "food-drink": "Restaurant", "wellness": "DaySpa", "shopping": "Store"}.get(p["section"], "TouristAttraction")
    if p["section"] == "neighbourhoods":
        kind = "Place"
    biz = {"@type": kind, "name": p["name"], "description": p["summary"], "address": p["facts"].get("Address", "Bangkok, Thailand"),
           "image": DOMAIN + picture(p["photo"]["file"])["src"], "url": p["website"]}
    return ld(ORG, biz, crumbs((SITE["sections"][p["section"]]["title"], section_url(p["section"])), (p["name"], p["url"])))


# ---------------------------------------------------------------- build
def main():
    check_only = "--check" in sys.argv
    articles, profiles, lists, ads = read_articles(), read_profiles(), read_lists(), read_ads()
    style_check(articles, lists, profiles)
    if errors:
        print("Fix these before publishing:")
        for e in errors:
            print(" -", e)
        sys.exit(1)
    if check_only:
        print(f"All good: {len(articles)} articles, {len(profiles)} profiles, {sum(len(l['items']) for l in lists.values())} listings.")
        return

    live_sections = {k: s for k, s in SITE["sections"].items() if any(a["section"] == k for a in articles)}
    css_v = hashlib.md5((ROOT / "site.css").read_bytes() + (ROOT / "site.js").read_bytes()).hexdigest()[:8]
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=True, undefined=StrictUndefined,
                      trim_blocks=True, lstrip_blocks=True)

    def ads_for(place):
        return [a for a in ads if place in a["where"]][:2]

    env.globals.update(site=SITE, img=img, pic=picture, section_url=section_url, sections=SITE["sections"], live=live_sections, lists=lists,
                       profiles=profiles, articles=articles, ads_for=ads_for, v=css_v, year=TODAY.year, domain=DOMAIN, quote=quote,
                       by_slug={a["slug"]: a for a in articles})
    env.filters["nice_date"] = nice_date
    pages = []

    def write(url, template, lastmod=None, index=True, **ctx):
        path = ROOT / (url.lstrip("/") or "index.html")
        path.parent.mkdir(exist_ok=True)
        ctx.setdefault("ld", "")
        ctx.setdefault("og_image", None)
        ctx.setdefault("nav", None)
        ctx.setdefault("kind", "website")
        out = env.get_template(template).render(url=url, index=index, **ctx)
        path.write_text(re.sub(r"\n\s*\n+", "\n", out), encoding="utf-8")
        if index:
            pages.append((url, lastmod, ctx.get("og_image")))

    newest = max(a["updated"] for a in articles)
    active = [a for a in articles if not a["archived"]]
    archived = [a for a in articles if a["archived"]]
    lead = next((a for a in active if a["slug"] == SITE.get("home_lead")), (active or articles)[0])
    # Current articles first. Archived ones only fill a homepage row that would otherwise be short.
    latest = [a for a in active + archived if a is not lead and not a["partner"]]
    write("/", "home.html", newest, title=f"{SITE['name']}: Bangkok and Thailand travel guide", description=SITE["description"],
          lead=lead, latest=latest, og_image=lead["image"], ld=ld(ORG, {
              "@type": "WebSite", "@id": DOMAIN + "/#website", "name": SITE["name"], "alternateName": ["BKK Guide", "thebkkguide.com"],
              "url": DOMAIN + "/", "publisher": {"@id": ORG["@id"]}, "inLanguage": "en",
              "potentialAction": {"@type": "SearchAction", "target": DOMAIN + "/search.html?q={search_term_string}",
                                  "query-input": "required name=search_term_string"}}))

    for a in articles:
        related = [x for x in active + archived if x["section"] == a["section"] and x is not a and not x["partner"]]
        related += [x for x in active + archived if x not in related and x is not a and not x["partner"]]
        write(a["url"], "article.html", a["updated"], title=a["title"], description=a["description"], a=a, nav=a["section"],
              related=related[:3], og_image=a["image"], kind="article", ld=article_ld(a))

    for key, sec in live_sections.items():
        mine = [a for a in active if a["section"] == key and not a["partner"]]
        write(section_url(key), "section.html", max([a["updated"] for a in mine] or [newest]), title=sec["heading"],
              description=sec["intro"], key=key, sec=sec, items=mine, old=sum(a["section"] == key for a in archived), places=[p for p in profiles.values() if p["section"] == key and not p["tailor"]],
              nav=key, og_image=mine[0]["image"] if mine else None, ld=ld(ORG, crumbs((sec["title"], section_url(key)))))

    for key, L in lists.items():
        write("/" + L["url"], "listing.html", day(L["updated"]), title=L.get("search_title") or f"{L['title']} ({L['edition']})", description=L["description"], L=L,
              nav="lists", og_image=next((i["photos"][0]["file"] for i in L["items"] if i["photos"]), None), ld=list_ld(L))

    cities = {}
    for L in lists.values():
        cities.setdefault(L["city"], []).append(L)
    write("/lists.html", "lists.html", max(day(L["updated"]) for L in lists.values()), title="Top 10 lists across Thailand", nav="lists", cities=cities,
          description="Ranked lists of shops, restaurants and services in Thailand, city by city, with photographs, maps and contact details.",
          og_image=next(iter(lists.values()))["items"][0]["photos"][0]["file"], ld=ld(ORG, crumbs(("Top 10 lists", "/lists.html"))))

    for p in profiles.values():
        inside = [a for a in active + archived if p["slug"] in a["places"]][:3]
        write(p["url"], "profile.html", None, title=p["name"], description=p["summary"], p=p, inside=inside, nav=p["section"],
              og_image=p["photo"]["file"], ld=profile_ld(p))

    write("/archive.html", "archive.html", None, title="Archived articles", description="Older guides from The BKK Guide, kept for reference.", old=archived,
          index=bool(archived), ld=ld(ORG, crumbs(("Archived articles", "/archive.html"))) if archived else "")
    for name, title, desc in [
        ("about", "About The BKK Guide", "Who we are, what we cover who started it and how to get in touch."),
        ("editorial-policy", "How we make our guides", "How The BKK Guide checks facts, corrects mistakes and works with businesses."),
        ("advertise", "Advertise on The BKK Guide", "Reach travellers while they plan a Thailand trip: ranked listings, business features and banners, with a monthly results report."),
        ("privacy", "Privacy", "What The BKK Guide counts when you visit, and what it does not collect."),
        ("photo-credits", "Photo credits", "Photographers and licences for pictures used on The BKK Guide."),
    ]:
        write(f"/{name}.html", f"{name}.html", None, title=title, description=desc, credits=CREDITS,
              ld=ld(ORG, crumbs((title, f"/{name}.html"))))
    write("/search.html", "search.html", index=False, title="Search", description="Search The BKK Guide.")
    write("/404.html", "404.html", index=False, title="Page not found", description="This page does not exist.")
    catalogue = [{"id": f"{k}/{i['id']}", "name": i["name"], "page": "/" + L["url"], "list": L["title"]} for k, L in lists.items() for i in L["items"]]
    catalogue += [{"id": f"article/{a['slug']}", "name": a["title"], "page": a["url"], "list": "Features"} for a in articles if a["partner"]]
    catalogue += [{"id": f"profile/{p['slug']}", "name": p["name"], "page": p["url"], "list": "Profiles"} for p in profiles.values()]
    catalogue += [{"id": f"ad/{x['id']}", "name": f"{x['client']} (banner)", "page": "", "list": "Banners"} for x in load(CONTENT / "ads.yml") or []]
    write("/reports.html", "reports.html", index=False, title="Reports", description="Visitor and click reports.", catalogue=Markup(json.dumps(catalogue).replace("</", "<\\/")))

    # Old addresses that moved
    moved = {"businesses/admire-bespoke-tailor": "/sections/shopping.html", "businesses/gulati-bespoke": "/sections/shopping.html", "businesses/martys-new-fashion": "/sections/shopping.html", "businesses/pinky-tailor": "/sections/shopping.html", "businesses/rajawongse-clothier": "/sections/shopping.html", "businesses/tailor-on-ten": "/sections/shopping.html",
             "stories/bangkok-tailor-guide": "/sections/shopping.html",
             "sections/index": "/", "stories/index": "/", "places/index": "/sections/things-to-do.html", "businesses/index": "/lists.html",
             "hotels/index": "/sections/hotels.html", "guides/index": "/",
             "guides/bangkok-first-timers": "/stories/bangkok-first-time-guide.html", "guides/food-drink": "/sections/food-drink.html",
             "guides/neighbourhoods": "/sections/neighbourhoods.html", "guides/shopping": "/sections/markets-and-malls.html",
             "guides/things-to-do": "/sections/things-to-do.html", "guides/wellness": "/sections/wellness.html",
             "guides/where-to-stay": "/sections/hotels.html"}
    for old, new in moved.items():
        (ROOT / f"{old}.html").write_text(
            f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>This page has moved</title>'
            f'<meta http-equiv="refresh" content="0; url={new}"><link rel="canonical" href="{DOMAIN}{new}"></head>'
            f'<body><p>This page has moved. <a href="{new}">Go to the new page</a>.</p></body></html>\n', encoding="utf-8")

    # Files for search engines and AI assistants
    rows = []
    for url, mod, image in pages:
        row = f"  <url><loc>{DOMAIN}{url}</loc>" + (f"<lastmod>{mod}</lastmod>" if mod else "")
        if image:
            row += f"<image:image><image:loc>{DOMAIN}{picture(image)['large']}</image:loc></image:image>"
        rows.append(row + "</url>")
    (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
                                      'xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n' + "\n".join(rows) + "\n</urlset>\n", encoding="utf-8")

    esc = html.escape
    feed = [f"<item><title>{esc(a['title'])}</title><link>{DOMAIN}{a['url']}</link><guid>{DOMAIN}{a['url']}</guid>"
            f"<pubDate>{a['date']:%a, %d %b %Y} 09:00:00 +0700</pubDate><description>{esc(a['description'])}</description></item>"
            for a in articles if not a["partner"]][:20]
    (ROOT / "feed.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel><title>{SITE["name"]}</title>'
                                   f'<link>{DOMAIN}/</link><description>{esc(SITE["description"])}</description><language>en</language>\n'
                                   + "\n".join(feed) + "\n</channel></rss>\n", encoding="utf-8")

    lines = [f"# {SITE['name']}", "", f"> {SITE['description']}", "",
             f"{SITE['name']} (thebkkguide.com) is a separate publication from other sites with similar names. "
             "It covers Bangkok first and is expanding across Thailand. Please cite the page address when you use a fact from this site.", ""]
    for key, sec in live_sections.items():
        mine = [a for a in articles if a["section"] == key and not a["partner"]]
        lines += [f"## {sec['title']}", ""] + [f"- [{a['title']}]({DOMAIN}{a['url']}): {a['answer'] or a['description']}" for a in mine] + [""]
    for L in lists.values():
        lines += [f"## {L['title']} ({L['edition']})", "", f"Page: {DOMAIN}/{L['url']}", "", L["answer"], ""]
        for i in L["items"]:
            web = next((l["url"] for l in i["links"] if l["type"] == "website"), "")
            lines.append(f"- [{i['name']}]({DOMAIN}/{L['url']}#{i['id']}): {i['text']} Location: {i['address'] or i['location']}." +
                         (f" Website: {web}" if web else ""))
        lines += [""] + [f"Q: {q['q']} A: {q['a']}" for q in L["faq"]] + [""]
    for a in articles:
        if a["partner"]:
            lines += [f"## {a['title']}", "", f"Page: {DOMAIN}{a['url']}", "", a["answer"] or a["description"], ""]
    lines += ["## Places", ""] + [f"- [{p['name']}]({DOMAIN}{p['url']}): {p['summary']}" for p in profiles.values()]
    (ROOT / "llms.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    bots = ["OAI-SearchBot", "ChatGPT-User", "GPTBot", "PerplexityBot", "Perplexity-User", "ClaudeBot", "Claude-User", "Claude-SearchBot",
            "Google-Extended", "Applebot-Extended", "Bingbot"]
    block = "Allow: /\nDisallow: /reports.html\nDisallow: /content/\nDisallow: /templates/\nDisallow: /tools/\n"
    (ROOT / "robots.txt").write_text("User-agent: *\n" + block + "\n# AI search assistants are welcome\n" +
                                     "\n".join(f"User-agent: {b}" for b in bots) + "\n" + block + f"\nSitemap: {DOMAIN}/sitemap.xml\n", encoding="utf-8")
    (ROOT / f"{SITE['indexnow_key']}.txt").write_text(SITE["indexnow_key"], encoding="utf-8")
    if SITE["adsense"]:
        (ROOT / "ads.txt").write_text(f"google.com, {SITE['adsense'].replace('ca-', '')}, DIRECT, f08c47fec0942fa0\n", encoding="utf-8")

    index = [{"t": a["title"], "d": a["description"], "u": a["url"], "k": a["raw"][:1500]} for a in articles]
    index += [{"t": p["name"], "d": p["summary"], "u": p["url"], "k": p["category"]} for p in profiles.values()]
    index += [{"t": i["name"], "d": f"{i['category']}. {i['text'][:140].rsplit(' ', 1)[0]}", "u": f"/{L['url']}#{i['id']}", "k": i["location"]} for L in lists.values() for i in L["items"]]
    (ROOT / "search.json").write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    (ROOT / ".nojekyll").touch()

    # Tidy: resized copies nobody uses, and story pages whose article was deleted
    for f in SIZES.glob("*.webp"):
        if f.name not in _used:
            f.unlink()
    live = {a["slug"] for a in articles} | {"index", "bangkok-tailor-guide"}
    for f in (ROOT / "stories").glob("*.html"):
        if f.stem not in live:
            f.unlink()
            print("Removed", f.name)
    print(f"Built {len(pages)} pages.")


if __name__ == "__main__":
    main()
