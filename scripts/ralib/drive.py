"""Connect Google Drive on a headless machine with nothing but a link.

How it works (no rclone needed on the user's computer):
  1. `start`  runs `rclone authorize drive` here; it listens on 127.0.0.1:53682 *on this machine*.
              We resolve its local link to the real Google sign-in URL and give that to the user.
  2. The user opens the Google link in any browser and approves. Google then redirects the
     browser to http://127.0.0.1:53682/?state=...&code=... which fails to load on their computer
     (rclone isn't running there) - expected. The address bar still holds the one-time code.
  3. `finish <pasted address>` replays that address against the listener here, rclone exchanges
     the code for a token, and we save the remote and point the toolkit at a Drive folder.

Default scope is drive.file: rclone can only see and change files it created itself, not the
rest of the user's Drive.
"""
import base64
import http.client
import json
import os
import re
import signal
import subprocess
import time
import urllib.parse

from . import config
from .util import RAError, run

PORT = 53682
LOCAL_URL_RE = re.compile(r"http://127\.0\.0\.1:%d/auth\?state=[A-Za-z0-9_-]+" % PORT)


def _paths():
    d = config.get("cache_dir")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "drive_connect.json"), os.path.join(d, "drive_connect.log")


def _rclone():
    return config.get("rclone_bin") or "rclone"


def _alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except (OSError, TypeError):
        return False


def _stop(state):
    pid = (state or {}).get("pid")
    if pid and _alive(pid):
        try:
            os.killpg(pid, signal.SIGTERM)
        except OSError:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass


def _cleanup(state=None):
    sp, lp = _paths()
    _stop(state)
    for p in (sp, lp):
        if os.path.exists(p):
            os.remove(p)  # the log can contain the token


