# Setup: install tools, connect Google Drive, configure

## 1. Install the toolkit (once per machine)
Run the plugin's `install.sh` (each skill also has `scripts/install.sh`, which calls it):
- Creates a Python environment in `~/.local/share/research-assets/venv` with yt-dlp (plus the Deno JS runtime it needs for YouTube), Playwright (headless Chromium) and Pillow.
- Installs ffmpeg and rclone if missing (uses sudo/apt when available).
- Puts the `ra` command in `~/.local/bin`. If that folder isn't on PATH, the script prints the line to add.
Then run `ra doctor`.

## 2. Connect Google Drive (just a link)
Nothing needs installing on your own computer.
1. The agent (or you) runs `ra drive-connect start`. It prints a Google sign-in link.
2. Open the link in your browser, choose your account and approve. If Google warns the app is unverified, use Advanced → continue.
3. Your browser then shows **"This site can't be reached"**. That's expected: the sign-in finishes on the VM, not on your computer. Copy the **whole address** from the address bar (it starts with `http://127.0.0.1:53682/` and contains `code=`) and paste it back to the agent.
4. The agent runs `ra drive-connect finish "<address>"`. The connection is saved and everything goes to the `YouTube Research` folder in your Drive.
5. Check: `ra doctor` shows `OK storage  Drive OK -> gdrive:YouTube Research`.

**Privacy:** by default the tool asks Google only for access to **files it creates itself**. It can't see the rest of your Drive. Use `--full-access` if you want otherwise.

Codes are single-use and expire within minutes. If anything fails, run `ra drive-connect start` again for a fresh link. Without a Drive connection, the toolkit runs in local mode and files stay in `local_root`.

## 3. Optional settings (`ra config show`)
- `pexels_api_key`, `pixabay_api_key`: free keys from pexels.com/api and pixabay.com/api/docs that unlock stock photos and b-roll. Set them with `ra config set pexels_api_key <key>` or as environment variables.
- `default_depth`: quick | standard | deep.
- `checkpoint`: brief (stop after the brief for approval, the default) | none (fully autonomous) | section (stop after each sub-question).
- `max_clip_seconds` (90), `video_max_height` (1080), `sheet_every_seconds` (2).
- `local_root` (`~/research-projects`): where brief, notes and logs live locally.
- `ytdlp_extra_args`: e.g. `["--cookies", "/path/cookies.txt"]` if YouTube ever asks you to sign in.
- `languages`: the language pool the researcher chooses from per topic (default `["darija","fusha","fr","en"]`). Set it with `ra config set languages '["darija","fusha","fr","en","es"]'`.
- `notes_language`: the language of the brief, notes and shot list (`auto` = the language you write to the agent in). Quotes always stay in their original language.
- `sub_langs`: transcript track (`auto` = the video's own language).
- `screenshot_locale`: the browser language for screenshots (`en-US`; use `fr-MA` / `ar-MA` for sites that switch language).

## 4. Keep it working
- `ra update` upgrades yt-dlp. Run it when YouTube downloads start failing.
- `ra staging` shows temporary files and `ra staging --clean` empties them.
