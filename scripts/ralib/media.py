"""Clips and contact sheets (gate 3 of the video funnel: cheap visual verification)."""
import concurrent.futures as cf
import glob
import io
import json
import math
import os
import re
import shutil
import tempfile

from . import config
from .util import RAError, run, fmt_tc, fmt_tc_file, slugify, http_request, BROWSER_UA, human_size
from .youtube import ytdlp, normalize_url

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover
    Image = None


def staging_dir():
    d = config.get("staging_dir")
    os.makedirs(d, exist_ok=True)
    return d


def probe_duration(path):
    p = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", path], timeout=60)
    try:
        return float(json.loads(p.stdout)["format"]["duration"])
    except (KeyError, ValueError, json.JSONDecodeError):
        return None


def latin_label(text, fallback):
    """Pillow's default font can't shape Arabic; use the id for non-Latin titles."""
    try:
        (text or "").encode("latin-1")
        return text or fallback
    except UnicodeEncodeError:
        return fallback


def _font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # old Pillow
        return ImageFont.load_default()


def _tile(images, labels, cols, thumb_w, out_path, title=None):
    if Image is None:
        raise RAError("Pillow not installed (run install.sh)")
    if not images:
        raise RAError("no frames/images to tile")
    cols = max(1, min(cols, len(images)))
    rows = math.ceil(len(images) / cols)
    thumbs = []
    for im in images:
        im = im.convert("RGB")
        h = max(1, int(im.height * thumb_w / im.width))
        thumbs.append(im.resize((thumb_w, h)))
    cell_h = max(t.height for t in thumbs)
    label_h = 26
    head_h = 30 if title else 0
    pad = 4
    W = cols * (thumb_w + pad) + pad
    H = head_h + rows * (cell_h + label_h + pad) + pad
    sheet = Image.new("RGB", (W, H), (24, 24, 24))
    draw = ImageDraw.Draw(sheet)
    font = _font(18)
    if title:
        draw.text((pad + 4, 6), title, fill=(255, 255, 255), font=font)
    for i, (t, lab) in enumerate(zip(thumbs, labels)):
        r, c = divmod(i, cols)
        x = pad + c * (thumb_w + pad)
        y = head_h + pad + r * (cell_h + label_h + pad)
        sheet.paste(t, (x, y))
        draw.rectangle([x, y + cell_h, x + thumb_w, y + cell_h + label_h], fill=(0, 0, 0))
        draw.text((x + 6, y + cell_h + 4), lab, fill=(255, 220, 80), font=font)
    sheet.save(out_path, "JPEG", quality=82)
    return out_path


def video_sheet(path, offset=0.0, every=None, max_frames=None, cols=None, out_path=None, title=None):
    """One labelled grid image of frames sampled from a video file."""
    dur = probe_duration(path) or 0
    every = float(every or config.get("sheet_every_seconds") or 2)
    max_frames = int(max_frames or config.get("sheet_max_frames") or 24)
    cols = int(cols or config.get("sheet_columns") or 4)
    if dur and dur / every > max_frames:
        every = dur / max_frames
    tmp = tempfile.mkdtemp(prefix="ra_frames_")
    try:
        run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vf", f"fps=1/{every:.3f},scale=480:-2",
             "-q:v", "4", os.path.join(tmp, "f_%04d.jpg")], timeout=600)
        frames = sorted(glob.glob(os.path.join(tmp, "f_*.jpg")))[:max_frames]
        if not frames:
            raise RAError("could not extract frames (is it a video file?)")
        imgs = [Image.open(f) for f in frames]
        labels = [fmt_tc(offset + i * every) for i in range(len(imgs))]
        out_path = out_path or os.path.splitext(path)[0] + "_sheet.jpg"
        _tile(imgs, labels, cols, 480, out_path, title=title)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out_path, every, len(labels)


