# /// script
# requires-python = ">=3.9"
# dependencies = ["pillow"]
# ///
"""overexposed: see what your own photos give away, then make copies that do not.

  overexposed.py prepare PHOTO [PHOTO ...] --out WORK   metadata report + enlarged tiles to look at
  overexposed.py crop IMAGE X0 Y0 X1 Y1 --out Z.png     closer look, with pixel rulers
  overexposed.py render WORK/report.json                circles, summary card and covered copies
"""
import argparse, base64, html, io, json, math, sys
from pathlib import Path

from PIL import ExifTags, Image, ImageDraw, ImageFont, ImageOps

LONG_SIDE = 2400   # working copies: enough to read small print, small enough to view
TILE = 800
OVERLAP = 120
CERTAINTY = ("certain", "likely", "guess")
RED = "#D3122A"


def die(msg):
    sys.exit("overexposed: " + msg)


def font(size):
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf", size)
    except OSError:
        return ImageFont.load_default(size)


# ---------- prepare ----------

def metadata(img):
    """What the file itself says, in plain words. Coordinates are never printed."""
    exif = img.getexif()
    found = {}
    if exif.get_ifd(ExifTags.IFD.GPSInfo):
        found["gps"] = "exact GPS position"
    detail = exif.get_ifd(ExifTags.IFD.Exif)
    when = detail.get(ExifTags.Base.DateTimeOriginal) or exif.get(ExifTags.Base.DateTime)
    if when:
        found["time"] = f"date and time taken: {str(when).strip(chr(0))}"
    device = " ".join(str(exif.get(t, "")).strip(" \0") for t in (ExifTags.Base.Make, ExifTags.Base.Model)).strip()
    if device:
        found["device"] = f"device: {device}"
    if detail.get(ExifTags.Base.BodySerialNumber):
        found["serial"] = "camera serial number"
    owner = exif.get(ExifTags.Base.Artist) or detail.get(ExifTags.Base.CameraOwnerName)
    if owner:
        found["owner"] = "owner or author name"
    if img.info.get("xmp") or img.info.get("photoshop") or img.info.get("comment"):
        found["other"] = "other embedded notes (XMP, IPTC or comment)"
    return found


def grid(size):
    """Overlapping tiles covering the whole picture: [(name, box)]."""
    def starts(length):
        n = max(1, math.ceil((length - OVERLAP) / (TILE - OVERLAP)))
        return [round(i * (length - min(TILE, length)) / max(1, n - 1)) for i in range(n)]
    return [(f"r{r}c{c}", (x, y, min(x + TILE, size[0]), min(y + TILE, size[1])))
            for r, y in enumerate(starts(size[1]), 1) for c, x in enumerate(starts(size[0]), 1)]