def _load_state():
    sp, _ = _paths()
    try:
        with open(sp, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def remote_exists(name):
    out = run([_rclone(), "listremotes"], timeout=30).stdout.split()
    return f"{name}:" in out


def start(remote="gdrive", full_access=False, replace=False):
    if remote_exists(remote) and not replace:
        raise RAError(f"an rclone remote named '{remote}' already exists. Use it with "
                      f"`ra config set drive_remote \"{remote}:YouTube Research\"`, pick another name "
                      "with --remote, or pass --replace to re-authorize it.")
    _cleanup(_load_state())
    sp, lp = _paths()
    scope = "drive" if full_access else "drive.file"
    arg = base64.urlsafe_b64encode(json.dumps({"scope": scope}).encode()).decode().rstrip("=")
    fd = os.open(lp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as log:
        proc = subprocess.Popen([_rclone(), "authorize", "drive", arg, "--auth-no-open-browser"],
                                stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                start_new_session=True)
    local = None
    for _ in range(60):
        time.sleep(0.5)
        with open(lp, encoding="utf-8", errors="replace") as f:
            text = f.read()
        m = LOCAL_URL_RE.search(text)
        if m:
            local = m.group(0)
            break
        if proc.poll() is not None:
            raise RAError("rclone authorize exited early:\n" + text[-800:])
    if not local:
        _cleanup({"pid": proc.pid})
        raise RAError("rclone did not print an authorization link (is port 53682 already in use?)")
    # resolve rclone's local link to the real Google sign-in URL
    q = urllib.parse.urlsplit(local)
    conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
    conn.request("GET", f"{q.path}?{q.query}")
    resp = conn.getresponse()
    google = resp.getheader("Location")
    conn.close()
    if not google or "accounts.google.com" not in google:
        _cleanup({"pid": proc.pid})
        raise RAError(f"unexpected answer from rclone's auth server (HTTP {resp.status})")
    state = {"pid": proc.pid, "state": urllib.parse.parse_qs(q.query)["state"][0], "remote": remote,
             "scope": scope, "replace": replace, "started": time.time()}
    with open(sp, "w", encoding="utf-8") as f:
        json.dump(state, f)
    return google, scope


def _decode_token(blob):
    blob = blob.strip()
    try:
        data = json.loads(blob)
        if isinstance(data, dict) and "access_token" in data:
            return json.dumps(data)
    except json.JSONDecodeError:
        pass
    padded = blob + "=" * (-len(blob) % 4)
    for dec in (base64.urlsafe_b64decode, base64.b64decode):
        try:
            data = json.loads(dec(padded).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            continue
        if isinstance(data, dict):
            tok = data.get("token", data)
            if isinstance(tok, str):
                tok = json.loads(tok)
            if isinstance(tok, dict) and "access_token" in tok:
                return json.dumps(tok)
    raise RAError("could not read the token rclone produced")


def _parse_pasted(pasted, expected_state):
    s = pasted.strip().strip("'\"<> ")
    if "code=" not in s:
        if re.fullmatch(r"[0-9A-Za-z/_\-.]{20,}", s):  # just the code
            return {"state": expected_state, "code": s}
        raise RAError("that doesn't look like the address from the browser. After approving, the "
                      "browser shows an error page whose address starts with http://127.0.0.1:53682/ "
                      "and contains 'code='. Copy that whole address.")
    query = urllib.parse.urlsplit(s).query if "://" in s else s.split("?", 1)[-1]
    params = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
    if params.get("state") and params["state"] != expected_state:
        raise RAError("this address belongs to an older sign-in link. Run `ra drive-connect start` "
                      "again and use the new link.")
    params.setdefault("state", expected_state)
    if "error" in params:
        raise RAError(f"Google returned an error: {params['error']} (was access denied?)")
    return params


def finish(pasted, folder="YouTube Research"):
    st = _load_state()
    if not st:
        raise RAError("no sign-in in progress. Run `ra drive-connect start` first.")
    if not _alive(st["pid"]):
        _cleanup(st)
        raise RAError("the sign-in listener stopped (machine restarted or it timed out). "
                      "Run `ra drive-connect start` again.")
    params = _parse_pasted(pasted, st["state"])
    sp, lp = _paths()
    conn = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30)
    conn.request("GET", "/?" + urllib.parse.urlencode(params))
    conn.getresponse().read()
    conn.close()
    text = ""
    for _ in range(120):
        time.sleep(0.5)
        with open(lp, encoding="utf-8", errors="replace") as f:
            text = f.read()
        if "<---End paste" in text or "Fatal error" in text or not _alive(st["pid"]):
            break
    m = re.search(r"--->\s*(.+?)\s*<---End paste", text, re.S)
    if not m:
        err = re.findall(r"Fatal error: (.*)", text)
        _cleanup(st)
        raise RAError("Google did not accept the code"
                      + (f" ({err[-1].strip()})" if err else "")
                      + ". Codes work once and expire within minutes: run `ra drive-connect start` again.")
    token = _decode_token(m.group(1))
    _cleanup(st)  # stop listener, delete log containing the token
    remote = st["remote"]
    if st.get("replace") and remote_exists(remote):
        run([_rclone(), "config", "delete", remote], timeout=30)
    # writes the remote; rclone may still print a follow-up question, which we answer via params
    run([_rclone(), "config", "create", remote, "drive", f"scope={st['scope']}", f"token={token}",
         "config_refresh_token=false", "config_change_team_drive=false", "--non-interactive"],
        timeout=120, check=False)
    if not remote_exists(remote):
        raise RAError("rclone did not save the remote; run `ra drive-connect start` again")
    run([_rclone(), "lsf", f"{remote}:", "--max-depth", "1"], timeout=120)  # proves the token works
    dest = f"{remote}:{folder}" if folder else f"{remote}:"
    run([_rclone(), "mkdir", dest], timeout=120)
    config.set_value("drive_remote", dest)
    return dest, st["scope"]


def cancel():
    st = _load_state()
    _cleanup(st)
    return bool(st)