def clip(url, start, end, allow_long=False, height=None):
    """Download only [start, end] of a video into staging. Returns dict."""
    if end <= start:
        raise RAError("--end must be after --start")
    max_s = int(config.get("max_clip_seconds") or 90)
    if (end - start) > max_s and not allow_long:
        raise RAError(f"segment is {end - start:.0f}s; limit is {max_s}s (keep clips short; "
                      "use --allow-long if you really need it)")
    height = int(height or config.get("video_max_height") or 1080)
    sd = staging_dir()
    url = normalize_url(url)
    tmpl = os.path.join(sd, f"clip_%(id).40s_{fmt_tc_file(start)}-{fmt_tc_file(end)}.%(ext)s")
    # prefer <=height and mp4/m4a so editors get a friendly file
    cmd = ytdlp() + ["--no-playlist", "-f", "bv*+ba/b", "-S", f"res:{height},ext:mp4:m4a",
                     "--merge-output-format", "mp4",
                     "--download-sections", f"*{start:.2f}-{end:.2f}", "--force-keyframes-at-cuts",
                     "--print",
                     "after_move:%(id)s\t%(extractor_key)s\t%(channel,uploader|)s\t%(title)s\t%(filepath)s",
                     "-o", tmpl, url]
    p = run(cmd, timeout=1800)
    line = [l for l in p.stdout.strip().splitlines() if l.count("\t") >= 4]
    if not line:
        raise RAError("download finished but output path unknown:\n" + p.stdout[-500:])
    vid, extractor, channel, title, path = line[-1].split("\t", 4)
    if not os.path.exists(path):
        cands = glob.glob(os.path.join(sd, f"clip_{vid[:40]}_*"))
        if not cands:
            raise RAError(f"downloaded file not found: {path}")
        path = cands[0]
    path = ensure_mp4(path)
    sheet, every, n = video_sheet(path, offset=start,
                                  title=f"{latin_label(title, vid)[:60]} | {fmt_tc(start)}-{fmt_tc(end)}")
    info = {"id": vid, "extractor": extractor, "channel": channel, "title": title, "url": url,
            "start": start, "end": end, "path": path,
            "size": human_size(os.path.getsize(path)), "duration": probe_duration(path),
            "sheet": sheet, "sheet_every": every, "sheet_frames": n}
    write_sidecar(path, {k: info[k] for k in ("id", "extractor", "channel", "title", "url", "start", "end")})
    return info


def ensure_mp4(path):
    """Short clips in odd containers (ogv, webm, flv) -> H.264/AAC mp4 for editing software."""
    if os.path.splitext(path)[1].lower() in (".mp4", ".mov", ".m4v"):
        return path
    out = os.path.splitext(path)[0] + ".mp4"
    try:
        run(["ffmpeg", "-v", "error", "-y", "-i", path, "-c:v", "libx264", "-preset", "veryfast",
             "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
             "-movflags", "+faststart", out], timeout=1800)
    except RAError:
        if os.path.exists(out):
            os.remove(out)
        return path  # keep original container rather than fail
    os.remove(path)
    return out


def sidecar_path(path):
    return os.path.splitext(path)[0] + ".meta.json"


