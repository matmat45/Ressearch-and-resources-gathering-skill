# Research & Resources Gathering (Antigravity plugin)

An AI research assistant for **faceless YouTube channels** (essays, explainers, documentaries). It covers the step between *ideation* and *scriptwriting*, and comes back after the script is written to fetch anything the script needs.

```
IDEA ──► /research <topic> ──► you write the script ──► /fetch-assets ──► EDIT
          research pack +                                 shot list + only the
          key evidence assets                             missing visuals
```

**Multilingual by design.** For each topic and sub-question, the agent decides where the knowledge actually lives (Darija, Fusha, French, English, Spanish, Amazigh…), plans its research languages in the brief, and searches and reads in all of them like a real researcher at a PC. It's not limited to any list of sites. Quotes stay verbatim in their original language, with a translation.

**Thinks visually.** Beyond evidence for each claim, it looks for the visuals that make faceless videos feel researched: headline montages across outlets and languages, social posts and comment reactions (captured through each platform's public embed, so no login wall), official statements, document close-ups, diagrams lifted sharp from reports, maps, before/after shots, and trend graphs.

**Nothing is saved unseen.** Every asset is staged, inspected (contact sheet, preview, rendered PDF page, data rows), judged against a written quality gate, and saved with a one-line statement of what was confirmed. The tool refuses anything else. Kept files go to **Google Drive** (through rclone) and are deleted locally, so the machine the agent runs on stays clean.

## What you get per video

```
Drive: YouTube Research/<video-name>/
├── 00_brief.md                  core question, angle, sub-questions S01…, language plan, search terms
│                                  in every language/spelling, landscape of existing videos
├── 01_research/
│   ├── research_notes.md        ← what you read while writing: per sub-question, claims ✅/⚠️/❌ with links,
│   │                              exact quotes with timestamps, asset IDs, open questions, timeline
│   ├── sources.md               every source with tier (primary / secondary / lead-only)
│   └── transcripts/             timestamped transcripts of videos used
├── 02_script/script_v1.md …     your script versions (post-script mode)
├── 03_assets/
│   ├── clips/                   S02_CLIP_cnbc_ceo-denies-fraud_A014.mp4  (only the needed segment)
│   ├── screenshots/             headlines, articles, posts (2× resolution, outlet + date visible)
│   ├── images/  broll/  documents/  data/  maps/  audio/
├── asset_log.csv                one row per asset: source URL (timestamped), in/out, licence, author,
│                                  how it was checked + what was confirmed
└── shot_list.md                 beat-by-beat visuals for your script: HAVE / FOUND / MANUAL / MAKE / MISSING
```

## Install

In Antigravity CLI:

```bash
agy plugin install https://github.com/matmat45/Ressearch-and-resources-gathering-skill
```

Then, in a conversation, run `/research-setup`. The agent installs the toolkit (yt-dlp + Deno, ffmpeg, rclone, headless Chromium, Pillow → a `ra` command in `~/.local/bin`) and connects Google Drive: it gives you a sign-in link, you approve in your browser and paste back the address the browser ends on. Nothing to install on your computer, and access is limited to files the tool creates. Details: [`references/setup.md`](references/setup.md).

Manual install alternative: `bash install.sh`, then `ra doctor`.

## Update

Antigravity has no `update` command for plugins installed from GitHub, so reinstall:

```bash
agy plugin uninstall research-gathering
agy plugin install https://github.com/matmat45/Ressearch-and-resources-gathering-skill
```

Then start a new Antigravity session (skills load at startup) and run `ra doctor`. If it reports something missing, run `/research-setup` (safe to re-run) to install new dependencies. Your projects, Drive connection and settings are stored outside the plugin folder and are not affected.

Check the installed version with `agy plugin list` or `ra --version`. Each release raises the version in `plugin.json`; changes are listed in [`CHANGELOG.md`](CHANGELOG.md).

## Use

| Command | When | What happens |
|---|---|---|
| `/research <topic>` | Before writing | Drafts the brief and **stops for your approval** (angle + sub-questions), then researches each sub-question, writes the notes and captures key evidence as it goes. Say "quick", "standard" or "deep" to set depth, or "run autonomously" to skip the checkpoint. |
| `/fetch-assets` + your script | After writing (draft or final) | Splits the script into beats, decides what each beat needs on screen, reuses what's already in the log, fetches only the gaps (incl. b-roll), fact-checks claims against the notes, writes `shot_list.md`. Run it again after edits; it only processes what changed. |
| `/research-setup` | First time, or to change settings | Install, Drive connection, stock API keys, defaults. |

No special markup needed in your script. If you *want* to steer it, hints like `[VISUAL: …]`, `[B-ROLL: …]` or `[HAVE: A014]` are respected.

## How it keeps quota low (the video funnel)

The agent never watches whole videos to find a moment:

1. **Metadata.** Search results, channel, date, chapters. Drop the obvious misses.
2. **Transcript.** Grep the timestamped transcript to find the exact segment.
3. **Visual check.** Download **only that segment** and build a **contact sheet** (one image with a frame every ~2s, labelled with the original timestamps). The agent looks at one image instead of watching. It watches the segment natively only when motion or audio matters.
4. **Judge and save.** Check against the quality gate, then save with what was confirmed. Upload to Drive, log, delete the local copy.

Image and b-roll searches work the same way: one labelled preview grid to shortlist, then the real file of each candidate is staged and inspected before it can be saved.

## The quality gate (nothing is saved unseen)

`ra save` only accepts files that went through `ra clip`, `ra screenshot` or `ra stage` **and** were inspected. It requires:
- `--verified`: how the asset was checked (sheet, watched, viewed, read or listened)
- `--confirms`: a specific sentence about what was confirmed, e.g. *"Page 14 contains the quoted sentence; header shows the 2019 annual report"*
- a licence and a source page

Inspection warnings (low resolution, phrase not found in the PDF, wrong file kind) block the save unless explicitly accepted with a reason. Direct URL-to-Drive saving doesn't exist. The checklist is relevance, authentic origin, accuracy, usable quality and rights recorded: [`references/quality-gate.md`](references/quality-gate.md).

## The `ra` toolkit (what the agent uses)

`ra doctor` · `ra drive-connect start|finish` · `ra init/use/projects/status/sync` · `ra yt-search` · `ra yt-info` · `ra yt-transcript --grep/--range` · `ra clip --start --end` · `ra sheet` · `ra media-search --kind image|video --sheet` · `ra screenshot --selector/--full/--archive` · `ra stage` · `ra inspect` · `ra page-image` · `ra archive save|find` · `ra save --verified --confirms` · `ra log` · `ra log-edit` · `ra script add` · `ra discard` · `ra staging` · `ra guide <topic>` · `ra update`

Run `ra <command> --help` for options. Guides: `method`, `languages`, `visual-ideas`, `quality-gate`, `video-funnel`, `sourcing`, `visual-planning`, `rights`, `setup`.

Transcripts use each video's own language automatically, and transcript/PDF search ignores accents, Arabic vowel marks and letter variants (أ/إ/ا, ة/ه, ى/ي, ٢٠١١ = 2011). One search can cover several languages and spellings: `--grep 'الحكومة|l7oukouma|gouvernement'`.

Licensed image and footage search (a helper, not a limit; the agent browses anywhere): Wikimedia Commons, Openverse, Library of Congress, NASA, Internet Archive (no keys needed), plus Pexels and Pixabay if you add free API keys (`ra config set pexels_api_key …`). Clips: YouTube and anything else yt-dlp supports (archive.org, Vimeo, C-SPAN, X, many news sites).

## Good to know

- **Rights:** the agent records licence, author and source for every asset and keeps clips short (90s cap by default). Whether a use is fair use is your call. See [`references/rights.md`](references/rights.md).
- **Paywalls and failed downloads** are never bypassed. They're logged as `MANUAL` with exact URLs and timestamps so you can grab them in seconds.
- **YouTube changes often.** If downloads start failing, `ra update` upgrades yt-dlp.
- The skills use the open Agent Skills format (`skills/*/SKILL.md`), so they may also work in other agents that support it, but only Antigravity has been targeted.

## Repository layout

```
plugin.json            Antigravity plugin manifest
install.sh             installs the toolkit and the `ra` command
skills/research/       /research       (pre-script)
skills/fetch-assets/   /fetch-assets   (post-script)
skills/research-setup/ /research-setup
scripts/ra.py, scripts/ralib/   the toolkit (Python)
references/            methodology guides (printed by `ra guide`)
templates/             brief, research notes, sources, shot list
```
