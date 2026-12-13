# Media Extraction — long video → transcript → short summary

*The front-end to `processing-pipeline.md`. Get the words out of any video/audio, then run the digest
motion to compress. Use case: a 90-minute talk you don't have 90 minutes for — pull the transcript in
seconds, digest it into a one-page summary.*

## TL;DR — the fast path (YouTube, has free auto-subs)

```bash
# 1. Grab the transcript — no download, no Whisper, free, instant:
yt-dlp --write-auto-sub --sub-lang en --skip-download --convert-subs srt -o "tmp/transcript" "URL"
# → tmp/transcript.en.srt  (the full spoken text, timestamped)

# 2. Feed that file to the DIGEST motion in processing-pipeline.md → short summary.
```

That's it for YouTube. The rest of this file is the other platforms + the gotchas.

---

## The tool: yt-dlp (not a YouTube tool)

A universal media-acquisition tool for **~1,872 sites** — TikTok, Instagram (posts/reels), X/Twitter,
Facebook, Reddit, Twitch, Vimeo, SoundCloud, and more (`yt-dlp --list-extractors`). **Reflex: any
video/audio on any platform → reach for yt-dlp first.**

Install: `pip install yt-dlp` (or `brew install yt-dlp` / `winget install yt-dlp`). Keep it updated
(`yt-dlp -U`) — sites change, the tool chases them.

## A video carries content in THREE layers — each needs a different tool

For full recovery (especially how-to / recipe / dense reels), **merge all three**:

1. **Typed caption / metadata** (what the poster wrote) — free, no download, every platform:
   ```bash
   yt-dlp --dump-json --no-warnings "URL" | python -c "import json,sys;j=json.load(sys.stdin);print(j['uploader'],'::',j.get('description',''))"
   ```
2. **Voiceover** (spoken words) — audio → Whisper (below). **Gotcha:** many reels have NO voiceover —
   music-only clips make Whisper return silence (`"You"`) or transcribe the *song lyrics*. Audio→Whisper
   only helps when someone actually talks (talking-heads, explainers, podcasts, most YouTube).
3. **On-screen text** (burned-in overlays — often the real content of a music reel):
   ```bash
   yt-dlp -o "tmp/vid.%(ext)s" "URL"
   ffmpeg -i tmp/vid.mp4 -vf "fps=1/2.5" tmp/frames/f%02d.png   # one frame every 2.5s
   ```
   Then **read the frames with Claude's native vision** — no OCR tool needed.

## The universal transcript recipe

```bash
# YouTube → real auto-subs exist; grab directly, no Whisper, free:
yt-dlp --write-auto-sub --sub-lang en --skip-download --convert-subs srt -o "tmp/transcript" "URL"

# TikTok / Instagram / most others → no sub track, so audio → Whisper:
yt-dlp -x --audio-format mp3 -o "tmp/clip.%(ext)s" "URL"
whisper "tmp/clip.mp3" --model small --output_format txt --output_dir tmp/

yt-dlp -F "URL"   # list available formats if you need a specific one
```

## Whisper (local transcription — when there's no sub track)

Install: `pip install -U openai-whisper` + **ffmpeg** (`winget install ffmpeg` / `brew install
ffmpeg` / `apt install ffmpeg`).

```bash
# Windows needs the encoding fix; mac/Linux drop the PYTHONIOENCODING prefix:
PYTHONIOENCODING=utf-8 whisper "tmp/clip.mp3" --model medium --output_dir "tmp/" --output_format txt --language en --verbose False
```
- **Models:** tiny · base · small · medium · large (larger = more accurate + slower). `small` is the
  fast default; `medium` when accuracy matters.
- **Output:** `.txt` (text) + `.json` (timestamps) + `.srt` (subtitles).
- It's CPU-heavy on long audio — `small` on a 90-min file is minutes, not seconds. Prefer the free
  auto-sub path whenever the platform has one.

## The full chain (what "compress a long video" actually is)

```
URL ──yt-dlp──▶ transcript (.srt/.txt)  ──┐
                                          ├─▶ processing-pipeline.md  ──▶ short summary
caption (--dump-json) ────────────────────┤      (DIGEST motion:
frames (ffmpeg → vision) ─────────────────┘       lens → decompose →
                                                  cross-link → synthesize →
                                                  audit → short render)
```

The extraction gets you a faithful, complete source. The **digest motion** is what turns it into a
short summary *without* the gist-collapse — don't skip it and ask for a one-line summary off the raw
transcript; decompose first, then render short. For a quick gist a direct summary is fine; for anything
you'll rely on, run the pipeline.

*All commands are platform-agnostic except the Whisper encoding prefix (Windows only). Paths shown use
`tmp/` — point them wherever. If a download 403s, `yt-dlp -U` first; sites move.*