def write_sidecar(path, data):
    with open(sidecar_path(path), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


def read_sidecar(path):
    try:
        with open(sidecar_path(path), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}


def _fetch_thumb(url):
    if not url:
        return None
    try:
        with http_request(url, headers={"User-Agent": BROWSER_UA}, timeout=25, retries=1) as r:
            return Image.open(io.BytesIO(r.read()))
    except Exception:
        return None


def image_sheet(results, out_path=None, cols=4):
    """Grid of thumbnails for search results, labelled with result ids (R1, R2 ...)."""
    if Image is None:
        raise RAError("Pillow not installed (run install.sh)")
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        thumbs = list(ex.map(lambda r: _fetch_thumb(r.get("thumb_url")), results))
    imgs, labels = [], []
    for r, im in zip(results, thumbs):
        if im is None:
            im = Image.new("RGB", (480, 270), (60, 60, 60))
            ImageDraw.Draw(im).text((10, 120), "no preview", fill=(200, 200, 200), font=_font(18))
        imgs.append(im)
        extra = f" {r['duration']:.0f}s" if r.get("duration") else ""
        labels.append(latin_label(f"{r['rid']} {r['source']}{extra}", r["rid"]))
    out_path = out_path or os.path.join(staging_dir(), "search_sheet.jpg")
    return _tile(imgs, labels, cols, 360, out_path)


def trim_borders(path, pad=24):
    """Crop uniform background around content (embeds render in a big empty page)."""
    from PIL import ImageChops
    im = Image.open(path).convert("RGB")
    bg = Image.new("RGB", im.size, im.getpixel((im.width - 1, im.height - 1)))
    diff = ImageChops.difference(im, bg).convert("L").point(lambda v: 255 if v > 12 else 0)
    box = diff.getbbox()
    if not box:
        return path
    x0, y0, x1, y1 = box
    im.crop((max(0, x0 - pad), max(0, y0 - pad), min(im.width, x1 + pad), min(im.height, y1 + pad))).save(path)
    return path


def pdf_page_image(pdf_path, page, out_path, crop=None, scale=None, target_px=1800):
    """Render one PDF page (optionally a fractional crop x0,y0,x1,y1) to PNG.
    Without an explicit scale, renders sharp enough that the result's long side is ~target_px
    (PDF diagrams are usually vector, so a small crop can still be crisp)."""
    try:
        import pypdfium2 as pdfium
    except ImportError:
        raise RAError("pypdfium2 not installed (re-run install.sh)")
    x0, y0, x1, y1 = 0.0, 0.0, 1.0, 1.0
    if crop:
        try:
            x0, y0, x1, y1 = [float(v) for v in crop.split(",")]
        except ValueError:
            raise RAError("--crop takes fractions x0,y0,x1,y1 between 0 and 1, e.g. 0.1,0.3,0.9,0.7")
        if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
            raise RAError("--crop fractions must satisfy 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1")
    pdf = pdfium.PdfDocument(pdf_path)
    try:
        if not 1 <= page <= len(pdf):
            raise RAError(f"--page must be 1..{len(pdf)}")
        pg = pdf[page - 1]
        if not scale:
            w_pt, h_pt = pg.get_size()
            long_pt = max((x1 - x0) * w_pt, (y1 - y0) * h_pt)
            scale = min(10.0, max(2.0, target_px / max(long_pt, 1)))
        im = pg.render(scale=scale).to_pil().convert("RGB")
    finally:
        pdf.close()
    if crop:
        im = im.crop((int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height)))
    im.save(out_path)
    return out_path


def preview_image(path, max_side=1280):
    """Small JPEG copy for cheap visual checks; the full-res file is what gets saved."""
    out = os.path.splitext(path)[0] + "_preview.jpg"
    im = Image.open(path)
    im.thumbnail((max_side, max_side))
    im.convert("RGB").save(out, "JPEG", quality=80)
    return out


def discard(paths):
    sd = os.path.realpath(staging_dir())
    removed = []
    for p in paths:
        rp = os.path.realpath(p)
        if not rp.startswith(sd + os.sep):
            raise RAError(f"refusing to delete outside staging: {p}")
        stem = os.path.splitext(rp)[0]
        arts = glob.glob(glob.escape(stem) + "_sheet*.jpg") + glob.glob(glob.escape(stem) + "_page*.jpg")
        for f in [rp, stem + ".meta.json", stem + "_preview.jpg"] + arts:
            if os.path.exists(f):
                os.remove(f)
                removed.append(f)
    return removed


def clean_staging():
    sd = staging_dir()
    n = 0
    for f in glob.glob(os.path.join(sd, "*")):
        if os.path.isfile(f):
            os.remove(f)
            n += 1
        else:
            shutil.rmtree(f, ignore_errors=True)
            n += 1
    return n


def is_artifact(base):
    return (base == "last_search.json" or base.startswith("search_sheet") or base.endswith(".meta.json")
            or base.endswith("_preview.jpg") or base.endswith(".part")
            or re.search(r"_(sheet|page\d+)\.jpg$", base) is not None)


def list_staging():
    sd = staging_dir()
    out = []
    for f in sorted(glob.glob(os.path.join(sd, "*"))):
        base = os.path.basename(f)
        if is_artifact(base):
            continue  # bookkeeping / check artifacts, not assets waiting for a decision
        if os.path.isfile(f):
            out.append((f, human_size(os.path.getsize(f))))
    return out


def safe_name(text):
    return slugify(text, 50)
