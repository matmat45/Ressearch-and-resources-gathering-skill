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
from .util import RAError, run, fmt_tc, fmt_count, fmt_duration, truncate, parse_tc, fold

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
    subs = sorted(k for k in (d.get("subtitles") or {}) if k != "live_chat")
    orig = sorted(k for k in (d.get("automatic_captions") or {}) if k.endswith("-orig"))
    pick, kind = choose_caption_lang(d)
    print(f"Language: {d.get('language') or '?'}   Captions: manual={','.join(subs[:12]) or 'none'}  "
          f"auto-original={','.join(orig) or 'none'}  -> transcript will use: "
          f"{pick + ' (' + kind + ')' if pick else 'none available'}")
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


def _pref_codes():
    """Caption language preference from config `languages` (darija/fusha -> ar)."""
    m = {"darija": "ar", "fusha": "ar", "msa": "ar", "arabic": "ar", "french": "fr", "english": "en",
         "spanish": "es", "amazigh": "zgh", "tamazight": "zgh"}
    out = []
    for l in config.get("languages") or []:
        c = m.get(str(l).lower(), str(l).lower())
        if c not in out:
            out.append(c)
    return out or ["ar", "fr", "en"]


def choose_caption_lang(d):
    """Pick the caption track to use: manual in the video's language > auto-generated original
    language (YouTube marks it '-orig') > preferred languages. Returns (code, kind) or (None, None)."""
    subs = [k for k in (d.get("subtitles") or {}) if k != "live_chat"]
    auto = list((d.get("automatic_captions") or {}).keys())
    vlang = (d.get("language") or "").split("-")[0] or None
    prefs = _pref_codes()

    def first(cands, keys):
        for c in cands:
            for k in keys:
                if k == c or k.split("-")[0] == c:
                    return k
        return None
    if subs:
        k = first([vlang] if vlang else [], subs) or first(prefs, subs) or subs[0]
        return k, "manual"
    orig = [k for k in auto if k.endswith("-orig")]
    if orig:
        return orig[0], "auto"
    if auto:
        k = first([vlang] if vlang else [], auto) or first(prefs, auto)
        if k:
            return k, "auto"
    return None, None


def _cache_file(vid, lang):
    return os.path.join(_cache_dir(), f"{vid}.{lang}.json")


def _load_cache(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    meta = {"lang": data.get("lang"), "kind": data.get("kind")}
    return data["id"], [tuple(c) for c in data["chunks"]], meta


def fetch_transcript(url, lang=None, refresh=False):
    """Return (video_id, chunks, meta). chunks = [(start, end, text)]; meta = {lang, kind}.

    lang 'auto' (default) uses the video's own language, so Arabic/Darija, French and
    English videos all work without guessing. Cached on disk.
    """
    lang = lang or config.get("sub_langs") or "auto"
    url = normalize_url(url)
    vid = video_id(url)
    if vid and not refresh:
        if lang == "auto":
            hits = sorted(glob.glob(os.path.join(_cache_dir(), f"{glob.escape(vid)}.*.json")),
                          key=os.path.getmtime, reverse=True)
            if hits:
                return _load_cache(hits[0])
        elif os.path.exists(_cache_file(vid, lang)):
            return _load_cache(_cache_file(vid, lang))

    kind = None
    if lang == "auto":
        d = info(url)
        vid = vid or d.get("id")
        lang, kind = choose_caption_lang(d)
        if not lang:
            raise RAError("this video has no captions in any language. Use chapters/description, "
                          "or stage a short `ra clip` of the likely part and listen to it.")
    tmp = tempfile.mkdtemp(prefix="ra_subs_")
    try:
        langs = lang if kind else f"{lang},{lang}-orig,{lang}-.*"
        cmd = ytdlp() + ["--skip-download", "--no-playlist", "--write-subs", "--write-auto-subs",
                         "--sub-langs", langs, "--sub-format", "json3/vtt/best",
                         "-o", os.path.join(tmp, "%(id)s.%(ext)s"), url]
        run(cmd, timeout=240)
        files = glob.glob(os.path.join(tmp, "*.json3")) + glob.glob(os.path.join(tmp, "*.vtt"))
        if not files:
            raise RAError(f"no captions available in '{lang}'. Try `--lang auto` or another code "
                          "(ar, fr, en, es), or stage a short `ra clip` and listen to it.")

        def rank(p):
            name = os.path.basename(p)
            score = 0
            if f".{lang}.json3" in name or f".{lang}.vtt" in name:
                score -= 10
            if "-orig" in name and not lang.endswith("-orig"):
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
    meta = {"lang": lang, "kind": kind or "requested"}
    with open(_cache_file(vid, lang), "w", encoding="utf-8") as f:
        json.dump({"id": vid, "url": url, "lang": lang, "kind": meta["kind"], "chunks": chunks}, f,
                  ensure_ascii=False)
    return vid, chunks, meta


def cached_chunks(vid, lang=None):
    """Any cached transcript for this video (most recent), or the given language."""
    if lang and lang != "auto":
        path = _cache_file(vid, lang)
        return _load_cache(path)[1] if os.path.exists(path) else None
    hits = sorted(glob.glob(os.path.join(_cache_dir(), f"{glob.escape(vid)}.*.json")),
                  key=os.path.getmtime, reverse=True)
    return _load_cache(hits[0])[1] if hits else None


def format_chunks(chunks):
    return [f"[{fmt_tc(s)}] {t}" for s, _e, t in chunks]


def select_range(chunks, start=None, end=None):
    return [c for c in chunks if (start is None or c[1] >= start) and (end is None or c[0] <= end)]


def grep(chunks, pattern, context=1):
    """Regex search that ignores case, accents, Arabic vowel marks and letter variants
    (see util.fold). Use | for alternatives: 'الحكومة|lhokouma|l7oukouma|gouvernement'."""
    rx = re.compile(fold(pattern), re.IGNORECASE)
    hits = [i for i, c in enumerate(chunks) if rx.search(fold(c[2]))]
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
