# Changelog

After updating, run `ra doctor`. If it reports something missing, run `/research-setup`.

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
