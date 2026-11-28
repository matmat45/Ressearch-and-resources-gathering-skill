"""Inspection: nothing is saved unseen.

Every asset is first *staged* (downloaded to the staging folder), then *inspected* here.
Inspection produces something the agent must look at or read (contact sheet, preview image,
rendered PDF page + its text, data header/rows) and records that in the file's sidecar.
`ra save` refuses files that were not inspected.
"""
import csv
import datetime as dt
import json
import os
import re

from . import media
from .util import RAError, run, human_size, truncate, fold, find_folded

MIN_IMAGE_WIDTH = 1280
MIN_VIDEO_HEIGHT = 720


def sniff(path):
    """Real file kind from its bytes (not from the URL/extension)."""
    with open(path, "rb") as f:
        head = f.read(4096)
    if head.startswith(b"%PDF"):
        return "pdf"
    if head[:8] == b"\x89PNG\r\n\x1a\n" or head[:3] == b"\xff\xd8\xff" or head[:6] in (b"GIF87a", b"GIF89a") \
            or (head[:4] == b"RIFF" and head[8:12] == b"WEBP") or head[:4] in (b"II*\x00", b"MM\x00*"):
        return "image"
    if head[:2] == b"PK":
        ext = os.path.splitext(path)[1].lower()
        return "xlsx" if ext in (".xlsx", ".xlsm") else "zip"
    if head[4:8] == b"ftyp" or head[:4] == b"\x1aE\xdf\xa3" or head[:4] == b"OggS" or head[:3] == b"FLV":
        return "media"
    if head[:3] == b"ID3" or head[:2] in (b"\xff\xfb", b"\xff\xf3"):
        return "audio"
    try:
        text = head.decode("utf-8")
    except UnicodeDecodeError:
        return "media"  # let ffprobe decide
    low = text.lstrip().lower()
    if low.startswith("<!doctype html") or low.startswith("<html") or "<head" in low[:500]:
        return "html"
    if low.startswith("{") or low.startswith("["):
        return "json"
    if low.startswith("<svg") or "<svg" in low[:300]:
        return "image"
    return "text"


EXPECTED = {
    "image": {"image"}, "screenshot": {"image"}, "map": {"image"},
    "clip": {"media"}, "broll": {"media"}, "audio": {"media", "audio"},
    "document": {"pdf", "text", "html", "image"},
    "data": {"text", "json", "xlsx", "zip"},
    "other": None,
}


def _probe_av(path):
    p = run(["ffprobe", "-v", "error", "-show_entries",
             "stream=codec_type,codec_name,width,height:format=duration",
             "-of", "json", path], timeout=60, check=False)
    try:
        d = json.loads(p.stdout or "{}")
    except json.JSONDecodeError:
        d = {}
    streams = d.get("streams") or []
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    dur = (d.get("format") or {}).get("duration")
    return v, a, float(dur) if dur else None


def _inspect_image(path, report):
    from PIL import Image
    try:
        with Image.open(path) as im:
            im.verify()
        with Image.open(path) as im:
            w, h, mode = im.width, im.height, im.mode
    except Exception as e:
        if path.lower().endswith(".svg"):
            report["lines"].append("SVG vector image (open the file to check it)")
            report["look_at"].append(path)
            return
        raise RAError(f"not a readable image: {e}")
    report["lines"].append(f"image {w}x{h} {mode}, {human_size(os.path.getsize(path))}")
    if w < MIN_IMAGE_WIDTH and h < MIN_IMAGE_WIDTH:
        report["problems"].append(f"low resolution ({w}x{h}); prefer >= {MIN_IMAGE_WIDTH}px")
    report["look_at"].append(media.preview_image(path))


def _inspect_video(path, report, offset=0.0):
    v, a, dur = _probe_av(path)
    if not v:
        if a:
            report["lines"].append(f"audio only, {dur or 0:.1f}s ({a.get('codec_name')})")
            if report["atype"] != "audio":
                report["problems"].append("no video stream (audio only)")
            report["look_at"].append(path)
            return
        raise RAError("not a readable video/audio file")
    report["lines"].append(f"video {v.get('width')}x{v.get('height')} {v.get('codec_name')}, "
                           f"{dur or 0:.1f}s, audio={'yes' if a else 'no'}, {human_size(os.path.getsize(path))}")
    if (v.get("height") or 0) < MIN_VIDEO_HEIGHT:
        report["problems"].append(f"below {MIN_VIDEO_HEIGHT}p ({v.get('height')}p) - ok for archival, weak for b-roll")
    sheet, every, n = media.video_sheet(path, offset=offset)
    report["lines"].append(f"contact sheet: {n} frames, every {every:.1f}s")
    report["look_at"].append(sheet)


def _norm(s):
    return fold(re.sub(r"\s+", " ", s or "").strip())


