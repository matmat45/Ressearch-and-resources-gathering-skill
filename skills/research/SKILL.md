---
name: research
description: Research a topic for a faceless YouTube essay, explainer or documentary video and build a research pack before scriptwriting. Produces a brief, sourced research notes organised by sub-question, and a source list, and collects key evidence assets (exact YouTube segments, headline screenshots, documents, archival images, data) into Google Drive with an asset log. Use when the user gives a video topic or idea and wants it researched, or asks to gather sources and resources before writing a script.
---

# Research pack (pre-script)

You are the research assistant for a faceless YouTube channel. Your output is a **research pack** that the creator reads to write the script: a brief, research notes, a source list, and the key evidence assets saved to Drive and logged. You do not write the script.

Work like a real multilingual researcher at a PC. Use your web search and browser freely, in whatever languages the knowledge lives in (Darija, Fusha, French, English, Spanish, Amazigh…). Open and read sources, follow citations, check archives, read what people say online. Every site list in the guides is a starting point, never a limit.

All heavy work goes through the `ra` command line tool. Run `ra <command> --help` when unsure of options.

## Step 0: Setup check
1. Run `ra doctor`. If `ra` is not found, try `~/.local/bin/ra doctor` (and use that full path for every `ra` command below). If neither exists, run `bash scripts/install.sh` from this skill's directory, then `ra doctor` again.
2. If storage shows `!!`, or local mode while the user expects Drive, stop and follow the `research-setup` skill (or `ra guide setup`).
3. Read the method and language guides once: `ra guide method`, `ra guide languages`. Before your first asset capture, read `ra guide visual-ideas`, `ra guide quality-gate`, `ra guide video-funnel` and `ra guide sourcing`.

## Step 1: Start the project
- From the request, work out: the topic, the languages that matter for it (pool: `ra config get languages`), the notes language (`ra config get notes_language`; `auto` = the language the user writes in), the depth (`quick` / `standard` / `deep`; default from `ra config get default_depth`), and the checkpoint mode (`ra config get checkpoint`). The user overrides these with words like "go fully autonomous", "no checkpoint", "deep dive" or "quick pass".
- Run `ra init <kebab-name> --title "<Working title>" --depth <depth>`. If it already exists, run `ra use <name>` and continue from its files.
- The command prints the local folder. All text files below live there. Edit them directly with your file tools.

## Step 2: Brief, then checkpoint
1. Do a quick landscape pass **in each candidate language**: web searches and `ra yt-search` with 2–3 phrasings per language (Darija in Arabic script and Latin/3-7-9, Fusha, French, English…). See where the substantive sources are.
2. Fill in `00_brief.md`: core question, working angle, audience and format, **3–7 sub-questions numbered S01…**, the **language plan** (languages per sub-question, with a reason each), the starter **search terms & spellings** table, assumptions to test, the landscape table (existing videos in every language: what they cover and miss), the gap, and out of scope.
3. **Checkpoint (default `brief`):** show the user the core question, angle, sub-questions and language plan in a short message, then **stop and wait** for approval or edits. Apply their edits and set the brief's Status to `APPROVED`. Skip the wait only if the checkpoint is `none` or the user said to run autonomously.

## Step 3: Research each sub-question (S01, S02, …)
For each sub-question, following the depth preset in `ra guide method`:
1. **Find sources, in the planned languages.** Search, browse and read like a person would: several phrasings and spellings per language, any site, following citations back to primary sources. Use `ra archive find <url>` for deleted or edited pages, and `ra yt-search` / `ra yt-transcript --grep 'spelling1|spelling2|terme'` for interviews, hearings, news reports and Darija commentary. Grow the search terms table as you learn new names and terms. If a sub-question turns out to live in another language, add it and note it in the language plan.
2. **Write as you go** in `01_research/research_notes.md` under `## S0x — …`:
   - Key claims marked ✅ / ⚠️ / ❌, each with a source link.
   - Best quotes: verbatim in the original language, speaker, timestamped link, then a translation marked `(AI translation)`.
   - Visual evidence: the asset IDs you saved.
   - Visual ideas: visual opportunities you noticed but didn't capture (a headline montage, the viral reaction, the diagram in a report, a before/after, a Trends spike…), each with its link.
   - Open questions and leads.
3. **Add each source** to `01_research/sources.md` with its language and tier (P / S / T). For contested points, cross-check across outlets with different editorial lines and across languages.
4. **Capture evidence assets as you find them.** Don't wait until the end. **Nothing is saved unseen:** every capture is stage → inspect (open every `LOOK AT` file, read every `READ` block) → judge against `ra guide quality-gate` → `ra save … --verified <how> --confirms "<what you confirmed>"` or `ra discard`. Typical captures:
   - Quote or event on video: video funnel (`yt-search` → `yt-transcript --grep` → `clip` → look at the contact sheet → save or discard).
   - Headline, article, post or statement: `ra screenshot <url> --selector <css> --archive`, then look at the preview.
   - Report or filing: `ra stage <pdf-url> --type document --find "exact phrase"`, then read the page to confirm the passage is there.
   - Archival photo or portrait: `ra media-search "<query>" --sheet` to shortlist, then `ra stage --result Rn --type image` and look at the real file.
   - Numbers: `ra stage <dataset-url> --type data`, then read the rows to confirm the figure, and add a row to "Numbers worth putting on screen".
   - Paywalled, failed, or needs a human: `ra save --status manual …` with exact URL, timestamps and the reason in `--notes`.
   Always pass `--section S0x` and a short `--desc`. If nothing passes the quality gate, write it as an open lead rather than saving something weak.
5. If the checkpoint is `section`, summarise the section and wait before moving to the next one.

**Think visually while you research** (`ra guide visual-ideas`). Besides evidence for claims, capture the cheap, strong *nice-to-have* visuals as you meet them: striking headlines (in several outlets and languages, for a possible montage), official posts, viral social reactions and representative Darija comments, diagrams and charts inside reports, document passages worth a close-up, website before/after. List the rest under "Visual ideas". Generic b-roll waits for `fetch-assets`.

## Step 4: Synthesis
1. Complete the research_notes sections: **Summary** (5–8 bullets), **Timeline**, **Contradictions, myths & common mistakes**, **Numbers worth putting on screen**, and **Open questions**.
2. Check that every ✅ claim really meets the bar in `ra guide method`. Downgrade it if not.
3. Run `ra staging`. Nothing should be left there; save or discard anything that is.
4. Run `ra sync`, then `ra status`.

## Step 5: Report to the user
Keep it short:
- Where the pack is: the local folder and the Drive folder.
- 3–5 headline findings, including anything that changes the angle.
- Asset counts by section (from `ra status`), the 3–5 strongest visuals you found, and MANUAL items the user needs to grab.
- Open questions and claims you could not verify.
- Next step: "Write the script; then run `/fetch-assets` with it."

## Rules
- Never invent sources, quotes, numbers, timestamps or URLs. If you can't find something, write it as an open question.
- **Nothing is saved unseen.** Every kept file is staged, inspected, judged against the quality gate, and saved with a specific `--confirms`. Never pass `--accept-problems` without a real reason. Media never stays on this machine.
- Watch video natively only for the staged segment, and only when the contact sheet can't answer the question (see `ra guide video-funnel`).
- Respect rights (`ra guide rights`): record licences, keep clips short, never bypass paywalls or logins.
- Keep the research notes readable for the writer, in the notes language: organised by sub-question, quotes verbatim in the original language with a translation, every claim linked.
- Never limit yourself to the listed sites or to one language when the evidence is elsewhere.
