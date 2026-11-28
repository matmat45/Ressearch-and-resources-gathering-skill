# Research method: phases, depth presets, source tiers, verification

## Phases (pre-script)
1. **Brief.** State the core question, a working angle, 3–7 sub-questions (S01…), assumptions to test, and the landscape of existing videos. This is where the checkpoint happens.
2. **Broad sweep.** Wikipedia (mainly for its references list), the top existing YouTube videos on the topic (for coverage, gaps and the interviews and clips they use), and Reddit/forums/podcasts (for angles, controversies and misconceptions). Collect leads, not conclusions.
3. **Deep dive, one sub-question at a time.** Go to primary sources: original reporting, documents, data, filings, court records, papers, first-hand footage and interviews. Trace every important claim back to its origin.
4. **Capture as you go.** When a source contains a usable visual (quote on camera, headline, document page, archival photo, dataset), capture it immediately with `ra`. Links rot and videos get deleted.
5. **Synthesis.** Fill in the research_notes summary, timeline, contradictions, on-screen numbers and open questions. Tidy sources.md. Run `ra sync`.

## Depth presets
| | quick | standard (default) | deep |
|---|---|---|---|
| Sources per sub-question | 3–5 | 5–10 | 10+ |
| Key claim needs | 1 reputable source | 2 independent sources or 1 primary | primary source, plus a cross-check |
| Landscape scan | top 5 videos, titles and descriptions | top 10 videos, transcripts of the 2–3 most relevant | top 10–15, transcripts of the most relevant, note every clip they reuse |
| Evidence assets per section | 1–3 | 3–6 | 6–12 |
| Wayback checks for edited or deleted pages | no | for key articles | always for news coverage |
| Timeline / contradictions sections | if obvious | yes | required, detailed |

## Source tiers (record in sources.md)
- **P (primary):** the original document, dataset, filing, court record, paper, footage, or a first-hand interview or statement.
- **S (secondary):** established news outlets, books, peer-reviewed reviews, reputable explainers that cite their sources.
- **T (tertiary, leads only):** Wikipedia, blogs, Reddit, forums, other YouTube videos, AI summaries. Never cite a T source alone. Use it to find P and S sources.

## Verification rules
- A claim counts as ✅ only with a primary source, or two **independent** secondary sources. Two outlets repeating the same wire story count as one.
- Mark ⚠️ when only one source exists. Mark ❌ when sources conflict or the claim is a known myth, and explain why under Contradictions.
- Numbers: record the value, the date it applies to ("as of"), and the source. Prefer the original dataset over an article that quotes it.
- Quotes: record the exact words, the speaker, the context, and a timestamped link. Never paraphrase inside quotation marks.
- Dates, names and spellings: check against a primary or official source.
- If a page may have changed, find the version from that time with `ra archive find <url> --date YYYYMMDD`.
- Never invent a source, URL, quote, number or timestamp. If you can't find something, write it under Open questions.

## Where to look (by need)
| Need | Go to |
|---|---|
| Original news coverage | The outlet's own archive, Google News, newspapers.com / British Newspaper Archive (may be paid, so log as MANUAL), Wayback Machine |
| Deleted or edited pages, old websites | `ra archive find <url>` (Wayback CDX), archive.today |
| Academic | Google Scholar, Semantic Scholar, arXiv, PubMed, author pages (free copies) |
| Companies | Annual reports, investor presentations, SEC EDGAR (US), Companies House (UK), press release archives |
| Legal and government | CourtListener / PACER, government reports, parliamentary records, FOIA reading rooms, data.gov |
| Data | Our World in Data, World Bank, FRED, IMF, UN data, national statistics offices, Statista (often paid) |
| Interviews, speeches, hearings | YouTube (`ra yt-search`), C-SPAN, conference channels, podcasts |
| Archival film and photos | Internet Archive / Prelinger, British Pathé, AP Archive (paid), Library of Congress, national archives, NASA |
