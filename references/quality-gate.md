# Quality gate: what "checked" means before anything is saved

Nothing is saved unseen. Every asset goes **stage → inspect → judge → save or discard**:

- `ra clip` (video segments), `ra screenshot` (pages) and `ra stage` (images, b-roll, PDFs, data, local files) put the file in staging **and** produce what you must look at: a contact sheet, a preview image, a rendered PDF page with its text, or data rows.
- **Open every `LOOK AT` file and read every `READ` block.** Then judge the asset with the checklist below.
- Save with `ra save <staged> --verified <how> --confirms "<what you confirmed>"`. The tool refuses unstaged or uninspected files, direct URLs, a missing licence or source, and inspection problems unless you explicitly accept them.
- If it fails the checklist, run `ra discard <staged>` and try the next candidate. If nothing passes, log it as MANUAL or MISSING. A weak asset is worse than a gap.

`--confirms` is one specific sentence about **this** file. "Looks good" is not acceptable. Good examples:
- "CEO on camera says 'nobody saw it coming' at 12:41, face visible, CNBC bug bottom-right only, 1080p"
- "Page 14 contains the quoted sentence 'we knew by March'; header shows the 2019 annual report"
- "Saturn V liftoff, sharp, 2400×3000, no watermark, NASA public domain"
- "NYT headline 'Company Files for Bankruptcy' with date Mar 3 2020 visible, no cookie banner"

## Checklist (all must pass)
1. **Relevant.** It shows or says exactly what the claim or beat needs, not just something on the same topic. Example: the right person, at the right event, saying the quoted words.
2. **Authentic origin.** It comes from the original or an authoritative source, not a re-upload, compilation, reaction video, meme, or AI-generated or AI-upscaled image. The date and context match. Be suspicious of anything too perfect or without provenance.
3. **Accurate.**
   - Clips: the transcript words match the claim, and the cut doesn't change the meaning.
   - Documents: the cited passage is actually on the page (use `--find "phrase"`).
   - Data: the figure, units and "as of" date match the claim.
   - Screenshots: the text shown is what the notes say.
4. **Usable quality.**
   - Images ≥1280px on the long side. Video ≥720p (archival may be lower; say so).
   - No watermarks, burned-in subtitles, reaction overlays, heavy compression, or cut-off text.
   - Screenshots show the outlet and date, with no cookie banners or paywall overlays.
5. **Rights recorded.** Licence, author and source page are known and logged. Flag NC licences, Getty/AP/Reuters material, and background music (`ra guide rights`).

## What to look at, per type
| Type | Inspect | Typical `--verified` |
|---|---|---|
| clip | contact sheet + segment transcript; watch natively only if motion/audio matters | sheet / watched |
| broll | contact sheet (resolution, motion, watermark, fits the beat's mood) | sheet / watched |
| image / map | preview (subject, sharpness, watermark, AI artefacts) + reported size | viewed |
| screenshot | preview (outlet + date visible, text correct, no overlays) | viewed |
| social post / comments | preview: real account (not parody/repost), date visible, text matches the claim; private individuals flagged for blurring | viewed |
| document | rendered page + text; use `--find "exact phrase"` and `ra inspect <file> --page N` | read |
| data | header + first rows (right series, units, date range) | read |
| audio | listen to the staged file | listened |

## Inspection warnings (`PROBLEM:` lines)
These are things like low resolution, a missing phrase, a scanned PDF without text, or an unexpected file kind. Prefer finding a better asset. Use `--accept-problems` only when the asset is still the best option, and say why in `--confirms`. The reason is stored in the log.
