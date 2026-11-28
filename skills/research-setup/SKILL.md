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

## 2. Connect Google Drive (just a link, nothing to install on the user's side)
Use `ra drive-connect`. Don't run interactive `rclone config`, and don't ask the user to install rclone on their computer.
1. Run `ra drive-connect start`. It prints a Google sign-in link plus instructions. Give the user **the link and the two instructions exactly**:
   - open the link in their browser, pick the Google account, approve
   - the browser then shows "This site can't be reached" (expected); copy the **whole address** from the address bar (starts with `http://127.0.0.1:53682/`, contains `code=`) and paste it back
2. When they paste it, run `ra drive-connect finish "<pasted address>"` straight away (codes expire within minutes). It saves the connection, creates the `YouTube Research` folder and points the toolkit at it.
3. Run `ra doctor` and confirm `OK storage  Drive OK -> …`.
- If a step fails, the error says what to do (usually `ra drive-connect start` again for a fresh link).
- Access is limited to files this tool creates (Google's `drive.file` scope). Use `--full-access` only if the user explicitly wants rclone to see their whole Drive, and `--folder "<name>"` for a different folder name.
- If a remote named `gdrive` already exists, the command explains the options (reuse it, `--remote <other-name>`, or `--replace`).
- If they'd rather not connect Drive yet, local mode works: files stay under `local_root`.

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