def ruled(img, box, scale):
    x0, y0, x1, y1 = box
    view = img.crop(box).resize((round((x1 - x0) * scale), round((y1 - y0) * scale)), Image.LANCZOS)
    m = 56
    sheet = Image.new("RGB", (view.width + m, view.height + m), "white")
    sheet.paste(view, (m, m))
    d, f = ImageDraw.Draw(sheet), font(17)
    step = next(s for s in (10, 20, 50, 100, 200, 500, 1000) if s * scale >= 60)
    for v in range(-(-x0 // step) * step, x1, step):
        d.line([(m + (v - x0) * scale, m - 10), (m + (v - x0) * scale, m)], fill="black", width=2)
        d.text((m + (v - x0) * scale, m - 13), str(v), fill="black", font=f, anchor="ms")
    for v in range(-(-y0 // step) * step, y1, step):
        d.line([(m - 8, m + (v - y0) * scale), (m, m + (v - y0) * scale)], fill="black", width=2)
        d.text((m - 10, m + (v - y0) * scale), str(v), fill="black", font=f, anchor="rm")
    return sheet


def prepare(args):
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    try:
        import pillow_heif  # optional: iPhone photos
        pillow_heif.register_heif_opener()
    except ImportError:
        pass
    photos = []
    for n, src in enumerate(map(Path, args.photos), 1):
        try:
            raw = Image.open(src)
            meta = metadata(raw)
            img = ImageOps.exif_transpose(raw).convert("RGB")
        except Exception as err:
            die(f"cannot open {src}: {err}. For .heic photos: pip install pillow-heif, or send a JPG.")
        k = min(1, LONG_SIDE / max(img.size))
        img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
        img = Image.frombytes("RGB", img.size, img.tobytes())  # pixels only, nothing carried over
        img.save(out / f"photo-{n}.png")
        tiles = grid(img.size)
        for name, box in tiles:
            ruled(img, box, min(3, 1500 / max(box[2] - box[0], box[3] - box[1]))).save(out / f"photo-{n}-{name}.png")
        photos.append({"file": f"photo-{n}.png", "source": src.name, "size": list(img.size),
                       "metadata": meta, "tiles": [t[0] for t in tiles]})
        print(f"photo-{n}.png  {img.width}x{img.height}  tiles: {' '.join(t[0] for t in tiles)}\n"
              f"  in the file: {'; '.join(meta.values()) or 'no revealing metadata'}")
    (out / "photos.json").write_text(json.dumps({"photos": photos}, ensure_ascii=False), encoding="utf-8")


def crop(args):
    img = Image.open(args.image).convert("RGB")
    box = (max(0, args.x0), max(0, args.y0), min(img.width, args.x1), min(img.height, args.y1))
    if box[2] - box[0] < 10 or box[3] - box[1] < 10:
        die("crop area is empty")
    ruled(img, box, min(1500 / max(box[2] - box[0], box[3] - box[1]), 6)).save(args.out)
    print(f"{args.out}  rulers show photo pixels")


# ---------- render ----------

def is_rect(r, size):
    return (isinstance(r, list) and len(r) == 4 and all(isinstance(v, (int, float)) for v in r)
            and -5 <= r[0] < r[2] <= size[0] + 5 and -5 <= r[1] < r[3] <= size[1] + 5)


def check(doc, ref):
    errors = []
    if len(doc.get("photos", [])) != len(ref["photos"]):
        return [f"report.json has {len(doc.get('photos', []))} photos, {len(ref['photos'])} were prepared"]
    ids = set()
    for n, (p, src) in enumerate(zip(doc["photos"], ref["photos"]), 1):
        looked = p.get("looked", {})
        for t in src["tiles"]:
            if not str(looked.get(t, "")).strip():
                errors.append(f"photo {n}: tile {t} has no entry in 'looked' - open photo-{n}-{t}.png")
        for c in p.get("clues", []):
            where = f"photo {n}, clue {c.get('id', '?')}"
            if not c.get("id") or c["id"] in ids:
                errors.append(f"{where}: needs its own unique id")
            ids.add(c.get("id"))
            if not is_rect(c.get("rect"), src["size"]):
                errors.append(f"{where}: rect must be [x0, y0, x1, y1] inside {src['size']}")
            if not str(c.get("what", "")).strip() or not str(c.get("reveals", "")).strip():
                errors.append(f"{where}: 'what' and 'reveals' are both needed")
            if not isinstance(c.get("cover"), bool):
                errors.append(f"{where}: 'cover' must be true or false")
    ids |= {f"file-{n}" for n, p in enumerate(ref["photos"], 1) if p["metadata"]}
    for i, f in enumerate(doc.get("findings", []), 1):
        if not str(f.get("text", "")).strip():
            errors.append(f"finding {i}: 'text' is empty")
        if f.get("certainty") not in CERTAINTY:
            errors.append(f"finding {i}: certainty must be one of {', '.join(CERTAINTY)}")
        if not f.get("clues") or any(c not in ids for c in f["clues"]):
            errors.append(f"finding {i}: 'clues' must list existing clue ids - no evidence, no finding")
    return errors


def circled(img, clues, numbers):
    ss = 2
    big = img.resize((img.width * ss, img.height * ss), Image.LANCZOS)
    d = ImageDraw.Draw(big)
    unit = max(img.size) / 1000 * ss
    R = 21 * unit
    placed = []
    for c in clues:
        x0, y0, x1, y1 = (v * ss for v in c["rect"])
        pad = 9 * unit
        ring = [x0 - pad, y0 - pad, x1 + pad, y1 + pad]
        d.rounded_rectangle(ring, 16 * unit, outline="white", width=round(8 * unit))
        d.rounded_rectangle(ring, 16 * unit, outline=RED, width=round(5 * unit))
        spots = [(ring[0], ring[1]), (ring[2], ring[1]), (ring[0], ring[3]), (ring[2], ring[3])]
        spots = [(min(max(x, R + 4), big.width - R - 4), min(max(y, R + 4), big.height - R - 4)) for x, y in spots]
        gap = lambda p: min((math.dist(p, q) for q in placed), default=1e9)
        placed.append(next((p for p in spots if gap(p) > 2.1 * R), max(spots, key=gap)))
    for c, (x, y) in zip(clues, placed):
        d.ellipse([x - R, y - R, x + R, y + R], fill=RED, outline="white", width=round(3 * unit))
        d.text((x, y), str(numbers[c["id"]]), fill="white", font=font(int(R * 1.15)), anchor="mm")
    return big.resize(img.size, Image.LANCZOS)


def covered(img, clues):
    """Solid blocks in the local average colour. Blur and pixelation can be undone; this cannot."""
    img = img.copy()
    d = ImageDraw.Draw(img)
    for c in clues:
        if not c["cover"]:
            continue
        m = max(4, round(max(img.size) * 0.004))
        x0, y0, x1, y1 = c["rect"]
        box = [max(0, round(x0 - m)), max(0, round(y0 - m)), min(img.width, round(x1 + m)), min(img.height, round(y1 + m))]
        d.rectangle(box, fill=img.crop(box).resize((1, 1), Image.BOX).getpixel((0, 0)))
    return img


def contact_sheet(img, clues):
    """Close-ups of every covered spot with its surroundings: letters sticking out show up here."""
    views = []
    for c in clues:
        if c["cover"]:
            x0, y0, x1, y1 = c["rect"]
            m = max(40, (x1 - x0) * 0.3, (y1 - y0) * 0.3)
            view = img.crop((max(0, int(x0 - m)), max(0, int(y0 - m)), min(img.width, int(x1 + m)), min(img.height, int(y1 + m))))
            k = min(740 / view.width, 480 / view.height)
            views.append((c["id"], view.resize((max(1, int(view.width * k)), max(1, int(view.height * k))), Image.LANCZOS)))
    if not views:
        return None
    sheet = Image.new("RGB", (1520, 520 * math.ceil(len(views) / 2)), "white")
    d = ImageDraw.Draw(sheet)
    for i, (name, view) in enumerate(views):
        x, y = 10 + 760 * (i % 2), 520 * (i // 2)
        d.text((x, y + 4), str(name), fill="black", font=font(20))
        sheet.paste(view, (x, y + 32))
    return sheet


def e(s):
    return html.escape(str(s), quote=True)


def data_uri(img):
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=86)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


CSS = """
*{box-sizing:border-box}body{margin:0;background:#f3f4f6;color:#15181d;font:17px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,"Noto Sans",sans-serif}
header{background:#15181d;color:#fff;padding:clamp(28px,5vw,56px) clamp(16px,5vw,64px)}
h1{margin:0;font-size:clamp(28px,4.4vw,48px);line-height:1.1;max-width:22ch;text-wrap:balance}
header>p{margin:12px 0 0;color:#c9ced6;max-width:65ch}
.finds{list-style:none;margin:28px 0 0;padding:0;display:grid;gap:1px;background:#3a404a;border-block:1px solid #3a404a;max-width:900px}
.finds li{background:#15181d;padding:14px 0;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 20px;align-items:baseline}
.finds b{font-size:20px;font-weight:650}.sure{color:#c9ced6;font-size:15px}.src{grid-column:1/-1;display:flex;flex-wrap:wrap;gap:6px}
.dot{display:inline-grid;place-items:center;min-width:28px;height:28px;padding:0 7px;border-radius:14px;background:#D3122A;color:#fff;font-size:15px;font-weight:700;text-decoration:none}
main{padding:32px clamp(16px,5vw,64px);display:grid;gap:44px}
h2{margin:0 0 12px;font-size:22px}.pair{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(340px,100%),1fr));gap:16px}
figure{margin:0}figure img{display:block;width:100%;border-radius:8px}figcaption{margin-top:6px;color:#4c5562;font-size:15px}
.clues{list-style:none;margin:16px 0 0;padding:0;display:grid;gap:10px;grid-template-columns:repeat(auto-fit,minmax(min(320px,100%),1fr))}
.clues li{display:grid;grid-template-columns:auto minmax(0,1fr);gap:12px;scroll-margin:20px}.clues p{margin:0}.clues li:target{outline:3px solid #15181d;outline-offset:6px;border-radius:4px}
.what{font-weight:650}footer{padding:0 clamp(16px,5vw,64px) 40px;color:#4c5562;font-size:15px;max-width:90ch}
@media print{header{print-color-adjust:exact;-webkit-print-color-adjust:exact}}
"""


def report_html(doc, ref, images, numbers):
    ui = doc.get("ui", {})
    t = lambda k, d: e(ui.get(k) or d)
    dot = lambda c: (f'<a class="dot" href="#c{numbers[c]}">{numbers[c]}</a>' if c in numbers
                     else f'<a class="dot" href="#p{c[5:]}">{t("file", "file")} {e(c[5:])}</a>')
    h = [f'<!doctype html><html lang="{e(doc.get("lang", "en"))}" dir="{"rtl" if doc.get("dir") == "rtl" else "ltr"}"><meta charset="utf-8">'
         f'<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">'
         f'<title>{e(doc["title"])}</title><style>{CSS}</style><header><h1>{e(doc["title"])}</h1>']
    if doc.get("summary"):
        h.append(f'<p>{e(doc["summary"])}</p>')
    h.append('<ul class="finds">' + "".join(
        f'<li><b>{e(f["text"])}</b><span class="sure">{t(f["certainty"], f["certainty"])}</span>'
        f'<span class="src">{"".join(dot(c) for c in f["clues"])}</span></li>' for f in doc.get("findings", [])) + "</ul></header><main>")
    for n, (p, src, (marked, safe)) in enumerate(zip(doc["photos"], ref["photos"], images), 1):
        h.append(f'<section id="p{n}"><h2>{e(p.get("name") or src["source"])}</h2><div class="pair">'
                 f'<figure><img alt="" src="{data_uri(marked)}"><figcaption>{t("before", "What it gives away")}</figcaption></figure>'
                 f'<figure><img alt="" src="{data_uri(safe)}"><figcaption>{t("after", "Covered copy")}</figcaption></figure></div><ul class="clues">')
        for c in p.get("clues", []):
            h.append(f'<li id="c{numbers[c["id"]]}"><span class="dot">{numbers[c["id"]]}</span><div><p class="what">{e(c["what"])}</p><p>{e(c["reveals"])}</p></div></li>')
        if src["metadata"]:
            h.append(f'<li><span class="dot">{t("file", "file")}</span><div><p class="what">{t("inside", "Inside the file")}</p>'
                     f'<p>{e("; ".join(src["metadata"].values()))}. {t("removed", "Removed from the covered copy.")}</p></div></li>')
        h.append("</ul></section>")
    h.append(f'</main><footer>{t("footer", "Finding nothing does not mean there is nothing to find. An AI made this report and can miss clues; someone who knows you sees more than it does. This page shows your original clues: keep it to yourself.")}</footer></html>')
    return "".join(h)


def render(args):
    path = Path(args.report)
    work = path.parent
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        ref = json.loads((work / "photos.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        die(f"cannot read the work files: {err}")
    errors = check(doc, ref)
    if not str(doc.get("title", "")).strip():
        errors.append("'title' is empty")
    if errors:
        die("not exported, fix these first:\n  - " + "\n  - ".join(errors))
    out = Path(args.out) if args.out else work / "result"
    out.mkdir(parents=True, exist_ok=True)
    numbers, images = {}, []
    for n, (p, src) in enumerate(zip(doc["photos"], ref["photos"]), 1):
        clues = p.setdefault("clues", [])
        for c in clues:
            numbers[c["id"]] = len(numbers) + 1
        img = Image.open(work / src["file"]).convert("RGB")
        marked, safe = circled(img, clues, numbers), covered(img, clues)
        marked.save(out / f"marked-{n}.png")
        target = out / f"covered-{n}.jpg"
        safe.save(target, quality=92)
        with Image.open(target) as again:  # trust the file on disk, not our intention
            left = metadata(again)
        if left:
            die(f"{target} still carries metadata: {'; '.join(left.values())}")
        with Image.open(target) as again:
            sheet = contact_sheet(again.convert("RGB"), clues)
        if sheet:
            sheet.save(out / f"check-{n}.png")
        images.append((marked, safe))
        print(f"{target}  {sum(c['cover'] for c in clues)} of {len(clues)} clues covered, metadata gone")
    result = out / "report.html"
    result.write_text(report_html(doc, ref, images, numbers), encoding="utf-8")
    print(result)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    p = sub.add_parser("prepare")
    p.add_argument("photos", nargs="+")
    p.add_argument("--out", required=True)
    p.set_defaults(run=prepare)
    p = sub.add_parser("crop")
    p.add_argument("image")
    for a in ("x0", "y0", "x1", "y1"):
        p.add_argument(a, type=int)
    p.add_argument("--out", required=True)
    p.set_defaults(run=crop)
    p = sub.add_parser("render")
    p.add_argument("report")
    p.add_argument("--out")
    p.set_defaults(run=render)
    args = ap.parse_args()
    args.run(args)


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8")
    main()
