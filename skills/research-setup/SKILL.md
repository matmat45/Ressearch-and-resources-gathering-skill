---
name: research-setup
description: Install and configure the research and assets toolkit (`ra` with yt-dlp, ffmpeg, rclone, headless Chromium) and connect Google Drive through rclone on a headless or cloud machine. Use on first use, when `ra` is missing, when `ra doctor` reports problems, or when the user wants to change where research and assets are saved or add stock API keys.
---

# Research toolkit setup

## 1. Install
1. Run `bash scripts/install.sh` from this skill's directory. It installs yt-dlp (with the Deno runtime YouTube needs), Playwright Chromium and Pillow in a private Python environment, installs ffmpeg and rclone if missing, and creates `~/.local/bin/ra`.
2. If it warns that `~/.local/bin` is not on PATH, tell the user the line to add to `~/.bashrc`, and use the full path `~/.local/bin/ra` meanwhile (your shell may not reload `~/.bashrc`).
3. Run `ra doctor`.

After a plugin update, the same steps apply: re-running `install.sh` is safe. It upgrades packages in place and keeps the config, projects and Drive connection, which live outside the plugin folder.

## 2. Connect Google Drive (rclone, headless)
The authorisation needs the user's browser once, so walk them through it. Don't run interactive `rclone config` yourself, because it waits for keyboard input.
1. Ask the user to run `rclone config` in their terminal on this machine: new remote `n`, name `gdrive`, storage `drive`, client_id and secret blank, scope `1` (full access), service account blank, no advanced config.
2. At "Use web browser to automatically authenticate?" they answer `n`. rclone shows a command `rclone authorize "drive" "…"`.
3. They run that command on their own computer (which needs rclone installed: rclone.org/downloads), sign in, and paste the token back. Then `n` for Shared Drive and confirm.
4. Set the destination folder: `ra config set drive_remote "gdrive:YouTube Research"` (or the folder they prefer).
5. Run `ra doctor` and confirm `OK storage  Drive OK -> …`.
If they'd rather not connect Drive yet, local mode works: files stay under `local_root`.

## 3. Optional settings
Show `ra config show` and offer:
- Stock footage and photo keys (free): `ra config set pexels_api_key <key>`, `ra config set pixabay_api_key <key>`. Never echo keys back in chat.
- Default depth: `ra config set default_depth quick|standard|deep`.
- Checkpoint: `ra config set checkpoint brief|none|section` (brief = approve the brief before deep research, the default).
- Research languages pool: `ra config set languages '["darija","fusha","fr","en"]'` (add es, amazigh… if useful). The agent picks per topic from this pool.
- Notes language: `ra config set notes_language auto` (or darija / fr / en …). Quotes always stay in their original language.
- Transcripts use each video's own language automatically (`sub_langs auto`).
- If YouTube ever asks to sign in: export cookies to a file and run `ra config set ytdlp_extra_args '["--cookies","/path/cookies.txt"]'`.

Full reference: `ra guide setup`.
