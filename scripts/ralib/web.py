"""Web evidence: page screenshots (Playwright) and Wayback Machine archive/find."""
import re
import urllib.parse

from . import config
from .util import RAError, http_json, http_request, slugify, BROWSER_UA

CONSENT_SELECTORS = [
    "#onetrust-consent-sdk", "#onetrust-banner-sdk", "#CybotCookiebotDialog", ".fc-consent-root",
    "[id^='sp_message_container']", ".qc-cmp2-container", "#didomi-host", ".truste_overlay",
    "#truste-consent-track", "#usercentrics-root", ".cmp-container", "#cookie-banner",
    ".cookie-banner", "#gdpr-consent-tool-wrapper", ".tp-modal", ".tp-backdrop",
]


def screenshot(url, out_path, full=False, selector=None, scale=None, width=1920, height=1080,
               wait_ms=2500, hide=None, dark=False, locale=None):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        raise RAError("Playwright not installed (run install.sh)")
    scale = float(scale or config.get("screenshot_scale") or 2)
    hide_css = ", ".join(CONSENT_SELECTORS + list(hide or []))
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=scale,
                                      user_agent=BROWSER_UA, color_scheme="dark" if dark else "light",
                                      locale=locale or config.get("screenshot_locale") or "en-US")
            page = ctx.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except Exception:
                pass
            page.wait_for_timeout(wait_ms)
            page.add_style_tag(content=f"{hide_css} {{ display: none !important; }} "
                                       "html, body { overflow: visible !important; }")
            title = page.title()
            final_url = page.url
            if selector:
                el = page.locator(selector).first
                el.scroll_into_view_if_needed(timeout=10000)
                el.screenshot(path=out_path, timeout=30000)
            else:
                page.screenshot(path=out_path, full_page=full, timeout=60000)
        finally:
            browser.close()
    return {"path": out_path, "title": title, "final_url": final_url, "scale": scale}


SOCIAL_PATTERNS = [
    # (platform, regex, embed builder)
    ("x", re.compile(r"(?:twitter|x)\.com/[^/?#]+/status(?:es)?/(\d+)", re.I),
     lambda m, u, dark: f"https://platform.twitter.com/embed/Tweet.html?id={m.group(1)}"
                        f"&theme={'dark' if dark else 'light'}&dnt=true"),
    ("instagram", re.compile(r"instagram\.com/(?:[^/]+/)?(p|reel|tv)/([A-Za-z0-9_-]+)", re.I),
     lambda m, u, dark: f"https://www.instagram.com/{m.group(1)}/{m.group(2)}/embed/captioned/"),
    ("tiktok", re.compile(r"tiktok\.com/@[^/]+/video/(\d+)", re.I),
     lambda m, u, dark: f"https://www.tiktok.com/embed/v2/{m.group(1)}"),
    ("facebook-video", re.compile(r"facebook\.com/.+/videos/|facebook\.com/watch|fb\.watch/", re.I),
     lambda m, u, dark: "https://www.facebook.com/plugins/video.php?show_text=true&width=560&href="
                        + urllib.parse.quote(u, safe="")),
    ("facebook", re.compile(r"facebook\.com/(?:.+/(?:posts|photos)/|permalink\.php|photo\.php|story\.php|share/)", re.I),
     lambda m, u, dark: "https://www.facebook.com/plugins/post.php?show_text=true&width=500&href="
                        + urllib.parse.quote(u, safe="")),
    ("reddit", re.compile(r"(?:www\.|old\.)?reddit\.com(/r/[^/]+/comments/[^?#]+)", re.I),
     lambda m, u, dark: f"https://embed.reddit.com{m.group(1)}?embed=true"
                        f"&theme={'dark' if dark else 'light'}&showmedia=true"),
]


def social_embed(url, dark=False):
    """Public embed page for a social post (renders without a login wall), or None."""
    for platform, rx, build in SOCIAL_PATTERNS:
        m = rx.search(url)
        if m:
            return platform, build(m, url, dark)
    return None


def default_shot_name(url):
    u = urllib.parse.urlparse(url)
    return slugify(u.netloc.replace("www.", "") + "-" + u.path, 60)


def wayback_save(url, timeout=120):
    """Ask the Wayback Machine to archive a page now. Returns snapshot URL."""
    save = "https://web.archive.org/save/" + url
    try:
        with http_request(save, headers={"User-Agent": BROWSER_UA}, timeout=timeout, retries=1) as r:
            loc = r.headers.get("Content-Location") or ""
            final = r.geturl()
    except RAError as e:
        raise RAError(f"Wayback save failed ({e}). The page may block archiving; "
                      "try `ra archive find` for an existing snapshot.")
    if loc.startswith("/web/"):
        return "https://web.archive.org" + loc
    if "/web/" in final:
        return final
    m = re.search(r"/web/(\d{14})/", final)
    if m:
        return final
    found = wayback_find(url)
    if found:
        return found[0]["url"]
    raise RAError("Wayback accepted the request but returned no snapshot URL yet; retry later")


def wayback_find(url, date=None, limit=12):
    """Snapshots of a URL. date (YYYY, YYYYMM or YYYYMMDD) -> closest first; else one per month."""
    if date:
        data = http_json("https://archive.org/wayback/available", params={"url": url, "timestamp": date})
        snap = (data.get("archived_snapshots") or {}).get("closest")
        if not snap:
            return []
        return [{"timestamp": snap.get("timestamp"), "url": snap.get("url"), "status": snap.get("status")}]
    rows = http_json("https://web.archive.org/cdx/search/cdx", params={
        "url": url, "output": "json", "fl": "timestamp,original,statuscode",
        "filter": "statuscode:200", "collapse": "timestamp:6", "limit": str(limit * 20),
    }, timeout=60)
    out = []
    for ts, orig, status in rows[1:]:
        out.append({"timestamp": ts, "url": f"https://web.archive.org/web/{ts}/{orig}", "status": status})
    if len(out) > limit:  # spread across the history
        step = len(out) / limit
        out = [out[int(i * step)] for i in range(limit - 1)] + [out[-1]]
    return out
