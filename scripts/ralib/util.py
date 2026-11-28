"""Shared helpers: errors, timecodes, slugs, HTTP, subprocess."""
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

from . import __version__

USER_AGENT = f"research-assets/{__version__} (video research helper; python-urllib)"
BROWSER_UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/131.0 Safari/537.36")


class RAError(Exception):
    pass


def die(msg, code=1):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(code)


def warn(msg):
    print(f"WARNING: {msg}", file=sys.stderr)


# ---------- timecodes ----------

_TC_RE = re.compile(r"^(?:(\d+):)?(\d{1,2}):(\d{1,2}(?:\.\d+)?)$")
_HMS_RE = re.compile(r"^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+(?:\.\d+)?)s)?$")


def parse_tc(value):
    """'12:34' | '1:02:03' | '754' | '754.5' | '12m34s' -> seconds (float)."""
    if value is None:
        return None
    s = str(value).strip()
    if re.fullmatch(r"\d+(?:\.\d+)?", s):
        return float(s)
    m = _TC_RE.match(s)
    if m:
        h, mi, se = m.groups()
        return int(h or 0) * 3600 + int(mi) * 60 + float(se)
    m = _HMS_RE.match(s)
    if m and any(m.groups()):
        h, mi, se = m.groups()
        return int(h or 0) * 3600 + int(mi or 0) * 60 + float(se or 0)
    raise RAError(f"cannot parse timecode '{value}' (use MM:SS, H:MM:SS or seconds)")


def fmt_tc(seconds):
    seconds = max(0, int(round(float(seconds))))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def fmt_tc_file(seconds):
    """Timecode safe for filenames: 12m34s / 1h02m03s."""
    seconds = max(0, int(round(float(seconds))))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return f"{h}h{m:02d}m{s:02d}s" if h else f"{m:02d}m{s:02d}s"


def fmt_duration(seconds):
    if seconds in (None, ""):
        return "?"
    return fmt_tc(seconds)


def fmt_count(n):
    if n in (None, ""):
        return "?"
    n = float(n)
    for unit, div in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if n >= div:
            return f"{n / div:.1f}{unit}"
    return str(int(n))


# ---------- strings ----------

def slugify(text, maxlen=40):
    text = (text or "").lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    text = text[:maxlen].strip("-")
    return text or "x"


def clean_html(text):
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", "", str(text))
    text = text.replace("&amp;", "&").replace("&quot;", '"').replace("&#039;", "'") \
        .replace("&lt;", "<").replace("&gt;", ">").replace("&nbsp;", " ")
    return re.sub(r"\s+", " ", text).strip()


def truncate(text, n):
    text = text or ""
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


# ---------- HTTP ----------

def http_request(url, headers=None, timeout=30, method="GET", retries=2):
    hdrs = {"User-Agent": USER_AGENT}
    hdrs.update(headers or {})
    last = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, headers=hdrs, method=method)
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            raise RAError(f"HTTP {e.code} for {url}") from e
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last = e
            if attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            raise RAError(f"network error for {url}: {e}") from e
    raise RAError(f"request failed for {url}: {last}")


def http_json(url, headers=None, timeout=30, params=None, retries=1):
    if params:
        sep = "&" if "?" in url else "?"
        url = url + sep + urllib.parse.urlencode(params)
    for attempt in range(retries + 1):
        try:
            with http_request(url, headers=headers, timeout=timeout) as r:
                body = r.read()
            return json.loads(body.decode("utf-8", "replace"))
        except (TimeoutError, OSError, ValueError, http.client.HTTPException) as e:
            if attempt < retries:
                time.sleep(2)
                continue
            if isinstance(e, ValueError):
                raise RAError(f"invalid JSON from {url.split('?')[0]}") from e
            raise RAError(f"read failed for {url.split('?')[0]}: {e}") from e


def http_download(url, dest, headers=None, timeout=120, max_bytes=None):
    """Download to dest. Aborts (and deletes the partial file) above max_bytes."""
    hdrs = {"User-Agent": BROWSER_UA}
    hdrs.update(headers or {})
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    part = dest + ".part"
    try:
        with http_request(url, headers=hdrs, timeout=timeout) as r, open(part, "wb") as f:
            ctype = r.headers.get("Content-Type", "")
            length = r.headers.get("Content-Length")
            if max_bytes and length and length.isdigit() and int(length) > max_bytes:
                raise RAError(f"file is {human_size(int(length))}, over the {human_size(max_bytes)} "
                              "staging limit (config max_stage_mb)")
            got = 0
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                got += len(chunk)
                if max_bytes and got > max_bytes:
                    raise RAError(f"download exceeded the {human_size(max_bytes)} staging limit "
                                  "(config max_stage_mb)")
                f.write(chunk)
    except (TimeoutError, OSError, http.client.HTTPException) as e:
        if os.path.exists(part):
            os.remove(part)
        raise RAError(f"download failed: {e}") from e
    except RAError:
        if os.path.exists(part):
            os.remove(part)
        raise
    os.replace(part, dest)
    return ctype


