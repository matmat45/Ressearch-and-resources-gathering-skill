"""`ra` command line. Every command prints compact, agent-friendly text."""
import argparse
import glob
import json
import os
import re
import shutil
import sys

from . import __version__, DEPS_VERSION, checks, config, drive, media, project, search, storage, web, youtube
from .util import (RAError, die, warn, fmt_tc, parse_tc, run, slugify, truncate, which,
                   ext_from_url, probe_url, http_download, site_name, EXT_BY_CTYPE, human_size)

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
    for mod in ("pypdfium2", "openpyxl"):
        try:
            __import__(mod)
            line(True, mod, "installed")
        except ImportError:
            line(False, mod, "missing -> run /research-setup (install.sh)")
    if which("fc-list"):
        n = len(run(["fc-list", ":lang=ar"], timeout=30, check=False).stdout.splitlines())
        line(n > 0, "arabic fonts", f"{n} font(s)" if n else "none -> run /research-setup (install.sh)")
    stamp = os.path.join(os.path.expanduser(os.environ.get("RA_HOME", "~/.local/share/research-assets")),
                         "installed.json")
    try:
        with open(stamp, encoding="utf-8") as fh:
            have = int(json.load(fh).get("deps_version", 0))
    except (OSError, ValueError):
        have = 0
    line(have >= DEPS_VERSION, "toolkit deps",
         f"v{have} (current)" if have >= DEPS_VERSION else
         f"v{have} installed, plugin needs v{DEPS_VERSION} -> run /research-setup (install.sh)")
    print("READY" if ok else "NOT READY - fix the !! lines (see `ra guide setup`)")
    return 0 if ok else 1


def cmd_update(a):
    py = sys.executable
    p = run([py, "-m", "pip", "install", "-U", "-q", "yt-dlp[default,deno]"], timeout=600, check=False)
    print(p.stdout.strip() or "", p.stderr.strip() or "")
    print("yt-dlp:", run(["yt-dlp", "--version"], timeout=30).stdout.strip())


def cmd_drive_connect(a):
    if a.action == "start":
        url, scope = drive.start(remote=a.remote, full_access=a.full_access, replace=a.replace)
        print("Give the user this link to open in their own browser:\n")
        print(url + "\n")
        print("Tell them:")
        print("  1. Open the link, choose the Google account, approve. (If Google warns the app is")
        print("     unverified: Advanced -> continue.)")
        print("  2. The browser then shows an error page like 'This site can't be reached'. That's")
        print("     expected. Copy the WHOLE address from the address bar (it starts with")
        print("     http://127.0.0.1:53682/ and contains code=) and paste it back here.")
        print(f"\naccess requested: {scope}" + ("  (only files this tool creates; the rest of the "
              "Drive stays invisible)" if scope == "drive.file" else "  (whole Drive)"))
        print("then run: ra drive-connect finish \"<pasted address>\"")
    elif a.action == "finish":
        if not a.pasted:
            die('usage: ra drive-connect finish "<address the user pasted>"')
        dest, scope = drive.finish(a.pasted, folder=a.folder)
        print(f"Google Drive connected. Research and assets will go to: {dest}  (access: {scope})")
        print("check with: ra doctor")
    elif a.action == "cancel":
        print("cancelled" if drive.cancel() else "nothing in progress")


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
    vid, chunks, tmeta = youtube.fetch_transcript(a.url, lang=a.lang, refresh=a.refresh)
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
    print(f"# {vid} | lang: {tmeta.get('lang')} ({tmeta.get('kind')}) | {len(chunks)} chunks | ends {total}")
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
    print(f"LOOK AT: {info['sheet']}  ({info['sheet_frames']} frames, every {info['sheet_every']:.1f}s)")
    checks.record(info["path"], {"kind": "media", "look_at": [info["sheet"]], "problems": []})
    chunks = youtube.cached_chunks(info["id"]) if info["extractor"].lower() == "youtube" else None
    if chunks:
        part = youtube.select_range(chunks, start, end)
        if part:
            print("transcript of segment:")
            print("\n".join("  " + l for l in youtube.format_chunks(part)))
    print("next: look at the sheet (watch the staged file only if motion/audio matters), judge it with\n"
          "      `ra guide quality-gate`, then `ra save <staged> --type clip --verified sheet|watched "
          "--confirms \"...\" ...` or `ra discard <staged>`")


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
    print("next: shortlist from the list/sheet, then stage each candidate to inspect the real file:\n"
          "      ra stage --result R<n> --type image|broll")


