"""Projects: one folder per video, with brief/notes/logs locally and assets on Drive."""
import csv
import datetime as dt
import glob
import json
import os
import re

from . import config, storage
from .util import RAError, slugify

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEMPLATES = os.path.join(PLUGIN_ROOT, "templates")

ASSET_TYPES = {
    # type: (folder, filename tag, default extension)
    "clip": ("clips", "CLIP", "mp4"),
    "screenshot": ("screenshots", "SHOT", "png"),
    "image": ("images", "IMG", "jpg"),
    "document": ("documents", "DOC", "pdf"),
    "data": ("data", "DATA", "csv"),
    "broll": ("broll", "BROLL", "mp4"),
    "audio": ("audio", "AUDIO", "mp3"),
    "map": ("maps", "MAP", "png"),
    "other": ("other", "OTHER", "bin"),
}

LOG_FIELDS = [
    "id", "section", "type", "description", "source_name", "source_url",
    "time_in", "time_out", "archived_url", "license", "author", "accessed",
    "filename", "drive_path", "status", "verified", "check_notes", "notes",
]

TEXT_FILES = {
    "00_brief.md": "brief.md",
    "01_research/research_notes.md": "research_notes.md",
    "01_research/sources.md": "sources.md",
    "shot_list.md": "shot_list.md",
}


def today():
    return dt.date.today().isoformat()


def validate_slug(slug):
    s = slugify(slug, maxlen=60)
    if s != slug:
        raise RAError(f"project name must be lowercase-kebab-case, e.g. '{s}'")
    return s


def local_dir(slug):
    return os.path.join(config.get("local_root"), slug)


def exists(slug):
    return os.path.isfile(os.path.join(local_dir(slug), "project.json"))


def resolve(slug=None):
    slug = slug or os.environ.get("RA_PROJECT") or config.state().get("current")
    if not slug:
        raise RAError("no project given. Use --project <name>, `ra use <name>` or `ra init <name>`")
    if not exists(slug):
        raise RAError(f"project '{slug}' not found in {config.get('local_root')} (see `ra projects`)")
    return slug


def meta(slug):
    with open(os.path.join(local_dir(slug), "project.json"), encoding="utf-8") as f:
        return json.load(f)


def write_meta(slug, data):
    with open(os.path.join(local_dir(slug), "project.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def _render(template_name, values):
    with open(os.path.join(TEMPLATES, template_name), encoding="utf-8") as f:
        text = f.read()
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", str(v))
    return text


def init(slug, title, depth):
    slug = validate_slug(slug)
    base = local_dir(slug)
    if exists(slug):
        raise RAError(f"project '{slug}' already exists at {base} (use `ra use {slug}`)")
    os.makedirs(os.path.join(base, "01_research", "transcripts"), exist_ok=True)
    os.makedirs(os.path.join(base, "02_script"), exist_ok=True)
    values = {"title": title, "slug": slug, "date": today(), "depth": depth}
    for rel, tpl in TEXT_FILES.items():
        path = os.path.join(base, rel)
        with open(path, "w", encoding="utf-8") as f:
            f.write(_render(tpl, values))
    with open(os.path.join(base, "asset_log.csv"), "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(LOG_FIELDS)
    data = {
        "slug": slug, "title": title, "depth": depth, "created": today(),
        "storage": storage.remote() or "local",
        "drive_path": storage.dest_display(slug),
    }
    write_meta(slug, data)
    asset_dirs = sorted({f"{slug}/03_assets/{v[0]}" for v in ASSET_TYPES.values()})
    storage.mkdirs(asset_dirs)
    storage.sync_text(base, slug)
    config.set_state(current=slug)
    return base, data


def list_projects():
    root = config.get("local_root")
    out = []
    for p in sorted(glob.glob(os.path.join(root, "*", "project.json"))):
        try:
            with open(p, encoding="utf-8") as f:
                out.append(json.load(f))
        except (OSError, json.JSONDecodeError):
            continue
    return out


# ---------- asset log ----------

def log_path(slug):
    return os.path.join(local_dir(slug), "asset_log.csv")


def read_log(slug):
    path = log_path(slug)
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_log(slug, rows):
    path = log_path(slug)
    tmp = path + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in LOG_FIELDS})
    os.replace(tmp, path)


def next_id(rows):
    nums = [int(m.group(1)) for r in rows if (m := re.match(r"A(\d+)$", r.get("id", "")))]
    return f"A{(max(nums) + 1) if nums else 1:03d}"


def append_log(slug, row):
    rows = read_log(slug)
    rows.append(row)
    write_log(slug, rows)
    storage.push_one(log_path(slug), f"{slug}/asset_log.csv")


def update_log(slug, asset_id, **changes):
    rows = read_log(slug)
    for r in rows:
        if r["id"] == asset_id:
            r.update({k: v for k, v in changes.items() if v is not None})
            write_log(slug, rows)
            storage.push_one(log_path(slug), f"{slug}/asset_log.csv")
            return r
    raise RAError(f"asset {asset_id} not found in {slug}")


def build_filename(section, atype, source_name, desc, asset_id, ext):
    tag = ASSET_TYPES[atype][1]
    section = (section or "GEN").upper()
    parts = [section, tag]
    if source_name:
        parts.append(slugify(source_name, 20))
    parts.append(slugify(desc, 40))
    parts.append(asset_id)
    return "_".join(parts) + "." + ext.lstrip(".")


def asset_rel(slug, atype, filename):
    return f"{slug}/03_assets/{ASSET_TYPES[atype][0]}/{filename}"


# ---------- scripts ----------

def script_versions(slug):
    d = os.path.join(local_dir(slug), "02_script")
    files = glob.glob(os.path.join(d, "script_v*.md"))

    def ver(p):
        m = re.search(r"script_v(\d+)\.md$", p)
        return int(m.group(1)) if m else 0
    return sorted(files, key=ver)


def add_script(slug, text):
    versions = script_versions(slug)
    if versions:
        with open(versions[-1], encoding="utf-8") as f:
            if f.read().strip() == text.strip():
                return versions[-1], len(versions), None  # unchanged: no new version
    n = len(versions) + 1
    path = os.path.join(local_dir(slug), "02_script", f"script_v{n}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text if text.endswith("\n") else text + "\n")
    storage.push_one(path, f"{slug}/02_script/{os.path.basename(path)}")
    return path, n, (versions[-1] if versions else None)


def sync(slug):
    return storage.sync_text(local_dir(slug), slug)
