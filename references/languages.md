# Languages: research where the knowledge actually lives

You research like a multilingual human researcher at a PC. For each topic, and for each sub-question, decide **which languages the best evidence is written or spoken in**, then search in those languages. That might be one language or several. Never default to English just because it's easiest.

Configured pool: `ra config get languages` (default: darija, fusha, fr, en). The user can add others (es, amazigh…). Record the decision in the brief's **Language plan**, with one reason per sub-question.

## Deciding (Moroccan / Maghreb topics)
These are rules of thumb, not a fixed list. Think about who produced the knowledge and who talks about it.

| Topic kind | Usually needs | Why |
|---|---|---|
| Politics, institutions, laws, public policy | **Fusha + French**, then Darija for public reaction | Official texts and parliament are in Arabic (often French too). Business and political press is split FR/AR. Reactions happen in Darija. |
| Economy, companies, banking, real estate | **French** first, then Fusha, then English for international view | Business press, company reports, regulators and statistics are often French-first. |
| Protectorate / colonial era (1912–1956), Rif war | **French + Spanish (north) + Fusha**, English academic | French and Spanish colonial archives and press, nationalist-movement writing in Arabic. |
| Pre-colonial history, dynasties, religion, Islamic law | **Fusha** first (primary texts, chronicles), then French and English scholarship | Primary sources are Arabic. Much modern scholarship is in French and English. |
| Society, everyday life, social media trends, scandals, pop culture, football | **Darija** (social media, YouTube, podcasts, comments) + Fusha/French press | The story often starts in Darija. The press reports it afterwards. |
| Amazigh culture and language | **Amazigh/Tamazight + French + Fusha** | IRCAM and Amazigh activists publish across these. |
| Moroccan diaspora, migration | **French, Spanish, Dutch/English**, + Darija | Host-country press and research. |
| Global / science / tech topics with a Moroccan angle | **English** for the global facts, then French/Fusha/Darija for the local angle | The best global sources are mostly English. The local story is not. |

If you're unsure, run a quick probe search in each pooled language and see where the substantive sources are.

## Searching well in each language
Build a **Search terms & spellings** table in the brief before deep research, and grow it as you go:
- **Fusha:** the formal term plus common variants, with and without "ال". Search by the official name of laws and institutions (e.g. مدونة الأسرة).
- **Darija:** Arabic script (الحكومة، الدراري) **and** Latin/Arabizi with numbers (l7okouma, drari, 3ayla, 9raya). Spelling varies, so try several.
- **French:** the Moroccan-French usage (e.g. « Moudawana », « makhzen », « HCP », « RAMED »), with and without accents.
- **Names:** every transliteration (Mohammed / Mohamed / Mohamad / محمد; Ouarzazate / ورزازات; Casablanca / الدار البيضاء / Casa / Dar lbida).
- **Dates:** Arabic sources may use the Hijri calendar. Convert, and note both.

`ra yt-transcript --grep` and PDF `--find` already ignore case, French accents, Arabic vowel marks and letter variants (أ/إ/آ/ا, ة/ه, ى/ي, Arabic-Indic digits). Put spellings and languages in one pattern: `--grep 'الحكومة|l7o[ck]ouma|gouvernement'`.

## Where to look (starting points, never limits)
Use your own web search and browser freely. Any public site, archive, PDF, video, forum or social post is fair game, under the source-tier rules in `ra guide method`. Some starting points:
- **Moroccan press:** in French and Arabic editions (and some English: Hespress English, Morocco World News). Le360, Médias24, TelQuel, Le Desk, L'Economiste, Le Matin, Yabiladi, H24info, Hespress, Alyaoum24, Al Akhbar, Assabah, Al3omk… plus MAP (the state news agency, in several languages).
- **Official and statistics:** Bulletin officiel (SGG, Arabic and French), parliament records (both chambers), HCP (statistics), Bank Al-Maghrib, ministries, Cour des comptes reports, CESE opinions, court decisions.
- **Archives and libraries:** Archives du Maroc, BNRM (national library), Gallica (BnF: protectorate-era French press and books), Spanish digital archives for the northern zone, the Internet Archive.
- **Academic:** Google Scholar, Persée and Cairn.info (French), theses.fr, HAL, university repositories. Arabic academic databases are often paid, so log them as MANUAL.
- **Public voice (Darija):** YouTube channels and podcasts, TikTok, Facebook pages and groups, Instagram, X, r/Morocco, comment sections. These are tier T: great for what people say and feel, and for leads, never enough alone for a factual claim.
- **Foreign coverage:** French (Le Monde, Jeune Afrique, RFI, France 24), Spanish (El País…) and English international press. Useful context, but check whether it relies on Moroccan sources you can read directly.

## Credibility across languages
- Outlets differ in editorial line, ownership and closeness to the authorities. For anything contested, cross-check across outlets with **different lines** and across **languages**.
- The same MAP dispatch or press release republished by ten outlets, in Arabic and French, is **one** source.
- Official statements prove what was *said*, not necessarily what *happened*. Look for data, documents, or independent reporting.
- Note in sources.md the language of each source (Lang column).

## Quotes and translation
- Keep every quote **verbatim in its original language** (Darija, Fusha, French…), then give a translation in the notes language. Never put translated words inside quotation marks as if they were the original.
- Mark machine translations as `(trad. IA)` / `(AI translation)`. Mark anything uncertain with ⚠️ for the creator to check. Darija in particular: slang, irony, regional words.
- Darija speech: YouTube auto-captions are often wrong for Darija. Find candidate moments through chapters, the description, and grepping several spellings. Then **listen to the staged segment** (`ra clip`, watch/listen natively) before quoting it. Save with `--verified watched` or `listened`, and put the exact words you heard in `--confirms`.

## Notes language
Write the brief, research notes and shot list in `ra config get notes_language`. With `auto`, use the language the user writes to you in. Quotes stay in their original language either way.