def cmd_screenshot(a):
    sd = media.staging_dir()
    name = a.name or web.default_shot_name(a.url)
    out = os.path.join(sd, f"shot_{slugify(name, 60)}.png")
    social = None if a.no_embed else web.social_embed(a.url, dark=a.dark)
    target, width, height, wait = a.url, a.width, a.height, a.wait
    if social:
        target, width, height, wait = social[1], 600, 1400, max(a.wait, 5000)
        print(f"social:  {social[0]} post -> using its public embed page (no login wall)")
    info = web.screenshot(target, out, full=a.full, selector=a.selector, scale=a.scale,
                          width=width, height=height, wait_ms=wait, hide=a.hide, dark=a.dark,
                          locale=a.locale)
    if social:
        media.trim_borders(out)
        info["final_url"] = a.url  # cite the post itself, not the embed page
        info["title"] = f"{social[0]} post"
    archived = ""
    if a.archive:
        try:
            archived = web.wayback_save(a.url)
        except RAError as e:
            print(f"archive: failed - {e}")
    media.write_sidecar(out, {"url": a.url, "final_url": info["final_url"], "title": info["title"],
                              "archived_url": archived, "source_name": site_name(info["final_url"] or a.url)})
    preview = media.preview_image(out)
    checks.record(out, {"kind": "image", "look_at": [preview], "problems": []})
    print(f"staged:  {out}  ({human_size(os.path.getsize(out))}, scale {info['scale']}x)")
    print(f"LOOK AT: {preview}  (small preview of the full-resolution file)")
    print(f"page:    {truncate(info['title'], 90)}")
    if archived:
        print(f"archive: {archived}")
    print("next: look at it (outlet + date visible? no banner/paywall overlay? right text?), then\n"
          "      `ra save <staged> --type screenshot --verified viewed --confirms \"...\" ...` or `ra discard`")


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


# ---------------------------------------------------------------- stage -> inspect -> save

VERIFY_METHODS = {
    "sheet": "looked at the contact sheet",
    "watched": "watched the staged segment natively",
    "viewed": "looked at the image / preview",
    "read": "read the page text / data rows",
    "listened": "listened to the staged audio",
}
CONFIRM_MIN_CHARS = 20


def _check_url_is_file(url, ext_given=None):
    """Refuse error pages / web pages before downloading. Returns content type."""
    status, ctype, _final = probe_url(url)
    if status is not None and status >= 400:
        raise RAError(f"URL returned HTTP {status} - nothing staged. Find another copy (try "
                      "`ra archive find <url>`), or log it with `ra save --status manual`.")
    base = ctype.split(";")[0].strip().lower()
    if base in ("text/html", "application/xhtml+xml") and (ext_given or "").lower() not in ("html", "htm"):
        raise RAError("URL returns a web page (text/html), not a file - nothing staged. Use the direct "
                      "file link, or `ra screenshot <url>` for the page itself.")
    if status is None:
        warn("could not pre-check the URL; trying the download anyway")
    return ctype


