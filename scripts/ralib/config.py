"""Configuration and small persistent state (current project)."""
import json
import os

CONFIG_DIR = os.path.expanduser(os.environ.get("RA_CONFIG_DIR", "~/.config/research-assets"))
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")
STATE_PATH = os.path.join(CONFIG_DIR, "state.json")

DEFAULTS = {
    # rclone destination for everything, e.g. "gdrive:YouTube Research".
    # Empty = local mode (assets stay on this machine under local_root).
    "drive_remote": "",
    # Text files (brief, notes, logs, transcripts) live here AND are synced to Drive.
    "local_root": "~/research-projects",
    # Temporary downloads (clips under review). Emptied as assets are saved/discarded.
    "staging_dir": "~/.cache/research-assets/staging",
    "cache_dir": "~/.cache/research-assets/cache",
    "rclone_bin": "rclone",
    # Largest single file allowed into staging (stock b-roll, PDFs, datasets)
    "max_stage_mb": 500,
    # Clip rules
    "max_clip_seconds": 90,
    "video_max_height": 1080,
    # Contact sheets (cheap visual verification)
    "sheet_every_seconds": 2,
    "sheet_max_frames": 24,
    "sheet_columns": 4,
    # Workflow defaults
    "default_depth": "standard",   # quick | standard | deep
    "checkpoint": "brief",         # brief | none | section
    "sub_langs": "en",
    "screenshot_scale": 2,
    # Optional stock APIs (free keys). Env vars PEXELS_API_KEY / PIXABAY_API_KEY also work.
    "pexels_api_key": "",
    "pixabay_api_key": "",
    # Extra yt-dlp args, e.g. ["--cookies", "/home/me/cookies.txt"]
    "ytdlp_extra_args": [],
}

ENV_OVERRIDES = {
    "drive_remote": "RA_DRIVE_REMOTE",
    "local_root": "RA_LOCAL_ROOT",
    "pexels_api_key": "PEXELS_API_KEY",
    "pixabay_api_key": "PIXABAY_API_KEY",
}

SECRET_KEYS = {"pexels_api_key", "pixabay_api_key"}
PATH_KEYS = {"local_root", "staging_dir", "cache_dir"}


def _read_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}
    except json.JSONDecodeError as e:
        raise SystemExit(f"ERROR: {path} is not valid JSON: {e}")


def _write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def load():
    cfg = dict(DEFAULTS)
    cfg.update(_read_json(CONFIG_PATH))
    for key, env in ENV_OVERRIDES.items():
        if os.environ.get(env):
            cfg[key] = os.environ[env]
    return cfg


def get(key):
    val = load().get(key)
    if key in PATH_KEYS and isinstance(val, str):
        val = os.path.expanduser(val)
    return val


def set_value(key, raw):
    if key not in DEFAULTS:
        raise SystemExit(f"ERROR: unknown config key '{key}'. Known: {', '.join(sorted(DEFAULTS))}")
    default = DEFAULTS[key]
    if isinstance(default, bool):
        val = raw.lower() in ("1", "true", "yes", "on")
    elif isinstance(default, int):
        val = int(raw)
    elif isinstance(default, list):
        val = json.loads(raw) if raw.strip().startswith("[") else raw.split()
    else:
        val = raw
    data = _read_json(CONFIG_PATH)
    data[key] = val
    _write_json(CONFIG_PATH, data)
    return val


def ensure_file():
    """Create config.json with defaults if missing. Returns True if created."""
    if os.path.exists(CONFIG_PATH):
        return False
    _write_json(CONFIG_PATH, DEFAULTS)
    return True


def shown():
    cfg = load()
    out = {}
    for k, v in cfg.items():
        if k in SECRET_KEYS:
            out[k] = "(set)" if v else "(not set)"
        else:
            out[k] = v
    return out


def state():
    return _read_json(STATE_PATH)


def set_state(**kw):
    data = _read_json(STATE_PATH)
    data.update(kw)
    _write_json(STATE_PATH, data)
