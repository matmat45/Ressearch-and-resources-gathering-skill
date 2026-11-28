# Visual ideas: what makes a faceless essay/documentary video look researched

Faceless videos live or die on what is on screen while the narration runs. Beyond the core evidence, keep asking: **"What would make the viewer *see* this, believe it, or feel it?"** Then capture it, passing the quality gate like any other asset. Below is a menu of visual types that work well for this format, when each one earns its place, and how to get it.

## The menu

| Visual | Use it when the narration… | How to get it |
|---|---|---|
| **Headline** (single) | cites a report, an event or a turning point | `ra screenshot <article> --selector h1` (or `article`, `header`). Outlet name and date must be visible. `--archive`. |
| **Headline montage** (same story, many outlets/languages) | says "everyone was talking about it", "it made the news everywhere", "the press reacted" | 4–8 headline screenshots of the same story from different outlets and **languages** (FR/AR/EN, Moroccan + foreign). Save each; note `montage: <story>` in `--notes`. |
| **Social post** (X, Instagram, TikTok, Facebook, Reddit) | quotes a public figure, an official account, a viral reaction or a public mood | `ra screenshot <post-url>`. Social links automatically use the platform's public embed, with no login wall, trimmed to the post. Date and account visible. |
| **Comment reactions** (YouTube/Facebook/Reddit comments, often in Darija) | describes public opinion, anger, jokes, a debate | Screenshot the comment area with `--selector` on the page, or several single comments. Pick representative ones, not just extremes. Note how many there were and their tone. |
| **Official statement / press release** | "the ministry said", "the company denied" | Screenshot the statement on the official site or account. Also stage the PDF if one exists. |
| **Document close-up** (law article, report passage, court ruling, contract) | quotes or relies on a specific document | `ra stage <pdf> --type document --find "phrase"`, then `ra page-image <pdf> --page N --crop …` for the passage, so the editor can zoom and highlight. |
| **Diagram / infographic / chart from a source** | explains how something works, a structure, a process, a trend the source already charted | Reports, papers and Wikipedia/Commons often have one: `ra page-image` (PDF), `ra screenshot --selector figure` (web), or `ra media-search "<topic> diagram"`. Credit the source. If you need a cleaner version, also save the **data** and mark the beat MAKE. |
| **Data chart (to remake)** | gives numbers, growth, comparison, ranking | Save the dataset (`ra stage <csv> --type data`) plus a screenshot of the original chart as reference. Mark MAKE. |
| **Map** | names places, routes, borders, spread over territory | Existing map images (Commons, reports) via `ra stage`/`media-search`, or MAKE (Google Earth Studio/map tool), with places noted. |
| **Satellite / before-after** | describes physical change: construction, drought, disaster, urban growth | Public satellite imagery (NASA Worldview, Copernicus/Sentinel browsers, Google Earth): screenshot two dates. Mark MAKE if the editor animates it. |
| **Website before/after** | a company or government changed its story, page, prices or claims | `ra archive find <url> --date YYYYMMDD` for two dates, then screenshot both snapshots. |
| **Interest / attention graph** | "suddenly everyone searched for…", "interest exploded" | Google Trends for the term (set the country, e.g. Morocco, and compare FR/AR spellings): screenshot the chart. |
| **Search-results wall** | "there are hundreds of articles/videos about…" | Screenshot a results page (news search or YouTube search). Use sparingly. |
| **Portraits** | introduces a person | Commons/official photo via `media-search`/`ra stage`, or a clean frame from an interview clip. |
| **Archival photo / footage** | goes into history | `media-search` (Commons, LoC, archive.org, NASA…), national archives, Gallica, `ra clip` on archive films. |
| **Product / place / object shots** | names a concrete thing | Official press kits, Commons, stock (`--kind image|video`). |
| **Timeline** | many dates in a row | MAKE. Collect the dates and sources in the research notes' Timeline table. |
| **Mood b-roll** | abstract, transitional, emotional lines | Stock (`media-search --kind video`). Concrete nouns plus a setting. |

## How to think about it
- **During research (`/research`):** for each sub-question, note **visual opportunities** under "Visual ideas" in research_notes, and capture the **cheap and strong** ones as you meet them: a striking headline, the official post, the viral reaction, the diagram in the report. This is the "nice to have" pile the script will draw from. Don't hunt b-roll yet.
- **After the script (`/fetch-assets`):** for each beat, start from the evidence it needs, then ask whether one item from this menu would make it *more* convincing or vivid (a montage, a reaction, a diagram, a before/after). Add those as SHOULD/NICE alternates. Aim for variety: avoid five headlines in a row when a post, a map or a document close-up would break the rhythm.
- **Language:** collect visuals in the languages of the story (`ra guide languages`). A Darija comment section or an Arabic headline next to a French one says "this is a Moroccan story" instantly.
- **Quality over quantity:** every item still passes `ra guide quality-gate`. Five strong visuals beat twenty weak ones.

## Social media specifics
- **Authenticity:** check that it's the real account (verified or official, consistent history), not a parody or impersonator, and not a screenshot of a screenshot. Find the original post rather than a repost.
- **Context:** date visible. Note the engagement numbers and whether the post was later deleted or edited (use the Wayback Machine or archive.today if it was).
- **Private individuals:** ordinary people's posts and comments can be shown to illustrate public opinion, but note `private individual: blur name/avatar` in `--notes` so the editor can anonymise them. Public figures and official accounts don't need this.
- **Logins:** if a platform still walls the post, log it as MANUAL with the exact URL.