def _ext_for(url, ctype, given, atype):
    if given:
        return given.lstrip(".").lower()
    base = ctype.split(";")[0].strip().lower()
    generic = base in ("", "text/plain", "application/octet-stream", "binary/octet-stream")
    if base in EXT_BY_CTYPE and not generic:
        return EXT_BY_CTYPE[base]
    ext = ext_from_url(url)  # servers often label .csv/.mp4 as text/plain or octet-stream
    if ext and ext not in ("php", "aspx", "asp", "cgi", "html", "htm"):
        return ext
    if base in EXT_BY_CTYPE:
        return EXT_BY_CTYPE[base]
    return project.ASSET_TYPES[atype][2]


def _unique(path):
    stem, ext = os.path.splitext(path)
    n = 2
    while os.path.exists(path):
        path = f"{stem}-{n}{ext}"
        n += 1
    return path


def cmd_stage(a):
    """Bring a file into staging (download or copy) and inspect it. Nothing is saved yet."""
    if a.type not in project.ASSET_TYPES:
        die(f"--type must be one of: {', '.join(project.ASSET_TYPES)}")
    meta = {"source_url": a.source_url or "", "license": a.license or "", "author": a.author or "",
            "source_name": a.source_name or ""}
    src = a.source
    if a.result:
        r = search.get_result(a.result)
        src = src or r.get("download_url")
        if not src:
            die(f"{a.result} has no direct file. Open {r.get('page_url')}, or use `ra clip` for films.")
        meta["source_url"] = meta["source_url"] or r.get("page_url") or ""
        meta["license"] = meta["license"] or r.get("license") or ""
        meta["author"] = meta["author"] or r.get("author") or ""
        meta["source_name"] = meta["source_name"] or (r.get("source") or "").split("/")[0]
        meta["title"] = r.get("title") or ""
    if not src:
        die("give a URL or local file, or --result R<n> from the last media-search")
    sd = media.staging_dir()
    max_bytes = int(config.get("max_stage_mb") or 500) * 1024 * 1024
    if re.match(r"^https?://", src):
        ctype = _check_url_is_file(src, a.ext)
        ext = _ext_for(src, ctype, a.ext, a.type)
        name = slugify(a.name or os.path.splitext(os.path.basename(src.split("?")[0]))[0] or a.type, 50)
        dest = _unique(os.path.join(sd, f"stage_{name}.{ext}"))
        http_download(src, dest, max_bytes=max_bytes)
        meta["file_url"] = src
        meta["source_url"] = meta["source_url"] or src
    else:
        if not os.path.isfile(src):
            die(f"file not found: {src}")
        ext = (a.ext or os.path.splitext(src)[1].lstrip(".") or project.ASSET_TYPES[a.type][2]).lower()
        name = slugify(a.name or os.path.splitext(os.path.basename(src))[0], 50)
        dest = _unique(os.path.join(sd, f"stage_{name}.{ext}"))
        shutil.copy2(src, dest)
    if not meta["source_name"] and meta["source_url"]:
        meta["source_name"] = site_name(meta["source_url"])
    # correct a wrong extension using the real bytes
    kind = checks.sniff(dest)
    fix = {"pdf": "pdf", "json": "json", "xlsx": "xlsx"}.get(kind)
    if fix and not dest.endswith("." + fix):
        newp = _unique(os.path.splitext(dest)[0] + "." + fix)
        os.replace(dest, newp)
        dest = newp
    media.write_sidecar(dest, {k: v for k, v in meta.items() if v})
    try:
        report = checks.inspect(dest, a.type, find=a.find, page=a.page)
    except RAError:
        media.discard([dest])
        raise
    checks.print_report(dest, report)
    print("next: open every LOOK AT file (and READ text), judge it with `ra guide quality-gate`, then\n"
          "      `ra save <staged> --type ... --verified <how> --confirms \"<what you confirmed>\"` "
          "or `ra discard <staged>`")


