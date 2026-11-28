"""Video platform helpers built on yt-dlp: search, metadata, transcripts.

Gate 1 (metadata) and gate 2 (transcript) of the video funnel live here.
yt-dlp supports YouTube plus archive.org, Vimeo, C-SPAN, X, news sites, etc.
"""
import glob
import json
import os
import re
import shutil
import tempfile

from . import config
from .util import RAError, run, fmt_tc, fmt_count, fmt_duration, truncate, parse_tc

YT_ID_RE = re.compile(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([A-Za-z0-9_-]{11})")


def ytdlp():
    return ["yt-dlp", "--no-warnings", "--ignore-config"] + list(config.get("ytdlp_extra_args") or [])


def video_id(url):
    m = YT_ID_RE.search(url)
    if m:
        return m.group(1)
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", url):
        return url
    return None


def normalize_url(url):
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", url):
        return f"https://www.youtube.com/watch?v={url}"
    return url


def ts_url(url, seconds):
    """Link that opens the video at a timestamp (YouTube); other sites unchanged."""
    vid = video_id(url)
    if vid:
        return f"https://www.youtube.com/watch?v={vid}&t={int(seconds)}s"
    return url


# ---------- gate 1: search & metadata ----------

def search(query, limit=10):
    p = run(ytdlp() + ["--flat-playlist", "-J", f"ytsearch{int(limit)}:{query}"], timeout=180)
    data = json.loads(p.stdout)
    results = []
    for i, e in enumerate(data.get("entries") or [], 1):
        results.append({
            "rid": f"V{i}",
            "id": e.get("id"),
            "url": e.get("url") or f"https://www.youtube.com/watch?v={e.get('id')}",
            "title": e.get("title"),
            "channel": e.get("channel") or e.get("uploader"),
            "duration": e.get("duration"),
            "views": e.get("view_count"),
            "description": e.get("description"),
        })
    return results


def print_search(results):
    for r in results:
        print(f"{r['rid']} | {fmt_duration(r['duration'])} | {fmt_count(r['views'])} views | "
              f"{truncate(r['channel'] or '?', 28)} | {truncate(r['title'] or '?', 90)}")
        print(f"     {r['url']}")
        if r.get("description"):
            print(f"     {truncate(r['description'].replace(chr(10), ' '), 160)}")


def info(url):
    p = run(ytdlp() + ["-J", "--skip-download", "--no-playlist", normalize_url(url)], timeout=180)
    return json.loads(p.stdout)


def print_info(d, desc_chars=700):
    date = d.get("upload_date") or ""
    if len(date) == 8:
        date = f"{date[:4]}-{date[4:6]}-{date[6:]}"
    print(f"Title:    {d.get('title')}")
    print(f"Channel:  {d.get('channel') or d.get('uploader')}  ({fmt_count(d.get('channel_follower_count'))} subs)")
    print(f"Date:     {date or '?'}   Duration: {fmt_duration(d.get('duration'))}   Views: {fmt_count(d.get('view_count'))}")
    print(f"URL:      {d.get('webpage_url')}")
    if d.get("license"):
        print(f"License:  {d['license']}")
    subs = sorted((d.get("subtitles") or {}).keys())
    auto = sorted((d.get("automatic_captions") or {}).keys())
    want = config.get("sub_langs") or "en"
    auto_has = [l for l in auto if l == want or l.startswith(want + "-")]
    print(f"Subtitles: manual={','.join(subs[:12]) or 'none'}  auto({want})={'yes' if auto_has else 'no'}")
    chapters = d.get("chapters") or []
    if chapters:
        print("Chapters:")
        for c in chapters:
            print(f"  [{fmt_tc(c.get('start_time', 0))}] {c.get('title')}")
    desc = (d.get("description") or "").strip()
    if desc:
        print("Description:")
        print("  " + truncate(desc, desc_chars).replace("\n", "\n  "))


# ---------- gate 2: transcripts ----------

def _cache_dir():
    d = os.path.join(config.get("cache_dir"), "transcripts")
    os.makedirs(d, exist_ok=True)
    return d


def _parse_json3(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    segs = []
    for ev in data.get("events") or []:
        if "segs" not in ev:
            continue
        text = "".join(s.get("utf8", "") for s in ev["segs"]).replace("\n", " ").strip()
        if not text:
            continue
        start = ev.get("tStartMs", 0) / 1000.0
        dur = ev.get("dDurationMs", 0) / 1000.0
        segs.append((start, dur, re.sub(r"\s+", " ", text)))
    return segs


def _parse_vtt(path):
    segs, last = [], None
    with open(path, encoding="utf-8") as f:
        blocks = f.read().split("\n\n")
    for b in blocks:
        lines = [l for l in b.strip().splitlines() if l.strip()]
        for i, l in enumerate(lines):
            if "-->" in l:
                a, _, rest = l.partition("-->")
                bpart = rest.strip().split(" ")[0]
                try:
                    start, end = parse_tc(a.strip().replace(",", ".")), parse_tc(bpart.replace(",", "."))
                except RAError:
                    break
                text = " ".join(re.sub(r"<[^>]+>", "", t) for t in lines[i + 1:]).strip()
                if text and text != last:
                    segs.append((start, max(0.0, end - start), text))
                    last = text
                break
    return segs


def _merge(segs, max_span=12.0, max_chars=280):
    """Merge caption fragments into readable timestamped chunks (fewer tokens)."""
    chunks, cur, cur_start, cur_end = [], [], None, None
    for start, dur, text in segs:
        if cur and cur_end is not None and start - cur_end > 3.0:  # silence/cut: don't glue across it
            chunks.append((cur_start, cur_end, " ".join(cur)))
            cur, cur_start = [], None
        if cur_start is None:
            cur_start = start
        cur.append(text)
        cur_end = start + dur
        joined = " ".join(cur)
        span = start - cur_start
        sentence_end = joined.rstrip().endswith((".", "?", "!", "…", '"'))
        if span >= max_span or len(joined) >= max_chars or (sentence_end and span >= 4):
            chunks.append((cur_start, cur_end, joined))
            cur, cur_start = [], None
    if cur:
        chunks.append((cur_start, cur_end, " ".join(cur)))
    # de-duplicate rolling repeats between adjacent chunks
    out = []
    for c in chunks:
        if out and c[2] == out[-1][2]:
            continue
        out.append(c)
    return out


def fetch_transcript(url, lang=None, refresh=False):
    """Return (video_id, chunks) where chunks = [(start, end, text)]. Cached on disk."""
    lang = lang or config.get("sub_langs") or "en"
    url = normalize_url(url)
    vid = video_id(url)
    cache = os.path.join(_cache_dir(), f"{vid}.{lang}.json") if vid else None
    if cache and os.path.exists(cache) and not refresh:
        with open(cache, encoding="utf-8") as f:
            data = json.load(f)
        return data["id"], [tuple(c) for c in data["chunks"]]

    tmp = tempfile.mkdtemp(prefix="ra_subs_")
    try:
        langs = f"{lang},{lang}-orig,{lang}-.*,{lang}.*"
        cmd = ytdlp() + ["--skip-download", "--no-playlist", "--write-subs", "--write-auto-subs",
                         "--sub-langs", langs, "--sub-format", "json3/vtt/best",
                         "-o", os.path.join(tmp, "%(id)s.%(ext)s"), url]
        run(cmd, timeout=240)
        files = glob.glob(os.path.join(tmp, "*.json3")) + glob.glob(os.path.join(tmp, "*.vtt"))
        if not files:
            raise RAError("no subtitles/captions available for this video in "
                          f"'{lang}'. Try --lang <code>, or verify by watching a candidate segment "
                          "(`ra clip` + native watch).")

        def rank(p):
            name = os.path.basename(p)
            score = 0
            if f".{lang}.json3" in name or f".{lang}.vtt" in name:
                score -= 10
            if "-orig" in name:
                score += 1
            if name.endswith(".vtt"):
                score += 2
            return score
        best = sorted(files, key=rank)[0]
        if vid is None:
            vid = os.path.basename(best).split(".")[0]
        segs = _parse_json3(best) if best.endswith(".json3") else _parse_vtt(best)
        chunks = _merge(segs)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    cache = os.path.join(_cache_dir(), f"{vid}.{lang}.json")
    with open(cache, "w", encoding="utf-8") as f:
        json.dump({"id": vid, "url": url, "chunks": chunks}, f)
    return vid, chunks


def cached_chunks(vid, lang=None):
    lang = lang or config.get("sub_langs") or "en"
    path = os.path.join(_cache_dir(), f"{vid}.{lang}.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return [tuple(c) for c in json.load(f)["chunks"]]


def format_chunks(chunks):
    return [f"[{fmt_tc(s)}] {t}" for s, _e, t in chunks]


def select_range(chunks, start=None, end=None):
    return [c for c in chunks if (start is None or c[1] >= start) and (end is None or c[0] <= end)]


def grep(chunks, pattern, context=1):
    rx = re.compile(pattern, re.IGNORECASE)
    hits = [i for i, c in enumerate(chunks) if rx.search(c[2])]
    groups, cur = [], None
    for i in hits:
        lo, hi = max(0, i - context), min(len(chunks) - 1, i + context)
        if cur and lo <= cur[1] + 1:
            cur[1] = hi
        else:
            if cur:
                groups.append(cur)
            cur = [lo, hi]
    if cur:
        groups.append(cur)
    return hits, groups


def save_transcript_text(vid, url, chunks, dest_dir):
    os.makedirs(dest_dir, exist_ok=True)
    path = os.path.join(dest_dir, f"{vid}.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# Transcript {vid}\n# {url}\n\n")
        f.write("\n".join(format_chunks(chunks)) + "\n")
    return path