def head_content_type(url):
    return probe_url(url)[1]


def probe_url(url):
    """(status, content_type, final_url) without downloading the body.

    Tries HEAD, falls back to a 1-byte ranged GET (some servers reject HEAD).
    status is None when the server could not be reached at all.
    """
    for method, extra in (("HEAD", {}), ("GET", {"Range": "bytes=0-0"})):
        hdrs = {"User-Agent": BROWSER_UA}
        hdrs.update(extra)
        req = urllib.request.Request(url, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.status, r.headers.get("Content-Type", "") or "", r.geturl()
        except urllib.error.HTTPError as e:
            if method == "HEAD" and e.code in (403, 405, 501):
                continue
            return e.code, e.headers.get("Content-Type", "") if e.headers else "", url
        except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException):
            if method == "HEAD":
                continue
            return None, "", url
    return None, "", url


# ---------- subprocess ----------

def which(name):
    return shutil.which(name)


def run(cmd, timeout=None, check=True, capture=True, env=None):
    try:
        p = subprocess.run(cmd, capture_output=capture, text=True, timeout=timeout, env=env)
    except FileNotFoundError:
        raise RAError(f"command not found: {cmd[0]} (run install.sh / `ra doctor`)")
    except subprocess.TimeoutExpired:
        raise RAError(f"command timed out after {timeout}s: {' '.join(cmd[:3])} …")
    if check and p.returncode != 0:
        err = (p.stderr or p.stdout or "").strip().splitlines()
        tail = "\n".join(err[-8:])
        raise RAError(f"{os.path.basename(cmd[0])} failed (exit {p.returncode}):\n{tail}")
    return p


def human_size(n):
    n = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f}{unit}" if unit != "B" else f"{int(n)}B"
        n /= 1024
    return f"{n:.1f}GB"


EXT_BY_CTYPE = {
    "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/gif": "gif",
    "image/tiff": "tif", "image/svg+xml": "svg",
    "application/pdf": "pdf", "text/csv": "csv", "application/json": "json",
    "application/vnd.ms-excel": "xls",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
    "video/mp4": "mp4", "video/webm": "webm", "video/quicktime": "mov",
    "audio/mpeg": "mp3", "audio/ogg": "ogg", "audio/wav": "wav", "text/html": "html",
    "text/plain": "txt",
}


# ---------- multilingual matching (Arabic / Darija / French / English) ----------

_FOLD_MAP = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ة": "ه", "ى": "ي", "ؤ": "و", "ئ": "ي", "ـ": "",
    "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4", "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
    "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4", "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9",
    "’": "'", "‘": "'", "«": '"', "»": '"',
})


def fold(text):
    """Search-folding: case, French accents, Arabic hamza/alef/ta-marbuta/ya variants,
    harakat (vowel marks), tatweel, presentation forms and Arabic-Indic digits.
    'L'Économie' ~ "l'economie";  'الدّار البيضاء' ~ 'الدار البيضاء';  'مدرسة' ~ 'مدرسه'."""
    s = unicodedata.normalize("NFKC", text or "").translate(_FOLD_MAP)
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    return s.casefold()


def fold_with_map(text):
    """fold() plus a map from each folded char index to its index in the original text."""
    out, idx = [], []
    for i, ch in enumerate(text or ""):
        for c in fold(ch):
            out.append(c)
            idx.append(i)
    return "".join(out), idx


def find_folded(haystack, needle):
    """(start, end) of needle in haystack using fold(); indices refer to the ORIGINAL haystack."""
    hay, idx = fold_with_map(haystack)
    n = fold(needle)
    pos = hay.find(n) if n else -1
    if pos < 0:
        return None
    return idx[pos], idx[pos + len(n) - 1] + 1


def site_name(url):
    """'https://en.wikipedia.org/x' -> 'wikipedia'; 'www.bbc.co.uk' -> 'bbc'."""
    host = urllib.parse.urlparse(url).netloc.split("@")[-1].split(":")[0].lower()
    labels = [l for l in host.split(".") if l and l != "www"]
    if len(labels) >= 3 and labels[-2] in ("co", "com", "org", "net", "gov", "ac", "edu"):
        return labels[-3]
    return labels[-2] if len(labels) >= 2 else (labels[0] if labels else "")


def ext_from_url(url):
    path = urllib.parse.urlparse(url).path
    base = os.path.basename(path)
    if "." in base:
        ext = base.rsplit(".", 1)[1].lower()
        if 1 <= len(ext) <= 5 and ext.isalnum():
            return "jpg" if ext == "jpeg" else ext
    return None
