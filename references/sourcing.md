# Sourcing assets: what to capture, where from, naming and logging

## The one rule: nothing is saved unseen
Every asset goes **stage → inspect → judge → save or discard** (`ra guide quality-gate`):
- `ra clip` / `ra screenshot` / `ra stage` bring the file into staging and print what to `LOOK AT` / `READ`.
- You open those files, judge the asset against the checklist, then run `ra save <staged> --verified <how> --confirms "<what you confirmed>"`, or `ra discard <staged>`.
- `ra save` names the file, uploads it to Drive, deletes the local copy and writes a row to `asset_log.csv`. It refuses URLs, unstaged or uninspected files, a missing licence or source, and inspection problems you haven't explicitly accepted.

Filename pattern (automatic): `S02_CLIP_cnbc_ceo-denies-fraud_A014.mp4`, made of section, type, source, description and ID.

## By asset type
| Type | When | How |
|---|---|---|
| **clip** | Someone saying it on camera, a news report, footage of the event | See `ra guide video-funnel` |
| **screenshot** | Headlines, articles, tweets/posts, web pages, official statements | `ra screenshot <url> [--selector h1|article] [--full] [--archive]`, then look at the preview. The **outlet name and date must be visible**. Use `--selector` for a tight crop and `--full` for a pan-down. Use `--archive` for news coverage. |
| **social post** | Posts and comments on X, Instagram, TikTok, Facebook, Reddit | `ra screenshot <post-url>` uses the platform's public embed automatically (no login wall) and trims it. Check that the account is authentic and the date is visible. Flag private individuals for blurring. |
| **diagram / chart / passage from a PDF** | A figure, table or key passage in a report or paper | `ra page-image <staged.pdf> --page N --crop x0,y0,x1,y1` renders it sharp (vector) and keeps the PDF's source and licence. |
| **document** | PDFs: reports, filings, court docs, papers | `ra stage <pdf-url> --type document --find "exact phrase"` shows the page that contains it (`ra inspect <file> --page N` for others). Confirm the passage is really there, then save with `--verified read`, putting the page and passage in `--notes` (e.g. "p.14, para 2: 'we knew…'") so the editor can highlight it. |
| **image** | Archival photos, portraits, objects, places | `ra media-search "<query>" --kind image --sheet` to shortlist, then `ra stage --result R3 --type image` and look at the **real file's** preview and size, then save with `--verified viewed`. Sources: Wikimedia Commons, Openverse, Library of Congress, NASA, plus Pexels/Pixabay if keys are set. |
| **broll** | Generic or mood footage (city at night, hands typing, factory floor) | `ra media-search "<query>" --kind video --sheet` to shortlist, then `ra stage --result R2 --type broll` and check the contact sheet, then save with `--verified sheet`. Sources: Pexels, Pixabay (keys), Commons, archive.org, NASA. |
| **data** | Data behind a chart | `ra stage <csv/xlsx url> --type data`, then read the header and rows to confirm the right series, units and dates, and save with `--verified read`. The editor rebuilds the chart, which looks better and avoids copyright issues. Note "as of" dates. |
| **map** | Locations | Usually MAKE (editor uses Google Earth Studio or a map tool). Log the place names and coordinates as notes. Save a reference image only if useful. |
| **audio** | Archival speech or radio with no video | Like a clip, using the same funnel. |

## Search tips
- Search in the **language of the event**, and include the year and the outlet name ("1986 Challenger CBS News live").
- On Commons, search the event plus "photograph"/"1969", or browse the category linked from the Wikipedia article.
- Library of Congress and archive.org are strong for pre-1980 material. NASA is strong for space and earth imagery.
- For b-roll use **concrete nouns plus a setting** ("container ship port aerial dusk"), not abstract ideas ("globalization").
- Prefer high resolution: images ≥1920px wide, video ≥1080p (720p acceptable for archival).

## Two looks for images and b-roll
1. **Shortlist** from the search sheet (thumbnails). Drop off-topic, watermarked, tiny or AI-looking results.
2. **Inspect the real file** with `ra stage --result Rn`. Thumbnails hide watermarks, artefacts and low resolution. Only the staged file counts.

Screenshots: check for cookie banners, paywall overlays or a cut-off headline. Retake with `--selector`, `--hide '<css>'` or `--wait 5000`.

## Logging fields that matter later
- `source_url`: the page you would cite (timestamped for clips).
- `license` and `author`: needed for credits. Leave empty only if truly unknown, and say so in notes.
- `verified` and `check_notes`: how you checked it and what you confirmed (filled from `--verified` / `--confirms`).
- `notes`: page numbers, the exact quote, why it matters, caveats.
- MANUAL rows (`--status manual`) for anything paywalled, failed or needing a human, with exact URLs and timestamps.

Edit later with `ra log-edit A014 --notes "..." --license "..."`.
