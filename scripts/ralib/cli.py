"""`ra` command line. Every command prints compact, agent-friendly text."""
import argparse
import glob
import os
import re
import sys

from . import __version__, config, media, project, search, storage, web, youtube
from .util import (RAError, die, warn, fmt_tc, parse_tc, run, slugify, truncate, which,
                   ext_from_url, probe_url, EXT_BY_CTYPE, human_size)

REFERENCES = os.path.join(project.PLUGIN_ROOT, "references")


# ---------------------------------------------------------------- setup

def cmd_doctor(a):
    ok = True

    def line(good, label, detail=""):
        nonlocal ok
        ok = ok and (good or good is None)
        mark = "OK " if good else ("-- " if good is None else "!! ")
        print(f"{mark} {label:<14} {detail}")

    line(sys.version_info >= (3, 9), "python", sys.version.split()[0])
    for tool, args in (("yt-dlp", ["--version"]), ("ffmpeg", ["-version"]), ("ffprobe", ["-version"]),
                       ("rclone", ["version"]), ("deno", ["--version"])):
        path = which(tool)
        if not path:
            line(False, tool, "missing -> run install.sh")
            continue
        try:
            out = run([path] + args, timeout=30).stdout.strip().splitlines()[0]
        except RAError as e:
            out = str(e).splitlines()[0]
        line(True, tool, truncate(out, 70))
    try:
        import PIL
        line(True, "pillow", PIL.__version__)
    except ImportError:
        line(False, "pillow", "missing -> run install.sh")
    try:
        from playwright.sync_api import sync_playwright
        if a.full:
            with sync_playwright() as p:
                b = p.chromium.launch()
                b.close()
            line(True, "playwright", "chromium launches")
        else:
            line(True, "playwright", "installed (use --full to test browser launch)")
    except ImportError:
        line(False, "playwright", "missing -> run install.sh")
    except Exception as e:  # browser missing
        line(False, "playwright", f"browser problem: {truncate(str(e), 80)}")
    good, msg = storage.check()
    line(good, "storage", msg)
    cfg = config.shown()
    line(True, "config", config.CONFIG_PATH if os.path.exists(config.CONFIG_PATH) else "(defaults; not saved yet)")
    line(None if not cfg["pexels_api_key"].startswith("(set") else True, "pexels key", cfg["pexels_api_key"])
    line(None if not cfg["pixabay_api_key"].startswith("(set") else True, "pixabay key", cfg["pixabay_api_key"])
    cur = config.state().get("current")
    line(True, "project", cur or "(none selected)")
    print("READY" if ok else "NOT READY - fix the !! lines (see `ra guide setup`)")
    return 0 if ok else 1


def cmd_update(a):
    py = sys.executable
    p = run([py, "-m", "pip", "install", "-U", "-q", "yt-dlp[default,deno]"], timeout=600, check=False)
    print(p.stdout.strip() or "", p.stderr.strip() or "")
    print("yt-dlp:", run(["yt-dlp", "--version"], timeout=30).stdout.strip())


def cmd_config(a):
    if a.action == "show":
        for k, v in config.shown().items():
            print(f"{k} = {v}")
    elif a.action == "path":
        print(config.CONFIG_PATH)
    elif a.action == "get":
        if not a.key:
            die("usage: ra config get <key>")
        v = config.get(a.key)
        print("(set)" if a.key in config.SECRET_KEYS and v else ("" if v is None else v))
    elif a.action == "set":
        if not a.key or a.value is None:
            die("usage: ra config set <key> <value>")
        v = config.set_value(a.key, a.value)
        print(f"{a.key} = {'(set)' if a.key in config.SECRET_KEYS else v}")
    elif a.action == "init":
        print("created" if config.ensure_file() else "exists", config.CONFIG_PATH)


def cmd_guide(a):
    files = sorted(glob.glob(os.path.join(REFERENCES, "*.md")))
    names = [os.path.splitext(os.path.basename(f))[0] for f in files]
    if not a.topic:
        print("Guides (ra guide <name>):")
        for f, n in zip(files, names):
            with open(f, encoding="utf-8") as fh:
                first = fh.readline().strip("# \n")
            print(f"  {n:<16} {first}")
        return
    if a.topic not in names:
        die(f"no guide '{a.topic}'. Have: {', '.join(names)}")
    with open(os.path.join(REFERENCES, a.topic + ".md"), encoding="utf-8") as fh:
        print(fh.read())


# ---------------------------------------------------------------- projects

