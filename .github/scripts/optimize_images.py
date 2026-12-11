from pathlib import Path
from PIL import Image, ImageOps
from urllib.parse import unquote, quote
import re, os

ROOT = Path(".")
ASSETS = ROOT / "assets"
MAX_WIDTH = 1800
QUALITY = 82
MIN_BYTES = 180_000

converted = {}
saved = 0
processed = 0

for src in sorted(ASSETS.iterdir()):
    if not src.is_file() or src.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
        continue
    if src.stat().st_size < MIN_BYTES:
        continue
    dst = src.with_suffix(".webp")
    # Existing smaller WebP is already the preferred delivery file.
    if src.suffix.lower() != ".webp" and dst.exists() and dst.stat().st_size < src.stat().st_size:
        converted[src.name] = dst.name
        continue
    try:
        with Image.open(src) as im:
            im = ImageOps.exif_transpose(im)
            if im.width > MAX_WIDTH:
                height = round(im.height * MAX_WIDTH / im.width)
                im = im.resize((MAX_WIDTH, height), Image.Resampling.LANCZOS)
            if im.mode not in ("RGB", "RGBA"):
                im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
            tmp = dst.with_name(dst.stem + ".optimizing.webp")
            im.save(tmp, "WEBP", quality=QUALITY, method=6)
        new_size = tmp.stat().st_size
        old_size = src.stat().st_size
        if new_size < old_size:
            if src.suffix.lower() == ".webp":
                os.replace(tmp, src)
                converted[src.name] = src.name
            else:
                os.replace(tmp, dst)
                converted[src.name] = dst.name
            saved += old_size - new_size
            processed += 1
        else:
            tmp.unlink(missing_ok=True)
    except Exception as exc:
        print(f"SKIP {src}: {exc}")

# Rewrite image URLs in HTML/CSS only when a smaller WebP was produced.
pattern = re.compile(r"(?P<prefix>(?:\.\./|/)?assets/)(?P<name>[^\"\'?#)]+)")
for doc in list(ROOT.rglob("*.html")) + list(ROOT.rglob("*.css")):
    if ".git" in doc.parts:
        continue
    original = doc.read_text(encoding="utf-8")
    def replace(match):
        old_name = unquote(match.group("name"))
        new_name = converted.get(old_name)
        if not new_name or new_name == old_name:
            return match.group(0)
        return match.group("prefix") + quote(new_name, safe="-_.~")
    updated = pattern.sub(replace, original)
    if updated != original:
        doc.write_text(updated, encoding="utf-8")
        print(f"UPDATED REFERENCES: {doc}")

print(f"Optimized {processed} images; reduced stored image payload by {saved / 1024 / 1024:.2f} MB.")