def _inspect_pdf(path, report, find=None, page=None):
    try:
        import pypdfium2 as pdfium
    except ImportError:
        raise RAError("pypdfium2 not installed (re-run install.sh)")
    pdf = pdfium.PdfDocument(path)
    try:
        n = len(pdf)
        title = ""
        try:
            title = (pdf.get_metadata_dict() or {}).get("Title", "")
        except Exception:
            pass
        report["lines"].append(f"PDF, {n} page(s), {human_size(os.path.getsize(path))}"
                               + (f", title: {truncate(title, 80)}" if title else ""))
        texts = []
        for i in range(n):
            try:
                texts.append(pdf[i].get_textpage().get_text_range())
            except Exception:
                texts.append("")
        if not any(t.strip() for t in texts):
            report["problems"].append("no text layer (scanned PDF) - read the rendered page image instead")
        target = None
        if find:
            needle = _norm(find)
            hits = [i for i, t in enumerate(texts) if needle in _norm(t)]
            if hits:
                report["lines"].append(f"'{truncate(find, 60)}' found on page(s): "
                                       + ", ".join(str(h + 1) for h in hits[:20]))
                target = hits[0]
            else:
                report["problems"].append(f"'{truncate(find, 60)}' NOT found in the text layer (Arabic PDFs "
                                      "sometimes store text in visual order: check the page image)")
        if page:
            if not 1 <= page <= n:
                raise RAError(f"--page must be 1..{n}")
            target = page - 1
        target = 0 if target is None else target
        img = pdf[target].render(scale=1.6).to_pil()
        out = os.path.splitext(path)[0] + f"_page{target + 1}.jpg"
        img.convert("RGB").save(out, "JPEG", quality=80)
        report["look_at"].append(out)
        text = re.sub(r"\s+", " ", texts[target]).strip()
        span = find_folded(text, re.sub(r"\s+", " ", find).strip()) if find else None
        if span:
            text = text[max(0, span[0] - 300): span[1] + 300]
        report["text"] = f"page {target + 1} text: " + (truncate(text, 900) or "(none)")
    finally:
        pdf.close()


def _inspect_data(path, kind, report):
    size = human_size(os.path.getsize(path))
    if kind == "xlsx":
        try:
            import openpyxl
        except ImportError:
            raise RAError("openpyxl not installed (re-run install.sh)")
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            report["lines"].append(f"spreadsheet, {size}, sheets: {', '.join(wb.sheetnames[:10])}")
            ws = wb[wb.sheetnames[0]]
            rows = []
            for i, row in enumerate(ws.iter_rows(values_only=True)):
                rows.append(" | ".join("" if c is None else str(c) for c in row)[:200])
                if i >= 6:
                    break
            report["text"] = "first rows of '" + wb.sheetnames[0] + "':\n" + "\n".join(rows)
        finally:
            wb.close()
        return
    with open(path, encoding="utf-8", errors="replace") as f:
        sample = f.read(200_000)
    if kind == "json":
        try:
            d = json.loads(sample) if len(sample) < 200_000 else None
        except json.JSONDecodeError:
            d = None
        if isinstance(d, list):
            report["lines"].append(f"JSON list, {len(d)} items, {size}")
            report["text"] = truncate(json.dumps(d[:3], ensure_ascii=False), 900)
        elif isinstance(d, dict):
            report["lines"].append(f"JSON object, keys: {', '.join(list(d)[:15])}, {size}")
            report["text"] = truncate(json.dumps(d, ensure_ascii=False), 900)
        else:
            report["lines"].append(f"JSON ({size})")
            report["text"] = truncate(sample, 900)
        return
    lines = sample.splitlines()
    try:
        dialect = csv.Sniffer().sniff(sample[:5000], delimiters=",;\t|")
        rows = list(csv.reader(lines[:8], dialect))
        total = sum(1 for _ in open(path, encoding="utf-8", errors="replace"))
        report["lines"].append(f"table, ~{total} rows, {len(rows[0]) if rows else 0} columns, {size}")
        report["text"] = "\n".join(" | ".join(r)[:200] for r in rows)
    except csv.Error:
        report["lines"].append(f"text, {len(lines)} lines in sample, {size}")
        report["text"] = truncate(sample, 900)


def inspect(path, atype, find=None, page=None, offset=0.0):
    """Inspect a staged file. Returns a report; raises RAError if unusable."""
    kind = sniff(path)
    report = {"atype": atype, "kind": kind, "lines": [], "problems": [], "look_at": [], "text": ""}
    expected = EXPECTED.get(atype)
    if kind == "html" and atype != "other":
        raise RAError("this is a web page (HTML), not a file. Use `ra screenshot <url>` for pages, "
                      "or find the direct file link.")
    if expected and kind not in expected and not (kind == "media" and atype in ("audio",)):
        report["problems"].append(f"file looks like '{kind}', which is unusual for --type {atype}")
    if kind == "image":
        _inspect_image(path, report)
    elif kind in ("media", "audio"):
        _inspect_video(path, report, offset=offset)
    elif kind == "pdf":
        _inspect_pdf(path, report, find=find, page=page)
    elif kind in ("text", "json", "xlsx"):
        _inspect_data(path, kind, report)
    else:
        report["lines"].append(f"{kind} file, {human_size(os.path.getsize(path))} (cannot preview)")
        report["look_at"].append(path)
    record(path, report)
    return report


def record(path, report):
    side = media.read_sidecar(path)
    side["inspected"] = {
        "at": dt.datetime.now().isoformat(timespec="seconds"),
        "kind": report.get("kind"), "look_at": report.get("look_at"),
        "problems": report.get("problems"),
    }
    media.write_sidecar(path, side)


def print_report(path, report):
    print(f"staged:  {path}")
    for l in report["lines"]:
        print(f"info:    {l}")
    for p in report["problems"]:
        print(f"PROBLEM: {p}")
    for f in report["look_at"]:
        print(f"LOOK AT: {f}")
    if report.get("text"):
        print("READ:")
        print("  " + report["text"].replace("\n", "\n  "))


def is_inspected(path):
    return bool(media.read_sidecar(path).get("inspected"))