def cmd_init(a):
    depth = a.depth or config.get("default_depth")
    base, data = project.init(a.name, a.title or a.name.replace("-", " ").title(), depth)
    print(f"Project '{data['slug']}' created and selected.")
    print(f"  local text files: {base}")
    print(f"  assets go to:     {data['drive_path']}/03_assets/")
    print(f"  depth: {depth}   checkpoint: {config.get('checkpoint')}")
    print("  files: 00_brief.md, 01_research/research_notes.md, 01_research/sources.md, "
          "asset_log.csv, shot_list.md")


def cmd_use(a):
    slug = project.resolve(a.name)
    config.set_state(current=slug)
    print(f"current project: {slug} ({project.local_dir(slug)})")


def cmd_projects(a):
    cur = config.state().get("current")
    rows = project.list_projects()
    if not rows:
        print(f"no projects in {config.get('local_root')}")
    for m in rows:
        star = "*" if m["slug"] == cur else " "
        n = len(project.read_log(m["slug"]))
        print(f"{star} {m['slug']:<32} {truncate(m.get('title', ''), 40):<40} {n} assets  ({m.get('created')})")


def cmd_status(a):
    slug = project.resolve(a.project)
    m = project.meta(slug)
    rows = project.read_log(slug)
    print(f"{m['title']}  [{slug}]  depth={m.get('depth')}  created={m.get('created')}")
    print(f"local: {project.local_dir(slug)}")
    print(f"drive: {m.get('drive_path')}")
    by_type, by_sec, by_status = {}, {}, {}
    for r in rows:
        by_type[r["type"]] = by_type.get(r["type"], 0) + 1
        by_sec[r["section"]] = by_sec.get(r["section"], 0) + 1
        by_status[r["status"]] = by_status.get(r["status"], 0) + 1
    fmt = lambda d: ", ".join(f"{k}:{v}" for k, v in sorted(d.items())) or "-"  # noqa: E731
    print(f"assets: {len(rows)}   by type: {fmt(by_type)}")
    print(f"by section: {fmt(by_sec)}")
    print(f"by status:  {fmt(by_status)}")
    scripts = project.script_versions(slug)
    print(f"script versions: {len(scripts)}" + (f" (latest {os.path.basename(scripts[-1])})" if scripts else ""))
    staged = media.list_staging()
    if staged:
        print(f"staging: {len(staged)} file(s) waiting - save or `ra discard` them")


def cmd_sync(a):
    slug = project.resolve(a.project)
    dest = project.sync(slug)
    print(f"synced text files -> {dest}" if dest else "local mode: nothing to sync")


# ---------------------------------------------------------------- video funnel

def cmd_yt_search(a):
    res = youtube.search(a.query, a.limit)
    if not res:
        print("no results")
    youtube.print_search(res)


def cmd_yt_info(a):
    youtube.print_info(youtube.info(a.url), desc_chars=a.desc_chars)


def cmd_yt_transcript(a):
    vid, chunks = youtube.fetch_transcript(a.url, lang=a.lang, refresh=a.refresh)
    url = youtube.normalize_url(a.url)
    if a.project or config.state().get("current"):
        try:
            slug = project.resolve(a.project)
            path = youtube.save_transcript_text(vid, url, chunks,
                                                os.path.join(project.local_dir(slug), "01_research", "transcripts"))
            print(f"# saved: {path}")
        except RAError:
            pass
    total = fmt_tc(chunks[-1][1]) if chunks else "00:00"
    print(f"# {vid} | {len(chunks)} chunks | ends {total}")
    if a.grep:
        hits, groups = youtube.grep(chunks, a.grep, a.context)
        print(f"# {len(hits)} matching chunk(s) for /{a.grep}/")
        for lo, hi in groups:
            print("\n".join(youtube.format_chunks(chunks[lo:hi + 1])))
            print("--")
        return
    if a.range:
        s, _, e = a.range.partition("-")
        chunks = youtube.select_range(chunks, parse_tc(s) if s else None, parse_tc(e) if e else None)
    lines = youtube.format_chunks(chunks)
    if a.max_lines and len(lines) > a.max_lines:
        print("\n".join(lines[: a.max_lines]))
        print(f"# … {len(lines) - a.max_lines} more lines (use --range or --grep)")
    else:
        print("\n".join(lines))


