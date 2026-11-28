"""Image / video search across sources that return licence info with each result.

No-key sources: Wikimedia Commons, Openverse, NASA, Library of Congress, Internet Archive.
Optional keys:  Pexels, Pixabay (free) for stock photos and b-roll.
Results are cached as R1..Rn so `ra stage --result R3` can fetch the file for inspection
and carry its source/licence/author through to `ra save`.
"""
import concurrent.futures as cf
import json
import os
import urllib.parse

from . import config
from .util import RAError, http_json, clean_html, truncate, warn

COMMONS_API = "https://commons.wikimedia.org/w/api.php"


def _commons(query, kind, limit):
    ft = "filetype:video" if kind == "video" else "filetype:bitmap"
    data = http_json(COMMONS_API, params={
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": f"{query} {ft}", "gsrnamespace": 6, "gsrlimit": limit,
        "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 480,
        "iiextmetadatafilter": "LicenseShortName|Artist|ImageDescription|DateTimeOriginal|Credit",
    })
    pages = sorted((data.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    out = []
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata") or {}
        val = lambda k: clean_html((md.get(k) or {}).get("value"))  # noqa: E731
        out.append({
            "source": "commons", "title": p.get("title", "").replace("File:", ""),
            "page_url": ii.get("descriptionurl"), "download_url": ii.get("url"),
            "thumb_url": ii.get("thumburl"), "license": val("LicenseShortName") or "see page",
            "author": truncate(val("Artist"), 80), "width": ii.get("width"), "height": ii.get("height"),
            "date": truncate(val("DateTimeOriginal"), 20), "duration": ii.get("duration"),
            "description": truncate(val("ImageDescription"), 160),
        })
    return out


def _openverse(query, kind, limit):
    if kind == "video":
        return []
    data = http_json("https://api.openverse.org/v1/images/", params={"q": query, "page_size": limit})
    out = []
    for r in data.get("results") or []:
        lic = (r.get("license") or "").upper()
        ver = r.get("license_version") or ""
        out.append({
            "source": f"openverse/{r.get('source') or r.get('provider')}", "title": r.get("title"),
            "page_url": r.get("foreign_landing_url"), "download_url": r.get("url"),
            "thumb_url": r.get("thumbnail") or r.get("url"),
            "license": f"CC {lic} {ver}".strip() if lic not in ("PDM", "CC0") else lic,
            "author": r.get("creator"), "width": r.get("width"), "height": r.get("height"),
        })
    return out


def _nasa(query, kind, limit):
    data = http_json("https://images-api.nasa.gov/search",
                     params={"q": query, "media_type": "video" if kind == "video" else "image",
                             "page_size": limit})
    out = []
    for it in ((data.get("collection") or {}).get("items") or [])[:limit]:
        d = (it.get("data") or [{}])[0]
        links = it.get("links") or []
        thumb = links[0].get("href") if links else None
        nid = d.get("nasa_id")
        mt = d.get("media_type", "image")
        if mt == "video":
            dl = f"https://images-assets.nasa.gov/video/{nid}/{nid}~orig.mp4"
        else:
            dl = thumb.replace("~thumb", "~orig") if thumb else None
        out.append({
            "source": "nasa", "title": d.get("title"), "page_url": f"https://images.nasa.gov/details/{nid}",
            "download_url": dl, "thumb_url": thumb,
            "license": "NASA media (generally public domain; check page for third-party credits)",
            "author": d.get("center") or d.get("photographer") or "NASA",
            "date": (d.get("date_created") or "")[:10], "description": truncate(d.get("description"), 160),
        })
    return out


def _loc(query, kind, limit):
    if kind == "video":
        endpoint = "https://www.loc.gov/film-and-videos/"
    else:
        endpoint = "https://www.loc.gov/photos/"
    data = http_json(endpoint, params={"q": query, "fo": "json", "c": limit}, timeout=60)
    out = []
    for r in (data.get("results") or [])[:limit]:
        imgs = r.get("image_url") or []
        thumb = imgs[0] if imgs else None
        big = imgs[-1] if imgs else None
        rights = r.get("rights") or r.get("rights_advisory") or "check item page (often no known restrictions)"
        if isinstance(rights, list):
            rights = "; ".join(rights)
        out.append({
            "source": "loc", "title": r.get("title"), "page_url": r.get("url") or r.get("id"),
            "download_url": big if kind != "video" else None, "thumb_url": thumb,
            "license": truncate(str(rights), 120), "author": ", ".join(r.get("contributor") or [])[:80],
            "date": str(r.get("date") or "")[:10],
        })
    return out


def _archive(query, kind, limit):
    mt = "movies" if kind == "video" else "image"
    data = http_json("https://archive.org/advancedsearch.php?" + "&".join([
        "q=" + urllib.parse.quote(f"({query}) AND mediatype:({mt})"), "fl[]=identifier", "fl[]=title",
        "fl[]=year", "fl[]=licenseurl", "fl[]=creator", f"rows={int(limit)}", "output=json"]))
    out = []
    for d in (data.get("response") or {}).get("docs") or []:
        ident = d.get("identifier")
        creator = d.get("creator")
        if isinstance(creator, list):
            creator = ", ".join(creator)
        out.append({
            "source": "archive.org", "title": d.get("title"),
            "page_url": f"https://archive.org/details/{ident}",
            # films are long: grab a segment with `ra clip <page_url> --start --end`
            "download_url": None,
            "thumb_url": f"https://archive.org/services/img/{ident}",
            "license": d.get("licenseurl") or "no licence stated - verify on item page before use",
            "author": truncate(creator or "", 80), "date": str(d.get("year") or ""),
        })
    return out


def _pexels(query, kind, limit):
    key = config.get("pexels_api_key")
    if not key:
        return []
    hdr = {"Authorization": key}
    if kind == "video":
        data = http_json("https://api.pexels.com/videos/search", headers=hdr,
                         params={"query": query, "per_page": limit})
        out = []
        for v in data.get("videos") or []:
            files = [f for f in v.get("video_files") or [] if (f.get("height") or 0) <= 1080]
            files.sort(key=lambda f: f.get("height") or 0, reverse=True)
            out.append({
                "source": "pexels", "title": truncate(v.get("url", "").rstrip("/").split("/")[-1], 80),
                "page_url": v.get("url"), "download_url": files[0]["link"] if files else None,
                "thumb_url": v.get("image"), "license": "Pexels License (free, no attribution required)",
                "author": (v.get("user") or {}).get("name"), "width": v.get("width"),
                "height": v.get("height"), "duration": v.get("duration"),
            })
        return out
    data = http_json("https://api.pexels.com/v1/search", headers=hdr, params={"query": query, "per_page": limit})
    return [{
        "source": "pexels", "title": p.get("alt") or "", "page_url": p.get("url"),
        "download_url": (p.get("src") or {}).get("original"), "thumb_url": (p.get("src") or {}).get("medium"),
        "license": "Pexels License (free, no attribution required)", "author": p.get("photographer"),
        "width": p.get("width"), "height": p.get("height"),
    } for p in data.get("photos") or []]


def _pixabay(query, kind, limit):
    key = config.get("pixabay_api_key")
    if not key:
        return []
    limit = max(3, min(200, limit))
    if kind == "video":
        data = http_json("https://pixabay.com/api/videos/", params={"key": key, "q": query, "per_page": limit})
        out = []
        for h in data.get("hits") or []:
            vids = h.get("videos") or {}
            best = vids.get("large") if (vids.get("large") or {}).get("url") else vids.get("medium") or {}
            out.append({
                "source": "pixabay", "title": h.get("tags"), "page_url": h.get("pageURL"),
                "download_url": best.get("url"), "thumb_url": best.get("thumbnail") or (vids.get("tiny") or {}).get("thumbnail"),
                "license": "Pixabay Content License", "author": h.get("user"),
                "width": best.get("width"), "height": best.get("height"), "duration": h.get("duration"),
            })
        return out
    data = http_json("https://pixabay.com/api/", params={"key": key, "q": query, "per_page": limit})
    return [{
        "source": "pixabay", "title": h.get("tags"), "page_url": h.get("pageURL"),
        "download_url": h.get("largeImageURL"), "thumb_url": h.get("webformatURL"),
        "license": "Pixabay Content License", "author": h.get("user"),
        "width": h.get("imageWidth"), "height": h.get("imageHeight"),
    } for h in data.get("hits") or []]


SOURCES = {
    "commons": _commons, "openverse": _openverse, "nasa": _nasa, "loc": _loc,
    "archive": _archive, "pexels": _pexels, "pixabay": _pixabay,
}

DEFAULT_SOURCES = {
    "image": ["commons", "openverse", "loc", "nasa", "pexels", "pixabay"],
    "video": ["pexels", "pixabay", "commons", "archive", "nasa"],
}


def _cache_path():
    d = config.get("staging_dir")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "last_search.json")


def search(query, kind="image", sources=None, limit=6):
    sources = sources or DEFAULT_SOURCES[kind]
    for name in sources:
        if name not in SOURCES:
            raise RAError(f"unknown source '{name}'. Known: {', '.join(SOURCES)}")

    def one(name):
        try:
            return SOURCES[name](query, kind, limit), None
        except RAError as e:
            return [], f"{name}: {e}"
        except Exception as e:  # one broken source must not kill the search
            return [], f"{name}: unexpected response ({type(e).__name__}: {e})"

    results, errors = [], []
    with cf.ThreadPoolExecutor(max_workers=len(sources)) as ex:
        for res, err in ex.map(one, sources):  # keeps source order
            results.extend(res)
            if err:
                errors.append(err)
    for i, r in enumerate(results, 1):
        r["rid"] = f"R{i}"
        r["kind"] = kind
        r["query"] = query
    with open(_cache_path(), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False)
    for e in errors:
        warn(e)
    return results


def print_results(results):
    for r in results:
        size = f"{r['width']}x{r['height']}" if r.get("width") else ""
        dur = f"{r['duration']:.0f}s" if r.get("duration") else ""
        meta = " ".join(x for x in (size, dur, r.get("date") or "") if x)
        print(f"{r['rid']} | {r['source']} | {truncate(r.get('title') or '', 70)} | {meta}")
        print(f"     licence: {truncate(r.get('license') or '?', 90)} | by: {truncate(r.get('author') or '?', 40)}")
        print(f"     page: {r.get('page_url')}")
        if not r.get("download_url"):
            print("     (no direct file: open page, or `ra clip <page> --start --end` for films)")


def get_result(rid):
    path = _cache_path()
    if not os.path.exists(path):
        raise RAError("no cached search results; run `ra media-search` first")
    with open(path, encoding="utf-8") as f:
        results = json.load(f)
    for r in results:
        if r["rid"].lower() == rid.lower():
            return r
    raise RAError(f"result {rid} not in last search ({len(results)} results)")
