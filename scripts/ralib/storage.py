"""Storage backend: Google Drive through rclone, or local folder fallback.

Design goal: media never accumulates on this machine.
  * URL sources (images, PDFs, data, stock files) -> `rclone copyurl` streams straight to Drive.
  * Local files (clips, screenshots) -> `rclone moveto` uploads, then deletes the local copy.
  * Text files (brief/notes/logs) stay local and are mirrored with `rclone copy`.
"""
import os
import shutil

from . import config
from .util import RAError, run, http_download, warn

TEXT_INCLUDES = ["*.md", "*.csv", "*.txt", "*.json"]


def remote():
    r = (config.get("drive_remote") or "").strip()
    return r or None


def is_remote():
    return remote() is not None


def _rclone():
    return config.get("rclone_bin") or "rclone"


def rjoin(*parts):
    """Join rclone path pieces: 'gdrive:' + 'a/b' -> 'gdrive:a/b'; 'gdrive:X' + 'a' -> 'gdrive:X/a'."""
    base = parts[0]
    for p in parts[1:]:
        p = str(p).strip("/")
        if not p:
            continue
        if base.endswith(":") or base.endswith("/"):
            base = base + p
        else:
            base = base + "/" + p
    return base


def local_assets_root():
    return config.get("local_root")


def dest_display(rel):
    r = remote()
    return rjoin(r, rel) if r else os.path.join(local_assets_root(), rel)


def mkdirs(rel_dirs):
    r = remote()
    for rel in rel_dirs:
        if r:
            run([_rclone(), "mkdir", rjoin(r, rel)], timeout=120)
        else:
            os.makedirs(os.path.join(local_assets_root(), rel), exist_ok=True)


def put_file(local_path, rel, move=True):
    """Upload a local file to <remote>/<rel>; deletes local copy when move=True."""
    r = remote()
    if r:
        op = "moveto" if move else "copyto"
        run([_rclone(), op, local_path, rjoin(r, rel)], timeout=3600)
    else:
        dest = os.path.join(local_assets_root(), rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        if os.path.abspath(local_path) != os.path.abspath(dest):
            (shutil.move if move else shutil.copy2)(local_path, dest)
    return dest_display(rel)


def put_url(url, rel, staging_dir):
    """Stream a URL to <remote>/<rel> without keeping it locally."""
    r = remote()
    if r:
        try:
            run([_rclone(), "copyurl", url, rjoin(r, rel)], timeout=3600)
            return dest_display(rel)
        except RAError as e:
            warn(f"rclone copyurl failed ({str(e).splitlines()[0]}); retrying via temporary download")
    tmp = os.path.join(staging_dir, "dl_" + os.path.basename(rel))
    http_download(url, tmp)
    return put_file(tmp, rel, move=True)


def sync_text(local_dir, rel_dir):
    """Mirror small text files of a project to Drive (no-op in local mode)."""
    r = remote()
    if not r:
        return None
    cmd = [_rclone(), "copy", local_dir, rjoin(r, rel_dir)]
    for inc in TEXT_INCLUDES:
        cmd += ["--include", inc]
    run(cmd, timeout=600)
    return rjoin(r, rel_dir)


def push_one(local_path, rel):
    r = remote()
    if not r:
        return None
    run([_rclone(), "copyto", local_path, rjoin(r, rel)], timeout=600)
    return rjoin(r, rel)


def check():
    """Return (ok, message)."""
    r = remote()
    if not r:
        return True, f"local mode (no drive_remote set) -> files go to {local_assets_root()}"
    name = r.split(":", 1)[0] + ":"
    try:
        out = run([_rclone(), "listremotes"], timeout=30).stdout.split()
    except RAError as e:
        return False, str(e)
    if name not in out:
        return False, f"rclone remote '{name}' not configured (have: {', '.join(out) or 'none'})"
    try:
        run([_rclone(), "lsf", name, "--max-depth", "1", "--dirs-only"], timeout=60)
    except RAError as e:
        return False, f"cannot reach {name}: {str(e).splitlines()[-1]}"
    return True, f"Drive OK -> {r}"
