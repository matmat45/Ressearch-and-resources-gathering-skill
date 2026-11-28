# Visual planning: turning a script into a shot list

## Beats
- Narration runs at about 150 words per minute (2.5 words/sec). Faceless videos usually change the visual every **3–8 seconds**, so one beat is roughly **one sentence or clause (≈8–20 words)**.
- Number the beats in order: B001, B002, … Add the section ID when the script follows the brief's sub-questions (S02-B014).
- Quote the first words of each beat in the shot list so the user can find it.

## What each beat needs (choose in this order)
The full menu of visual types, and when each one works, is in `ra guide visual-ideas`.

1. **Evidence the narration points at**: "he said…", "the headline read…", "the report found…", a named document, a specific event. Needs the actual clip, screenshot or document. Priority **MUST**.
2. **Specific named things**: a person, place, company, product, object or date. Needs a photo, footage or archival image of that exact thing. Priority **SHOULD**.
3. **Numbers and comparisons**: becomes **MAKE** (an animated chart or number card). Fetch and save the **data** behind it, and note the figure and source.
4. **Geography or movement**: becomes **MAKE** (an animated map). Log the places in notes.
5. **Abstract or transitional lines**: **b-roll** that fits the mood, or a text card. Priority **NICE**.

Add 1–2 alternates for MUST and SHOULD beats when cheap, so the editor has choices. Then make a second pass for **enrichment**: montages, reactions, diagrams, before/after, as in `ra guide visual-ideas`.

## Reuse before fetching
Check `ra log -v` first. If an asset already covers the beat, mark it **HAVE** with the asset ID. Search only for gaps.

## Explicit hints in the script
If the script contains hints, follow them exactly. Examples: `[VISUAL: …]`, `[B-ROLL: …]`, `(show: …)`, `[NEED: …]`, `[HAVE: A014]`, or a two-column table. No hints is fine. Then infer everything from the narration.

## Fact check pass
While breaking down beats, compare each factual claim against `research_notes.md`. Put claims with no ✅ or ⚠️ backing under **Unsourced claims** in the shot list, with a suggested source if you find one. Don't silently "fix" the script.

## Shot list status values
HAVE · FOUND · MANUAL · MAKE · MISSING. For MISSING, always write what you tried and what alternative would work.

## Re-runs (new script version)
`ra script add` stores a new version. Keep statuses for beats that didn't change. Process new or changed beats and earlier MISSING ones. Update "Script version" at the top of shot_list.md.