def cmd_page_image(a):
    """Turn a page (or a cropped region: diagram, table, highlighted passage) of a staged PDF
    into a staged image that inherits the PDF's source, then inspect it."""
    if not os.path.isfile(a.pdf) or checks.sniff(a.pdf) != "pdf":
        die("give a staged PDF (from `ra stage <url> --type document`)")
    side = media.read_sidecar(a.pdf)
    stem = os.path.splitext(a.pdf)[0]
    suffix = f"_p{a.page}" + ("_crop" if a.crop else "")
    out = _unique(f"{stem}{suffix}.png")
    media.pdf_page_image(a.pdf, a.page, out, crop=a.crop, scale=a.scale)
    meta = {k: v for k, v in side.items() if k in ("source_url", "license", "author", "source_name", "file_url")}
    meta["notes_hint"] = f"page {a.page} of {os.path.basename(a.pdf)}" + (f", crop {a.crop}" if a.crop else "")
    media.write_sidecar(out, meta)
    report = checks.inspect(out, a.type)
    checks.print_report(out, report)
    print(f"next: save it as --type {a.type} (the PDF itself stays staged until you save or discard it)")


def cmd_inspect(a):
    """Re-inspect a staged file, e.g. another PDF page or a phrase search."""
    if not os.path.isfile(a.path):
        die(f"file not found: {a.path}")
    side = media.read_sidecar(a.path)
    atype = a.type or ("clip" if side.get("start") is not None else "other")
    report = checks.inspect(a.path, atype, find=a.find, page=a.page,
                            offset=float(side.get("start") or 0))
    checks.print_report(a.path, report)


