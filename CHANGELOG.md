# Changelog

After updating, run `ra doctor`. If it reports something missing, run `/research-setup`.

## 0.5.1
- Connect Google Drive with just a link: `ra drive-connect start` gives a Google sign-in link. Approve in your browser, paste back the address the browser ends on, and `ra drive-connect finish` does the rest. No rclone on your computer, no menus.
- Drive access is limited by default to files the tool creates (`drive.file`); `--full-access` is optional.

## 0.5.0
- Thinks visually: new `visual-ideas` guide (headline montages across outlets and languages, social posts and comment reactions, official statements, document close-ups, diagrams from reports, maps, satellite and website before/after, Trends graphs…). `/research` captures strong nice-to-have visuals and lists "Visual ideas" per section. `/fetch-assets` makes an enrichment pass per beat.
- Social media screenshots: X, Instagram, TikTok, Facebook and Reddit links automatically use the platform's public embed page (no login wall) and are trimmed to the post. The post's real URL is what gets cited.
- New `ra page-image`: a PDF page, or a cropped figure, table or passage, becomes a sharp image (auto high-resolution render) that keeps the PDF's source and licence.
- Quality gate: social post checks (real account, date, private individuals flagged for blurring).

## 0.4.1
- `ra doctor` now detects an outdated toolkit after a plugin update (new packages, fonts) and says to re-run `/research-setup`. The `ra` command explains itself if the plugin folder moved.

## 0.4.0
- Darija auto-captions treated as reliable (no extra listening step).

## 0.3.0
- Multilingual research: per-topic language plan (Darija, Fusha, French, English…), search terms & spellings table, no source whitelist.
- Transcripts use each video's own language; search ignores accents, Arabic vowel marks, letter variants and Arabic digits.
- New settings: `languages`, `notes_language`, `screenshot_locale`. Installer adds Arabic/Tifinagh fonts. **Re-run `/research-setup`.**

## 0.2.0
- Nothing is saved unseen: stage → inspect → save with `--verified` and `--confirms`; direct URL saving removed.
- New `ra stage`, `ra inspect`, quality-gate guide. **Re-run `/research-setup`** (adds PDF and spreadsheet readers).

## 0.1.0
- First release: `/research`, `/fetch-assets`, `/research-setup`, the `ra` toolkit.