def cmd_clip(a):
    start, end = parse_tc(a.start), parse_tc(a.end)
    info = media.clip(a.url, start, end, allow_long=a.allow_long, height=a.height)
    print(f"staged:  {info['path']}  ({info['size']}, {info['duration'] or 0:.1f}s)")
    print(f"video:   {info['title']}  [{info['channel'] or info['extractor']}]")
    print(f"link:    {youtube.ts_url(info['url'], start)}")
    print(f"sheet:   {info['sheet']}  ({info['sheet_frames']} frames, every {info['sheet_every']:.1f}s)")
    chunks = youtube.cached_chunks(info["id"]) if info["extractor"].lower() == "youtube" else None
    if chunks:
        part = youtube.select_range(chunks, start, end)
        if part:
            print("transcript of segment:")
            print("\n".join("  " + l for l in youtube.format_chunks(part)))
    print("next: look at the sheet (watch the file only if motion matters), then "
          "`ra save <staged file> --type clip ...` or `ra discard <staged file>`")


def cmd_sheet(a):
    out, every, n = media.video_sheet(a.video, offset=parse_tc(a.offset) if a.offset else 0,
                                      every=a.every, cols=a.cols, max_frames=a.max_frames)
    print(f"sheet: {out}  ({n} frames, every {every:.1f}s)")


# ---------------------------------------------------------------- media search & web

def cmd_media_search(a):
    sources = [s.strip() for s in a.source.split(",")] if a.source else None
    res = search.search(a.query, kind=a.kind, sources=sources, limit=a.limit)
    if not res:
        print("no results (try other words, --kind, or --source)")
        return
    search.print_results(res)
    if a.sheet:
        print(f"preview sheet: {media.image_sheet(res)}")
    print("save one with: ra save --result R<n> --type image|broll --section S0x --desc <short-desc>")


def cmd_screenshot(a):
    sd = media.staging_dir()
    name = a.name or web.default_shot_name(a.url)
    out = os.path.join(sd, f"shot_{slugify(name, 60)}.png")
    info = web.screenshot(a.url, out, full=a.full, selector=a.selector, scale=a.scale,
                          width=a.width, height=a.height, wait_ms=a.wait, hide=a.hide, dark=a.dark)
    archived = ""
    if a.archive:
        try:
            archived = web.wayback_save(a.url)
        except RAError as e:
            print(f"archive: failed - {e}")
    media.write_sidecar(out, {"url": a.url, "final_url": info["final_url"], "title": info["title"],
                              "archived_url": archived})
    preview = media.preview_image(out)
    print(f"staged:  {out}  ({human_size(os.path.getsize(out))}, scale {info['scale']}x)")
    print(f"check:   {preview}  (small preview - look at this one)")
    print(f"page:    {truncate(info['title'], 90)}")
    if archived:
        print(f"archive: {archived}")
    print("next: view the image to check it, then `ra save <staged file> --type screenshot ...` or `ra discard`")


def cmd_archive(a):
    if a.action == "save":
        print(web.wayback_save(a.url))
    else:
        snaps = web.wayback_find(a.url, date=a.date)
        if not snaps:
            print("no snapshots found")
        for s in snaps:
            ts = s["timestamp"]
            print(f"{ts[:4]}-{ts[4:6]}-{ts[6:8]} {ts[8:10]}:{ts[10:12]}  {s['url']}")


# ---------------------------------------------------------------- saving & log

def _guess_ext(atype, src, is_url, given, ctype=""):
    if given:
        return given.lstrip(".").lower()
    if not is_url:
        ext = os.path.splitext(src)[1].lstrip(".").lower()
        if ext:
            return ext
    else:
        ctype = ctype.split(";")[0].strip().lower()
        if ctype in EXT_BY_CTYPE and ctype not in ("application/octet-stream",):
            return EXT_BY_CTYPE[ctype]
        ext = ext_from_url(src)
        if ext and ext not in ("php", "aspx", "asp", "cgi", "html", "htm"):
            return ext
    return project.ASSET_TYPES[atype][2]


def _check_url_is_file(url, atype, ext_given):
    """Refuse to save error pages / web pages as if they were files. Returns content type."""
    status, ctype, _final = probe_url(url)
    if status is not None and status >= 400:
        raise RAError(f"URL returned HTTP {status} - nothing saved. Find another copy (try "
                      "`ra archive find <url>`), or log it with --status manual.")
    base = ctype.split(";")[0].strip().lower()
    if base in ("text/html", "application/xhtml+xml") and (ext_given or "").lower() not in ("html", "htm"):
        raise RAError("URL returns a web page (text/html), not a file - nothing saved. Use the direct "
                      "file link, `ra screenshot <url>` for the page itself, or --status manual "
                      "(add --ext html to really keep the HTML).")
    if status is None:
        warn("could not pre-check the URL; trying the download anyway")
    return ctype


