# Setup: install tools, connect Google Drive, configure

## 1. Install the toolkit (once per machine)
Run the plugin's `install.sh` (each skill also has `scripts/install.sh`, which calls it):
- Creates a Python environment in `~/.local/share/research-assets/venv` with yt-dlp (plus the Deno JS runtime it needs for YouTube), Playwright (headless Chromium) and Pillow.
- Installs ffmpeg and rclone if missing (uses sudo/apt when available).
- Puts the `ra` command in `~/.local/bin`. If that folder isn't on PATH, the script prints the line to add.
Then run `ra doctor`.

## 2. Connect Google Drive with rclone (headless machine)
On the cloud VM:
1. `rclone config`, then: `n` (new remote), name `gdrive`, storage `drive`. Leave client_id and secret empty (or use your own for better rate limits), scope `1` (full access; needed so the files it creates can be listed again), leave root_folder_id and service_account_file empty, skip advanced config.
2. When asked **"Use web browser to automatically authenticate?"**, answer **n**. rclone prints a command like `rclone authorize "drive" "eyJ…"`.
3. On **your own computer** (anything with a browser and rclone installed), run that exact command and sign in with Google. It prints a token.
4. Paste the token back into the VM prompt. Answer `n` to "configure as Shared Drive", then confirm.
5. Point the toolkit at a folder: `ra config set drive_remote "gdrive:YouTube Research"`
6. Check: `ra doctor` should show `OK storage  Drive OK -> gdrive:YouTube Research`.

Without a `drive_remote`, the toolkit runs in local mode and files stay in `local_root`.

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
