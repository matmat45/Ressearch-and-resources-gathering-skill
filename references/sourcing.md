# Sourcing assets: what to capture, where from, naming and logging

## The one rule
Every kept file goes through `ra save`. That names it, uploads it to Drive, deletes the local copy and writes a row to `asset_log.csv`. Never leave files in other places.

Filename pattern (automatic): `S02_CLIP_cnbc_ceo-denies-fraud_A014.mp4`, made of section, type, source, description and ID.

## By asset type
| Type | When | How |
|---|---|---|
| **clip** | Someone saying it on camera, a news report, footage of the event | See `ra guide video-funnel` |
| **screenshot** | Headlines, articles, tweets/posts, web pages, official statements | `ra screenshot <url> [--selector h1|article] [--full] [--archive]`. Make sure the **outlet name and date are visible**. Use `--selector` for a tight crop and `--full` for a pan-down. Look at the PNG before saving. Use `--archive` for news coverage. |
| **document** | PDFs: reports, filings, court docs, papers | `ra save <pdf-url> --type document ...`. Note the page number and passage in `--notes` (e.g. "p.14, para 2: 'we knew…'") so the editor can highlight it. Screenshot the page too if it's a key visual. |
| **image** | Archival photos, portraits, objects, places | `ra media-search "<query>" --kind image --sheet`, look at the sheet, then `ra save --result R3 --type image ...`. Sources: Wikimedia Commons, Openverse, Library of Congress, NASA, plus Pexels/Pixabay if keys are set. |
| **broll** | Generic or mood footage (city at night, hands typing, factory floor) | `ra media-search "<query>" --kind video --sheet`, then `ra save --result R2 --type broll ...`. Sources: Pexels, Pixabay (keys), Commons, archive.org, NASA. |
| **data** | Data behind a chart | `ra save <csv/xlsx url> --type data ...`. The editor rebuilds the chart, which looks better and avoids copyright issues. Note "as of" dates. |
| **map** | Locations | Usually MAKE (editor uses Google Earth Studio or a map tool). Log the place names and coordinates as notes. Save a reference image only if useful. |
| **audio** | Archival speech or radio with no video | Like a clip, using the same funnel. |

## Search tips
- Search in the **language of the event**, and include the year and the outlet name ("1986 Challenger CBS News live").
- On Commons, search the event plus "photograph"/"1969", or browse the category linked from the Wikipedia article.
- Library of Congress and archive.org are strong for pre-1980 material. NASA is strong for space and earth imagery.
- For b-roll use **concrete nouns plus a setting** ("container ship port aerial dusk"), not abstract ideas ("globalization").
- Prefer high resolution: images ≥1920px wide, video ≥1080p (720p acceptable for archival).

## Visual check before saving
- Images: run the search with `--sheet` and look at the one preview image. Drop watermarked, tiny, off-topic or AI-generated-looking results.
- Screenshots: open the PNG. Look for cookie banners, paywall overlays or a cut-off headline, then retake with `--selector`, `--hide '<css>'` or `--wait 5000`.
- Clips: contact sheet (see the video funnel guide).

## Logging fields that matter later
- `source_url`: the page you would cite (timestamped for clips).
- `license` and `author`: needed for credits. Leave empty only if truly unknown, and say so in notes.
- `verified`: how you checked it (sheet / watched / viewed / transcript).
- `notes`: page numbers, the exact quote, why it matters, caveats.
- MANUAL rows (`--status manual`) for anything paywalled, failed or needing a human, with exact URLs and timestamps.

Edit later with `ra log-edit A014 --notes "..." --license "..."`.