def cmd_save(a):
    slug = project.resolve(a.project)
    if a.type not in project.ASSET_TYPES:
        die(f"--type must be one of: {', '.join(project.ASSET_TYPES)}")
    rows = project.read_log(slug)
    aid = project.next_id(rows)
    src = a.source
    src_url, lic, author, src_name = a.source_url, a.license, a.author, a.source_name
    t_in, t_out, archived, notes = a.time_in, a.time_out, a.archived_url, a.notes or ""

    if a.result:
        r = search.get_result(a.result)
        src = src or r.get("download_url")
        src_url = src_url or r.get("page_url")
        lic = lic or r.get("license")
        author = author or r.get("author")
        src_name = src_name or r.get("source", "").split("/")[0]
        if not src:
            die(f"{a.result} has no direct file. Open {r.get('page_url')} or use `ra clip` for films.")

    is_url = bool(src) and bool(re.match(r"^https?://", src))
    if src and not is_url:
        if not os.path.isfile(src):
            die(f"file not found: {src}")
        side = media.read_sidecar(src)
        if side.get("start") is not None:  # staged clip
            src_url = src_url or youtube.ts_url(side.get("url", ""), side["start"])
            t_in = t_in or fmt_tc(side["start"])
            t_out = t_out or fmt_tc(side["end"])
            src_name = src_name or side.get("channel") or side.get("extractor")
            if side.get("title") and side["title"] not in notes:
                notes = (notes + " | " if notes else "") + f"from: {side['title']}"
        elif side.get("url"):  # staged screenshot
            src_url = src_url or side.get("final_url") or side["url"]
            archived = archived or side.get("archived_url")
            if side.get("title") and side["title"] not in notes:
                notes = (notes + " | " if notes else "") + f"page: {side['title']}"

    status = a.status or ("manual" if not src else "saved")
    filename, rel, dest = "", "", ""
    if src and status != "manual":
        ctype = _check_url_is_file(src, a.type, a.ext) if is_url else ""
        ext = _guess_ext(a.type, src, is_url, a.ext, ctype)
        filename = project.build_filename(a.section, a.type, src_name, a.desc, aid, ext)
        rel = project.asset_rel(slug, a.type, filename)
        if is_url:
            dest = storage.put_url(src, rel, media.staging_dir())
        else:
            in_staging = os.path.realpath(src).startswith(os.path.realpath(media.staging_dir()) + os.sep)
            dest = storage.put_file(src, rel, move=True)
            if in_staging:  # remove its contact sheet / sidecar too
                media.discard([src])
    row = {
        "id": aid, "section": (a.section or "GEN").upper(), "type": a.type, "description": a.desc,
        "source_name": src_name or "", "source_url": src_url or (src if is_url else ""),
        "time_in": t_in or "", "time_out": t_out or "", "archived_url": archived or "",
        "license": lic or "", "author": author or "", "accessed": project.today(),
        "filename": filename, "drive_path": rel, "status": status, "verified": a.verified or "",
        "notes": notes,
    }
    project.append_log(slug, row)
    if status == "manual":
        print(f"{aid} logged as MANUAL (no file) - {a.desc}")
    else:
        print(f"{aid} saved -> {dest}")
    if not row["license"] and a.type in ("image", "broll", "audio"):
        print("note: licence empty - add it with `ra log-edit "
              f"{aid} --license \"...\"` if known")


def cmd_log(a):
    slug = project.resolve(a.project)
    rows = project.read_log(slug)
    if a.section:
        rows = [r for r in rows if r["section"].upper() == a.section.upper()]
    if a.type:
        rows = [r for r in rows if r["type"] == a.type]
    if a.status:
        rows = [r for r in rows if r["status"] == a.status]
    if a.csv:
        with open(project.log_path(slug), encoding="utf-8") as f:
            print(f.read())
        return
    if not rows:
        print("(no assets)")
    for r in rows:
        tc = f" {r['time_in']}-{r['time_out']}" if r.get("time_in") else ""
        print(f"{r['id']} {r['section']:<4} {r['type']:<10} {r['status']:<8} "
              f"{truncate(r['description'], 50):<50} [{truncate(r['source_name'], 18)}{tc}]")
        if a.verbose:
            print(f"      {r['source_url']}")
            print(f"      file: {r['filename'] or '-'}  licence: {truncate(r['license'], 60) or '-'}"
                  f"  verified: {r['verified'] or '-'}")
            if r.get("notes"):
                print(f"      notes: {truncate(r['notes'], 120)}")