def cmd_save(a):
    slug = project.resolve(a.project)
    if a.type not in project.ASSET_TYPES:
        die(f"--type must be one of: {', '.join(project.ASSET_TYPES)}")
    src = a.source
    notes = a.notes or ""

    # ---- MANUAL: nothing downloaded, just a precise pointer for the human
    if a.status == "manual":
        if src and not re.match(r"^https?://", src):
            die("--status manual takes no file (give --source-url instead)")
        if not (a.source_url or src):
            die("--status manual needs --source-url (exact link, timestamped for video)")
        if len(notes) < 5:
            die("--status manual needs --notes explaining why (paywall, failed download, login, ...)")
        rows = project.read_log(slug)
        aid = project.next_id(rows)
        project.append_log(slug, {
            "id": aid, "section": (a.section or "GEN").upper(), "type": a.type, "description": a.desc,
            "source_name": a.source_name or "", "source_url": a.source_url or src,
            "time_in": a.time_in or "", "time_out": a.time_out or "", "archived_url": a.archived_url or "",
            "license": a.license or "", "author": a.author or "", "accessed": project.today(),
            "filename": "", "drive_path": "", "status": "manual", "verified": "", "check_notes": "",
            "notes": notes,
        })
        print(f"{aid} logged as MANUAL (no file) - {a.desc}")
        return

    # ---- SAVED: only staged + inspected files, with an explicit confirmation
    if not src:
        die("give the staged file to save (from `ra stage`, `ra clip` or `ra screenshot`)")
    if re.match(r"^https?://", src):
        die("files are never saved straight from a URL. Stage and inspect first:\n"
            f"  ra stage \"{src}\" --type {a.type}")
    if not os.path.isfile(src):
        die(f"file not found: {src}")
    if not os.path.realpath(src).startswith(os.path.realpath(media.staging_dir()) + os.sep):
        die(f"only staged files can be saved. Stage it first: ra stage \"{src}\" --type {a.type}")
    if not checks.is_inspected(src):
        die("this file was never inspected. Run `ra inspect <file>` and look at the result first.")
    if a.verified not in VERIFY_METHODS:
        die("--verified is required: " + ", ".join(f"{k} ({v})" for k, v in VERIFY_METHODS.items()))
    confirms = (a.confirms or "").strip()
    if len(confirms) < CONFIRM_MIN_CHARS:
        die("--confirms is required: one sentence on what you checked and confirmed, e.g. "
            "\"Shows the CEO saying 'nobody saw it coming', face visible, no watermark, 1080p\"")

    side = media.read_sidecar(src)
    problems = (side.get("inspected") or {}).get("problems") or []
    src_url, lic, author, src_name = a.source_url, a.license, a.author, a.source_name
    t_in, t_out, archived = a.time_in, a.time_out, a.archived_url
    if side.get("start") is not None:  # staged clip
        src_url = src_url or youtube.ts_url(side.get("url", ""), side["start"])
        t_in = t_in or fmt_tc(side["start"])
        t_out = t_out or fmt_tc(side["end"])
        src_name = src_name or side.get("channel") or side.get("extractor")
        if side.get("title") and side["title"] not in notes:
            notes = (notes + " | " if notes else "") + f"from: {side['title']}"
    elif side.get("final_url") or side.get("url"):  # staged screenshot
        src_url = src_url or side.get("final_url") or side["url"]
        archived = archived or side.get("archived_url")
        if side.get("title") and side["title"] not in notes:
            notes = (notes + " | " if notes else "") + f"page: {side['title']}"
    src_url = src_url or side.get("source_url") or ""
    lic = lic or side.get("license") or ""
    author = author or side.get("author") or ""
    src_name = src_name or side.get("source_name") or ""
    if side.get("notes_hint") and side["notes_hint"] not in notes:
        notes = (notes + " | " if notes else "") + side["notes_hint"]
    if side.get("file_url") and side["file_url"] != src_url and side["file_url"] not in notes:
        notes = (notes + " | " if notes else "") + f"file: {side['file_url']}"
    if not lic:
        die("--license is required (e.g. 'Public domain', 'CC BY 4.0', 'fair-use candidate (CNN)'). "
            "Use 'unknown' only if it truly can't be found, and say why in --notes.")
    if not src_url:
        die("--source-url is required (the page you would cite)")
    if problems and not a.accept_problems:
        die("inspection flagged: " + "; ".join(problems) + ". Pick another asset, or if it is still "
            "the best option, re-run with --accept-problems and say why in --confirms.")

    rows = project.read_log(slug)
    aid = project.next_id(rows)
    ext = (a.ext or os.path.splitext(src)[1].lstrip(".") or project.ASSET_TYPES[a.type][2]).lower()
    filename = project.build_filename(a.section, a.type, src_name, a.desc, aid, ext)
    rel = project.asset_rel(slug, a.type, filename)
    dest = storage.put_file(src, rel, move=True)
    media.discard([src])  # its sheet / preview / sidecar
    if problems:
        confirms += " [accepted: " + "; ".join(problems) + "]"
    project.append_log(slug, {
        "id": aid, "section": (a.section or "GEN").upper(), "type": a.type, "description": a.desc,
        "source_name": src_name, "source_url": src_url, "time_in": t_in or "", "time_out": t_out or "",
        "archived_url": archived or "", "license": lic, "author": author, "accessed": project.today(),
        "filename": filename, "drive_path": rel, "status": "saved", "verified": a.verified,
        "check_notes": confirms, "notes": notes,
    })
    print(f"{aid} saved -> {dest}")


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
            if r.get("check_notes"):
                print(f"      checked: {truncate(r['check_notes'], 160)}")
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
    sp = add("drive-connect", cmd_drive_connect,
             "connect Google Drive with just a link (start -> user approves -> finish <pasted address>)")
    sp.add_argument("action", choices=["start", "finish", "cancel"])
    sp.add_argument("pasted", nargs="?", help="finish: the address the browser ended on")
    sp.add_argument("--remote", default="gdrive", help="rclone remote name (default gdrive)")
    sp.add_argument("--folder", default="YouTube Research", help="Drive folder for everything")
    sp.add_argument("--full-access", action="store_true",
                    help="request the whole Drive instead of only files this tool creates")
    sp.add_argument("--replace", action="store_true", help="re-authorize an existing remote")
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
    sp.add_argument("--lang", help="auto (default: the video's own language) or a code: ar, fr, en, es")
    sp.add_argument("--grep", help="regex; ignores case, accents and Arabic letter variants. Use | for "
                                   "spellings/languages, e.g. 'الحكومة|l7oukouma|gouvernement'")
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
    sp.add_argument("--locale", help="browser language, e.g. ar-MA, fr-MA, en-US (sites that switch language)")
    sp.add_argument("--archive", action="store_true", help="also save the page to the Wayback Machine")
    sp.add_argument("--no-embed", action="store_true",
                    help="social posts (X, Instagram, TikTok, Facebook, Reddit) use their public embed page "
                         "by default; this forces the normal page")
    sp.add_argument("--name")
    sp = add("archive", cmd_archive, "Wayback Machine: save a page now, or find old snapshots")
    sp.add_argument("action", choices=["save", "find"])
    sp.add_argument("url")
    sp.add_argument("--date", help="YYYY / YYYYMM / YYYYMMDD -> closest snapshot")

    sp = add("stage", cmd_stage, "download/copy a file to staging and INSPECT it (nothing saved yet)")
    sp.add_argument("source", nargs="?", help="URL or local file (or use --result)")
    sp.add_argument("--type", required=True, help=", ".join(project.ASSET_TYPES))
    sp.add_argument("--result", help="R<n> from the last media-search")
    sp.add_argument("--find", help="PDF: phrase to locate; shows that page")
    sp.add_argument("--page", type=int, help="PDF: page to render and read")
    sp.add_argument("--name", help="short name for the staged file")
    sp.add_argument("--ext")
    sp.add_argument("--source-name")
    sp.add_argument("--source-url", help="page to cite, if different from the file URL")
    sp.add_argument("--license")
    sp.add_argument("--author")
    sp = add("page-image", cmd_page_image,
             "PDF page or cropped region (diagram, table, passage) -> staged image for saving")
    sp.add_argument("pdf", help="a staged PDF")
    sp.add_argument("--page", type=int, required=True)
    sp.add_argument("--crop", help="fractions x0,y0,x1,y1 of the page, e.g. 0.08,0.35,0.92,0.7")
    sp.add_argument("--scale", type=float, help="render scale (default: auto, ~1800px long side)")
    sp.add_argument("--type", default="image", help="image (diagram/chart/table) or screenshot")
    sp = add("inspect", cmd_inspect, "re-inspect a staged file (another PDF page, a phrase, a fresh sheet)")
    sp.add_argument("path")
    sp.add_argument("--type")
    sp.add_argument("--find")
    sp.add_argument("--page", type=int)

    sp = add("save", cmd_save, "keep an INSPECTED staged file: name, upload, log (or log a MANUAL item)")
    sp.add_argument("source", nargs="?", help="staged file (from stage / clip / screenshot)")
    sp.add_argument("--type", required=True, help=", ".join(project.ASSET_TYPES))
    sp.add_argument("--desc", required=True, help="short description, becomes part of filename")
    sp.add_argument("--section", help="S01, S02 … (sub-question / chapter), default GEN")
    sp.add_argument("--project")
    sp.add_argument("--source-name", help="publisher/channel, e.g. CNN, NASA, NYT")
    sp.add_argument("--source-url")
    sp.add_argument("--in", dest="time_in")
    sp.add_argument("--out", dest="time_out")
    sp.add_argument("--license")
    sp.add_argument("--author")
    sp.add_argument("--archived-url")
    sp.add_argument("--notes")
    sp.add_argument("--ext")
    sp.add_argument("--status", choices=["manual"], help="manual = log a pointer, no file")
    sp.add_argument("--verified", help="how you checked it: " + " | ".join(VERIFY_METHODS))
    sp.add_argument("--confirms", help="one sentence: what you checked and confirmed")
    sp.add_argument("--accept-problems", action="store_true",
                    help="save despite inspection warnings (explain in --confirms)")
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
