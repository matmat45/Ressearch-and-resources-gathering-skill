---
name: fetch-assets
description: Take a video script (draft or final), work out what visual each part of the narration needs (evidence clips, screenshots, documents, archival images, data for charts, maps, b-roll), compare that against the project's asset log, then find, verify and save only what is missing to Google Drive, producing a shot list and flagging unsourced claims. Use after scriptwriting, when the user shares a script or asks for the assets, footage or b-roll a script needs.
---

# Fetch assets for a script (post-script)

The creator has written a script from the research pack. Your job: work out **what the script needs on screen**, reuse what was already gathered, fetch only the gaps, and hand back a shot list the editor can follow. The script doesn't need special markup: infer the needs from the narration, and follow any explicit hints it does contain.

All heavy work goes through `ra`. Run `ra <command> --help` when unsure.

## Step 0: Setup and project
1. Run `ra doctor`. If `ra` is not found, try `~/.local/bin/ra doctor` (and use that full path for every `ra` command). If neither exists, run `bash scripts/install.sh` from this skill's directory.
2. Pick the project: the one the user names, else the current one (`ra status`). If no project exists, create one with `ra init <name> --title "…"`. Without research notes, the fact check below is limited, so say so.
3. Store the script: save the user's text or file with `ra script add <file>` (or `ra script add -` for piped text). It prints the version and the previous version if any.
4. Read `ra guide visual-planning`, `ra guide visual-ideas` and `ra guide languages` (once per session). Before fetching, read `ra guide quality-gate`, `ra guide video-funnel` and `ra guide sourcing`.

## Step 1: Break the script into beats
- Read the script, whatever its language (Darija, Fusha, French, English, mixed), plus `01_research/research_notes.md`, the brief's language plan and search-terms table, and `ra log -v` (what already exists). Write the shot list in the notes language (`ra config get notes_language`).
- Split the narration into beats of about one sentence or clause (8–20 words, about 3–8 seconds on screen). Number them, using section IDs if the script follows the brief (S02-B014).
- For each beat decide: the visual needed, the priority (MUST / SHOULD / NICE), and whether an existing asset already covers it (**HAVE** + ID). Numbers become **MAKE** (chart) plus their **data** asset; places and movement become **MAKE** (map); abstract lines become b-roll or a text card.
- **Enrich, don't just illustrate.** For each beat, also ask whether something from `ra guide visual-ideas` would make it more convincing or vivid: a headline montage, a social post or comment reactions, an official statement, a document close-up, a diagram from a report, a map, a before/after, a Trends graph. Add these as SHOULD/NICE alternates. Check the research notes' "Visual ideas" lists first, and vary the visual rhythm.
- **Re-run:** if `shot_list.md` already has rows from an earlier script version, keep their statuses for unchanged beats. Re-process only new or changed beats and earlier MISSING ones.
- Write or refresh the table in `shot_list.md` before fetching, so progress is visible.

## Step 2: Fact check pass
Compare the factual claims in the script with `research_notes.md`. List any claim that has no ✅ or ⚠️ backing under **Unsourced claims** in `shot_list.md`, with a suggested source if you find one quickly. Never edit the user's script.

## Step 3: Fetch the gaps (MUST first, then SHOULD, then NICE)
For each beat that isn't HAVE or MAKE. **Nothing is saved unseen:** stage → inspect (open every `LOOK AT` file, read every `READ` block) → judge against `ra guide quality-gate` **for this beat** → `ra save … --verified <how> --confirms "<what you confirmed>"` or `ra discard`.
- **Search in the languages where the visual exists.** A Moroccan event's footage is usually on Arabic/French/Darija channels and outlets, so search with the brief's search terms and spellings, not only English. Any site or platform is allowed.
- **Evidence clip:** video funnel: `ra yt-search` → `ra yt-transcript --grep` → `ra clip --start --end` → contact sheet (watch the staged file natively only if motion or audio matters) → save or discard.
- **Screenshot:** `ra screenshot … --archive`, then look at the preview.
- **Document / data:** `ra stage <url> --type document --find "phrase"` or `--type data`, then read the page or rows.
- **Image / b-roll:** `ra media-search "<concrete query>" --kind image|video --sheet` to shortlist, then `ra stage --result Rn --type image|broll` and inspect the real file. Add 1–2 alternates for MUST and SHOULD beats when cheap, each one inspected the same way.
- **Can't get it:** paywalled or failed downloads go in as `ra save --status manual …` with the exact URL and timestamps. If nothing suitable exists, mark the beat MISSING and write what you tried plus a workable alternative (another visual, a MAKE graphic, a stock substitute).
- After each beat, update its row in `shot_list.md`: Status (FOUND / MANUAL / MISSING) and asset IDs.

## Step 4: Wrap up
1. Fill the shot list header (script version, date) and the **Summary** (counts per status, and what still needs the user).
2. Run `ra staging`. It should be empty; save or discard anything left.
3. Run `ra sync`, then `ra status`.
4. Report briefly to the user: the shot list location, the counts (HAVE / FOUND / MANUAL / MAKE / MISSING), the MANUAL items to grab, the MISSING beats with suggested alternatives, and the unsourced claims. If the user then changes the script, they can re-run this skill.

## Rules
- Reuse before fetching. Never download something the log already has.
- **Nothing is saved unseen.** Every kept file is staged, inspected and judged against the quality gate for its beat, then saved with the right `--section` and a specific `--confirms`. A gap marked MISSING is better than a weak asset. Media never stays on this machine.
- Never invent sources, URLs, timestamps or licences.
- Respect rights (`ra guide rights`): record licences, keep clips short, flag NC-licensed and watermarked material, never bypass paywalls.
