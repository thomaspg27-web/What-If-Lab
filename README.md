# What If Lab: a hands-free faceless channel

Three times a day (9 AM, 1 PM and 7 PM Eastern) a team of bots makes a ~50 second animated "What if...?" science video. It posts the video to YouTube Shorts and TikTok, and to Instagram Reels if you turn that on. It also texts you the video on Telegram. You never have to touch it.

| Bot | Runs on | Job |
|---|---|---|
| Trend Scout | Grok + live X/web search | Once a day, finds what is blowing up in the niche and ranks 15 ideas |
| Reel Scout | Apify + ElevenLabs Scribe + Grok vision | Once a day, watches reels you send (Telegram) and @pubity/@luxury outliers, writes state/reel-playbook.md (eval-checked) for the Writer and Checker |
| Writer | Claude (daily task on your Claude plan) | Writes that day's 3 scripts into `queue/`, each with a 2-second hook, title and hashtags |
| Checker | Claude (same daily task) | Fact-checks and policy-checks every script before it is queued |
| Voice | Grok TTS | Narration with word-level timing |
| Animator | Grok Imagine | One image per scene, and the opening scene as a moving clip |
| Editor | ffmpeg | Zoom motion, karaoke captions, music, 1080x1920 |
| Poster | YouTube Data API + Instagram Graph API (free) | Posts straight to each platform, AI label on |
| Manager | Telegram | Sends you each video. Text it `/pause`, `/resume`, `/topic <idea>` or `/status` |

All of it runs on GitHub Actions, so your computer can be off.

## Monthly cost at 3 videos a day (~90 videos)

| Item | Cost |
|---|---|
| Grok (scout, voice, images, opening clip) | ~$55 |
| Claude (scripts) | $0, uses your existing Claude plan |
| Posting (YouTube + Instagram own APIs) | free |
| GitHub Actions, Telegram | free |
| **Total** | **~$79/mo** |

Set `hook_clip: false` in `config.yaml` to save about $38 a month. The opening scene then becomes a moving still instead of a video clip.

## One-time setup (about 30 minutes)

Each value in `CAPS` goes into GitHub under **Settings > Secrets and variables > Actions**. Never paste them anywhere else.

1. **Grok**: console.x.ai > API Keys. Add about $60 of credit and turn on auto top-up. -> `XAI_API_KEY`
2. **Claude**: nothing to buy. A daily scheduled task in your Claude project writes the scripts. If the queue ever runs dry, Grok writes a backup script so posting never stops. (Optional: add `ANTHROPIC_API_KEY` to have the Claude API write the backups instead.)
3. **Social accounts**: create a YouTube channel and a TikTok account (and Instagram if you want it) named "What If Lab" or your own name.
4. **Posting**: free, straight through each platform's own API. See "Free direct posting" below.
5. **Telegram**: in Telegram, message @BotFather and send `/newbot` to get the token -> `TELEGRAM_BOT_TOKEN`. Then send your new bot "hi" so it knows who you are (no chat ID needed).
6. **GitHub**: put this folder in a private repo and add the secrets above.
7. **First test**: go to Actions > "Make and post a video" > Run workflow. In about 10 minutes the video arrives on Telegram and goes live.

## Free direct posting (`publish.service: direct`)

**YouTube** (YouTube Data API, about 6 uploads a day free):
run `python youtube_auth.py` once on your computer (steps are at the top of that file) ->
`YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`. Publish the Google consent screen to
"In production" or the token dies after 7 days. New Google projects upload as **private** until
YouTube's free API audit is approved ([form](https://support.google.com/youtube/contact/yt_api_form));
keep `publish.youtube: false` until then.

**Instagram** (Graph API, 100 posts a day free): the account must be Professional (Creator or
Business) and linked to a Facebook Page. Run `python tools/instagram_auth.py` (steps at the top
of that file) -> `IG_USER_ID`, `IG_PAGE_ID`, `IG_ACCESS_TOKEN`. The Page token doesn't expire.
Reels upload straight from the file. Carousel slides are put on the Page as unpublished photos
for a moment (Instagram needs a link to fetch), then deleted. The API takes at most 10 slides,
so the places carousel becomes cover + 4 places and the spotlight cover + 9 photos.

**TikTok** stays off (`publish.tiktok: false`): its free API keeps posts private until TikTok audits the app.

Each platform posts on its own: if one fails, the others still go out and Telegram says what failed.
`publish.service: uploadpost` switches back to Upload-Post.

## Settings (`config.yaml`)

- `channel.niche`: change the niche and every future video follows it.
- `video.voice_id`, `image_style`, `target_seconds`: the look and sound.
- `channel.format` and `mascot`: the Dummy brand (script shape and the recurring character).
- `publish.instagram: true`: also post Reels.
- Posting times are set in `.github/workflows/post.yml` (cron uses UTC).
- Drop royalty-free `.mp3` files into `assets/music/` for background music.
- `mode: free` switches to the $0 version: queued Claude scripts, a free voice and Pexels stock clips.

## Run on your own computer

```bash
pip install -r requirements.txt     # plus ffmpeg (brew install ffmpeg)
python -m autochannel.run --dry-run  # offline test, no keys
python -m autochannel.run --no-post  # real video into out/, not posted
```

## Staying monetizable

YouTube's July 2026 policy stops paying channels that post "generic, repetitive or template-based" AI content. The Trend Scout and Writer change the topic, visuals and structure every video, the Checker blocks inaccurate claims, and AI disclosure is always on. Glance at your Telegram feed now and then, and reply to some comments. Real engagement helps the channel get approved for monetization.

## The bot team

Every run is handled by six bots that hand work to each other (`autochannel/team.py`):

| Bot | Job |
|---|---|
| CEO | Opens each run, sets the brief, approves the script and signs off before anything posts |
| Operations | Health check before each run, times every step, flags slow or failing hand-offs |
| Management | Owner commands from Telegram, the script queue, budget per video |
| Trends | Scans X and the web: science news, world events, and conspiracy theories (turned into "What if it were TRUE?" videos that end on the real evidence) |
| Video Dev | Script + fact check, voice, maps, edit |
| Marketing | Title, hashtags, captions per platform, pinned comment, then posts |

Their messages are saved to `state/team/` after every run, shown as a team report on each
GitHub Actions run page, available in Telegram with `/team`, and shown on the What If Lab HQ dashboard.

### Trends desks
- **News desk** (`autochannel/news.py`, free, no keys): newest videos from free world-news channels on YouTube
  (Al Jazeera, DW, France 24, Sky, WION, ABC Australia, NBC, CBS), world/science/environment news sites,
  and Earth monitors (USGS earthquakes, NASA EONET fires/storms/volcanoes, GDACS disaster alerts,
  NOAA space weather). Every story gets an Earth-impact score; politics, wars and deaths are left out.
- **Social desk** (`autochannel/social.py`): YouTube trending charts and the week's most-viewed
  "What if" Shorts (needs a free `YOUTUBE_API_KEY` secret), plus Grok searching what's trending on TikTok
  and Instagram (twice a day, ~$0.10/day).
- `.github/workflows/trends.yml` refreshes both every 4 hours into `state/trends-board.md`. It never posts.

### Country fact database
`data/countries/` holds one file per country (197): facts, news stories filed by the news desk,
and videos made. Every Trends scan files new stories under the countries they mention and
researches 2 new sourced facts for the countries with the fewest.
