"""Find openly licensed video on Wikimedia Commons. Runs in GitHub Actions on branches named video-request/<anything>.

Reads video-request.json: [{"id": "phuket", "query": "Phuket beach", "n": 3}]
Writes candidates/<id>/<number>.mp4 (silent, first 90 seconds, 1280 wide), sheet<number>.jpg and meta.json.
"""
import json, subprocess, sys, time, urllib.parse
from pathlib import Path
sys.argv = ["x"]
UA = "TheBKKGuide/1.0 (https://thebkkguide.com; sales@thebkkguide.com)"
import html, re, urllib.request
API = "https://commons.wikimedia.org/w/api.php?"
OK = re.compile(r"^(cc0|cc by(-sa)? \d|public domain|pd)", re.I)
clean = lambda v: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", v or ""))).strip()


def api(params):
    for i in range(8):
        try:
            req = urllib.request.Request(API + urllib.parse.urlencode(params), headers={"User-Agent": UA})
            reply = json.loads(urllib.request.urlopen(req, timeout=60).read())
            if "error" not in reply:
                return reply
            print(reply["error"].get("code"))
        except Exception as exc:
            print("retry", exc)
        time.sleep(15 * (i + 1))
    return {}


for req in json.loads(Path("video-request.json").read_text()):
    out = Path("candidates") / req["id"]
    out.mkdir(parents=True, exist_ok=True)
    kept = []
    q = req["query"]
    src = (dict(generator="categorymembers", gcmtitle=q, gcmtype="file", gcmlimit=50) if q.startswith("Category:") else
           dict(generator="search", gsrnamespace=6, gsrlimit=40, gsrsearch=f"filetype:video {q}"))
    pages = api(dict(action="query", format="json", **src, prop="imageinfo", iiprop="url|size|extmetadata|mime")).get("query", {}).get("pages", {}).values()
    for page in sorted(pages, key=lambda p: p.get("index", 0)):
        info = (page.get("imageinfo") or [None])[0]
        if not info or not info.get("mime", "").startswith(("video", "application/ogg")) or info["width"] < req.get("width", 1280) - 80 or info["width"] < info["height"] * 1.3:
            continue
        meta = info.get("extmetadata", {})
        lic = clean(meta.get("LicenseShortName", {}).get("value"))
        if not OK.match(lic):
            continue
        n = len(kept) + 1
        f = out / f"{n}.mp4"
        try:
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-user_agent", UA, "-i", info["url"], "-t", str(req.get("seconds", 90)), "-an", "-vf", f"scale={req.get('width', 1280)}:-2,fps=25",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-maxrate", "10M", "-bufsize", "20M", "-pix_fmt", "yuv420p", str(f)], check=True, timeout=400)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-vf", "fps=1/5,scale=320:-2,tile=6x3", "-frames:v", "1", str(out / f"sheet{n}.jpg")], check=True)
        except Exception as exc:
            print("skip", page["title"], exc)
            f.unlink(missing_ok=True)
            continue
        kept.append({"n": n, "title": page["title"], "page": info["descriptionurl"], "author": clean(meta.get("Artist", {}).get("value"))[:90] or "Unknown",
                     "licence": lic, "licence_url": meta.get("LicenseUrl", {}).get("value", ""), "seconds": info.get("duration")})
        print("kept", page["title"])
        time.sleep(2)
        if len(kept) >= req.get("n", 3):
            break
    (out / "meta.json").write_text(json.dumps(kept, indent=1, ensure_ascii=False))
