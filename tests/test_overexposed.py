"""Run: python tests/test_overexposed.py"""
import json, subprocess, sys, tempfile
from pathlib import Path

from PIL import Image, ImageDraw

SCRIPT = Path(__file__).parents[1] / "skills/overexposed/scripts/overexposed.py"


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True, encoding="utf-8")


with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    img = Image.new("RGB", (3000, 2000), "white")
    ImageDraw.Draw(img).rectangle((1000, 1000, 1400, 1200), fill="black")
    exif = Image.Exif()
    exif[0x010F], exif[0x0110] = "Acme", "Phone 1"
    exif.get_ifd(0x8825).update({1: "N", 2: (47.0, 47.0, 12.0), 3: "E", 4: (1.0, 3.0, 9.0)})
    exif.get_ifd(0x8769)[0x9003] = "2026:01:02 03:04:05"
    img.save(tmp / "a.jpg", exif=exif)

    work = tmp / "work"
    r = run("prepare", tmp / "a.jpg", "--out", work)
    assert r.returncode == 0, r.stderr
    photo = json.loads((work / "photos.json").read_text(encoding="utf-8"))["photos"][0]
    assert {"gps", "time", "device"} <= set(photo["metadata"]), photo["metadata"]
    assert "47" not in r.stdout, "coordinates must not be printed"

    clue = {"id": "sign", "rect": [800, 800, 1120, 960], "what": "Sign", "reveals": "Street", "cover": True}
    doc = {"title": "Test", "findings": [{"text": "Your street", "certainty": "certain", "clues": ["sign", "file-1"]}],
           "photos": [{"looked": {t: "seen" for t in photo["tiles"]}, "clues": [clue]}]}
    save = lambda: (work / "report.json").write_text(json.dumps(doc), encoding="utf-8")

    skipped = doc["photos"][0]["looked"].pop("r1c1")
    save()
    r = run("render", work / "report.json")
    assert r.returncode and "r1c1" in r.stderr, "an unopened tile must block the export"
    doc["photos"][0]["looked"]["r1c1"] = skipped

    doc["findings"][0]["clues"] = ["nothing"]
    save()
    assert run("render", work / "report.json").returncode, "a finding without evidence must be refused"

    doc["findings"][0]["clues"] = ["sign", "file-1"]
    save()
    r = run("render", work / "report.json")
    assert r.returncode == 0, r.stderr
    safe = Image.open(work / "result/covered-1.jpg")
    assert not safe.getexif() and "exif" not in safe.info, "metadata must be gone"
    area = safe.convert("L").crop((800, 800, 1120, 960)).getextrema()
    assert area[1] - area[0] < 12, f"covered area must be one flat colour, got {area}"
    assert (work / "result/check-1.png").is_file(), "close-ups of the covered spots"
print("overexposed: all checks passed")