def cmd_log_edit(a):
    slug = project.resolve(a.project)
    changes = {k: getattr(a, k) for k in ("section", "description", "license", "author", "status",
                                          "verified", "notes", "archived_url", "source_url")}
    if a.section:
        changes["section"] = a.section.upper()
    r = project.update_log(slug, a.id, **changes)
    print(f"{r['id']} updated")


def cmd_discard(a):
    removed = media.discard(a.paths)
    print(f"removed {len(removed)} file(s)")


def cmd_staging(a):
    if a.clean:
        print(f"removed {media.clean_staging()} item(s) from {media.staging_dir()}")
        return
    files = media.list_staging()
    if not files:
        print(f"staging empty ({media.staging_dir()})")
    for f, size in files:
        print(f"{size:>8}  {f}")


def cmd_script(a):
    slug = project.resolve(a.project)
    if a.action == "add":
        if not a.file:
            die("usage: ra script add <file|->")
        text = sys.stdin.read() if a.file == "-" else open(a.file, encoding="utf-8").read()
        before = len(project.script_versions(slug))
        path, n, prev = project.add_script(slug, text)
        words = len(re.findall(r"\b\w+\b", text))
        if n == before:
            print(f"script unchanged - still v{n}: {path}")
            return
        print(f"saved script v{n}: {path}  ({words} words ≈ {words / 150:.1f} min at 150 wpm)")
        if prev:
            print(f"previous version: {prev}")
    else:
        v = project.script_versions(slug)
        print(v[-1] if v else "(no script saved yet)")


# ---------------------------------------------------------------- parser

