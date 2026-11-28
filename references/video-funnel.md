# Video funnel: find the exact segment cheaply, then verify visually

Watching full videos is the most expensive thing you can do. Go through the gates in order and drop candidates as early as possible.

## Gate 1: metadata (≈ free)
`ra yt-search "<specific query>" --limit 10` **in each relevant language and spelling** (Darija in Arabic script and Latin, Fusha, French…), then `ra yt-info <url>` for promising hits. It shows the video's language and which caption track will be used.
- Keep: an original source (the outlet or person that recorded it), the right date, plausible length, chapters that match.
- Drop: reaction videos, compilations, re-uploads (find the original instead), AI-voice slop, anything without a clear origin.
- Prefer the **original uploader**. A clip from the network's own channel is better evidence than a re-upload.
- Chapters in `yt-info` often point straight at the right part.

## Gate 2: transcript (cheap)
`ra yt-transcript <url> --grep "keyword|synonym|name"` finds the moment. Then `--range MM:SS-MM:SS` reads around it. The transcript is in the video's own language (auto). Matching ignores case, accents and Arabic letter variants, so put spellings and languages in one pattern.
- **Darija:** auto-captions are often inaccurate. Grep several spellings, use chapters and the description, and treat a hit as a *candidate*. Confirm by listening to the staged segment before quoting.
- Choose the segment: start 1–3s before the first word you need and end 1–2s after the last. Keep it short (default limit 90s).
- Read enough context to make sure the quote isn't cut in a misleading way.
- If there are no captions, look at chapters and the description, or take a short `ra clip` of the likely region and watch it.
- Transcripts are cached and copied to `01_research/transcripts/`, so grep the same video freely.

## Gate 3: visual check (only the segment)
`ra clip <url> --start MM:SS --end MM:SS` downloads **only that segment** to staging and makes a **contact sheet**: one image with a frame every ~2s, labelled with the original video's timestamps.
- Look at the sheet. One image costs far less than watching the clip.
- Check: is the right person or subject on screen? Is the speaker visible when the quote happens? Any burned-in logos, watermarks, subtitles, or "reaction" overlays? Is the picture quality usable (≥720p, not a phone filming a TV)? Is there a better shot just before or after?
- **Watch the clip file natively** only when the sheet can't answer the question: motion or gestures matter, lip-sync or audio quality matters, or you need to confirm *which* of several speakers is talking. Watch the staged segment, never the whole video.
- If the shot is wrong, run `ra discard <file>` and try the next candidate, or adjust the timestamps and clip again.

## Gate 4: judge, then keep or discard
Judge the segment against `ra guide quality-gate`: is it relevant, authentic, accurate and usable, with rights recorded? Then save it:
`ra save <staged.mp4> --type clip --section S02 --desc "ceo-denies-fraud" --source-name CNBC --license "fair-use candidate (CNBC)" --verified sheet --confirms "CEO on camera says 'nobody saw it coming' at 12:41, face visible, 1080p, no overlays"`
The time in/out, the timestamped link and the video title are filled in automatically from the staged clip. The file is uploaded to Drive and deleted locally. `ra save` refuses the save without `--verified`, a specific `--confirms`, a licence and a source.

## Other platforms
`ra clip` works with anything yt-dlp supports: archive.org films, Vimeo, C-SPAN, X/Twitter, many news sites. For long archive.org films, find the moment through the item's description or a coarse `ra clip` plus contact sheet, then clip precisely.

## When a download fails
Run `ra update` (YouTube changes often), then retry once. If it still fails, log it as MANUAL so nothing is lost:
`ra save --type clip --status manual --section S02 --desc "..." --source-url "<url>&t=754s" --in 12:34 --out 13:10 --notes "download failed: <reason>"`
A MANUAL row holds no file. It's a precise pointer for the human, so it still needs the exact link, timestamps and a reason.