def build_parser():
    p = argparse.ArgumentParser(prog="ra", description="Research & assets toolkit for video research.")
    p.add_argument("--version", action="version", version=f"ra {__version__}")
    sub = p.add_subparsers(dest="cmd", metavar="<command>")

    def add(name, fn, help_):
        sp = sub.add_parser(name, help=help_, description=help_)
        sp.set_defaults(fn=fn)
        return sp

    sp = add("doctor", cmd_doctor, "check tools, Drive connection and config")
    sp.add_argument("--full", action="store_true", help="also test launching the browser")
    add("update", cmd_update, "upgrade yt-dlp (do this when YouTube downloads start failing)")
    sp = add("config", cmd_config, "show/get/set configuration")
    sp.add_argument("action", choices=["show", "get", "set", "path", "init"])
    sp.add_argument("key", nargs="?")
    sp.add_argument("value", nargs="?")
    sp = add("guide", cmd_guide, "print a bundled methodology guide")
    sp.add_argument("topic", nargs="?")

    sp = add("init", cmd_init, "create a project for one video and select it")
    sp.add_argument("name", help="kebab-case project name, e.g. why-concorde-failed")
    sp.add_argument("--title")
    sp.add_argument("--depth", choices=["quick", "standard", "deep"])
    sp = add("use", cmd_use, "select the current project")
    sp.add_argument("name")
    add("projects", cmd_projects, "list projects")
    sp = add("status", cmd_status, "project summary")
    sp.add_argument("--project")
    sp = add("sync", cmd_sync, "mirror the project's text files to Drive")
    sp.add_argument("--project")

    sp = add("yt-search", cmd_yt_search, "gate 1: search YouTube (metadata only)")
    sp.add_argument("query")
    sp.add_argument("--limit", type=int, default=10)
    sp = add("yt-info", cmd_yt_info, "gate 1: metadata, chapters, caption availability for one video")
    sp.add_argument("url")
    sp.add_argument("--desc-chars", type=int, default=700)
    sp = add("yt-transcript", cmd_yt_transcript, "gate 2: timestamped transcript (cached), with grep/range")
    sp.add_argument("url")
    sp.add_argument("--lang")
    sp.add_argument("--grep", help="regex, case-insensitive, e.g. 'bankrupt|chapter 11'")
    sp.add_argument("--context", type=int, default=1, help="chunks of context around grep hits")
    sp.add_argument("--range", help="e.g. 10:00-14:30")
    sp.add_argument("--max-lines", type=int, default=400)
    sp.add_argument("--project")
    sp.add_argument("--refresh", action="store_true")
    sp = add("clip", cmd_clip, "gate 3: download only a segment to staging + make a contact sheet")
    sp.add_argument("url")
    sp.add_argument("--start", required=True)
    sp.add_argument("--end", required=True)
    sp.add_argument("--allow-long", action="store_true")
    sp.add_argument("--height", type=int)
    sp = add("sheet", cmd_sheet, "contact sheet for any local video file")
    sp.add_argument("video")
    sp.add_argument("--every", type=float)
    sp.add_argument("--offset")
    sp.add_argument("--cols", type=int)
    sp.add_argument("--max-frames", type=int)

    sp = add("media-search", cmd_media_search, "search images / video (b-roll, archival) with licences")
    sp.add_argument("query")
    sp.add_argument("--kind", choices=["image", "video"], default="image")
    sp.add_argument("--source", help="comma list: " + ",".join(search.SOURCES))
    sp.add_argument("--limit", type=int, default=6, help="per source")
    sp.add_argument("--sheet", action="store_true", help="build one labelled preview image of all results")
    sp = add("screenshot", cmd_screenshot, "screenshot a web page (headline, article, tweet, document)")
    sp.add_argument("url")
    sp.add_argument("--full", action="store_true", help="full page instead of first screen")
    sp.add_argument("--selector", help="CSS selector of one element, e.g. 'h1' or 'article'")
    sp.add_argument("--scale", type=float)
    sp.add_argument("--width", type=int, default=1920)
    sp.add_argument("--height", type=int, default=1080)
    sp.add_argument("--wait", type=int, default=2500, help="ms to wait after load")
    sp.add_argument("--hide", action="append", help="extra CSS selector to hide (repeatable)")
    sp.add_argument("--dark", action="store_true")
    sp.add_argument("--archive", action="store_true", help="also save the page to the Wayback Machine")
    sp.add_argument("--name")
    sp = add("archive", cmd_archive, "Wayback Machine: save a page now, or find old snapshots")
    sp.add_argument("action", choices=["save", "find"])
    sp.add_argument("url")
    sp.add_argument("--date", help="YYYY / YYYYMM / YYYYMMDD -> closest snapshot")

    sp = add("save", cmd_save, "THE way to keep an asset: name it, upload it, log it")
    sp.add_argument("source", nargs="?", help="staged file or URL (omit with --result or --status manual)")
    sp.add_argument("--type", required=True, help=", ".join(project.ASSET_TYPES))
    sp.add_argument("--desc", required=True, help="short description, becomes part of filename")
    sp.add_argument("--section", help="S01, S02 … (sub-question / chapter), default GEN")
    sp.add_argument("--project")
    sp.add_argument("--result", help="R<n> from the last media-search")
    sp.add_argument("--source-name", help="publisher/channel, e.g. CNN, NASA, NYT")
    sp.add_argument("--source-url")
    sp.add_argument("--in", dest="time_in")
    sp.add_argument("--out", dest="time_out")
    sp.add_argument("--license")
    sp.add_argument("--author")
    sp.add_argument("--archived-url")
    sp.add_argument("--notes")
    sp.add_argument("--ext")
    sp.add_argument("--status", choices=["saved", "manual"])
    sp.add_argument("--verified", help="how it was checked: sheet | watched | transcript | viewed | no")
    sp = add("log", cmd_log, "list assets in the project log")
    sp.add_argument("--project")
    sp.add_argument("--section")
    sp.add_argument("--type")
    sp.add_argument("--status")
    sp.add_argument("-v", "--verbose", action="store_true")
    sp.add_argument("--csv", action="store_true")
    sp = add("log-edit", cmd_log_edit, "edit fields of a logged asset")
    sp.add_argument("id")
    sp.add_argument("--project")
    for f in ("section", "description", "license", "author", "status", "verified", "notes",
              "archived-url", "source-url"):
        sp.add_argument("--" + f, dest=f.replace("-", "_"))
    sp = add("discard", cmd_discard, "delete staged files you decided not to keep")
    sp.add_argument("paths", nargs="+")
    sp = add("staging", cmd_staging, "list (or --clean) temporary files")
    sp.add_argument("--clean", action="store_true")
    sp = add("script", cmd_script, "store a script version in the project (add) or print latest path")
    sp.add_argument("action", choices=["add", "latest"])
    sp.add_argument("file", nargs="?")
    sp.add_argument("--project")
    return p


def main(argv=None):
    parser = build_parser()
    a = parser.parse_args(argv)
    if not getattr(a, "fn", None):
        parser.print_help()
        return 0
    try:
        rc = a.fn(a)
        return rc or 0
    except RAError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
