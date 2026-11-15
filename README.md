# Content Hub × kleiner & bold: print in, social media out

Upload a magazine, brochure, InDesign file or photos. The app reads every page (scans too), proposes which stories are worth posting, writes English posts for Instagram, LinkedIn, X and TikTok in the right sizes, plans when to post them and reminds you when it is time.

## The 7 steps, and where they are in the app

| Brief | In the app |
|---|---|
| 1. Input data | **New edition** → drop PDF (scans work), IDML, text or photos (up to 200 MB per file, 40 files) |
| 2. AI proposes how many posts + topics, waits for approval | **Plan** → "let the AI decide" or "exactly N posts", pick platforms → **Ideas**: approve / drop / edit / change picture / "Other idea" with feedback / regenerate all with feedback |
| 3. Generates posts / videos per platform | Instagram 1080×1350 (4:5), LinkedIn 1200×1200 (1:1), X 1600×900 (16:9), TikTok 1080×1920 MP4 video (9:16), each with its own caption + hashtags |
| 4. User accepts or gives feedback | **Posts**: per post approve, edit text (picture is redrawn), "needs changes", regenerate with feedback; or regenerate all platforms of one idea |
| 5. Posting schedule | Built automatically: one story per day, mid-week first, LinkedIn 08:30, X 09:30, Instagram 11:00, TikTok 18:30 |
| 6. User accepts or changes dates | **Schedule**: move any post (date + time), change start date, stories per week, time zone → Approve |
| 7. Save + remind | **Reminders** + **Posting calendar**: in-app pop-up and browser notification when a post is due, calendar file (.ics) with alarms 60 and 10 min before, "Mark as posted", ZIP posting kit (all media, captions, `schedule.csv`) |

Every image and every video frame carries the **trademark line** (Settings → Brand kit → "Trademark line", e.g. `kleiner & bold™`) plus the logo if one is uploaded.

### All output is English (guaranteed)
Every text that can end up in a post (ideas, facts, captions, video text, the issue label, picture prompts) goes through a translation check. If the source is German (or another language), it is translated. **If no translator can be reached, the step stops with a clear error. It never produces German posts.**

| Mode | Who translates |
|---|---|
| AI key set | The AI writes English directly; a safety net re-translates anything that is still not English |
| No AI key | DeepL (if `DEEPL_API_KEY`, free tier 500,000 characters/month) → Argos (offline, if installed) → Google Translate (free, no key) → MyMemory (free) |

Scanned pages are now read **column by column**. Before, the OCR read straight across the page and mixed the columns into nonsense, which is why the earlier translation looked broken.

### Pictures and video
For every post idea the picture is chosen in this order:
1. **A photo from the article itself.** The app finds the photos *inside* scanned pages and cuts them out (11 photos found in the 30-page HTW magazine). In digital PDFs it uses the embedded photos; uploaded photos are used as they are.
2. **A newly generated picture** when the story has no photo (OpenAI GPT Image with an OpenAI key, otherwise the free Pollinations service).
3. The whole magazine page only as a last resort, or if you pick it.

"Change picture" (on every idea and every post) lets you choose any article photo, **generate a new picture from your own description** (any language; it is translated first), or use a whole page.

**TikTok video:**
* **Default:** an animated video built from the article's photos plus a generated picture, one scene per text line.
* **With `CONTENT_HUB_VIDEO_PROVIDER=sora` and an OpenAI key:** "Generate AI video clip" creates a real AI video (OpenAI Sora, paid per second). Text scenes and the trademark are laid over it, and its soundtrack is kept.

Landscape posts (X) with portrait photos use a side-by-side layout instead of cutting off heads.

The existing print PDF / newsletter / approval workflow is unchanged and still reachable via "Print & newsletter".

## Running it (Windows, PowerShell)

**Backend**
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# AI key: one of the two (Claude recommended, it reads German scans very well)
$env:ANTHROPIC_API_KEY = "sk-ant-..."
# $env:OPENAI_API_KEY = "sk-..."
uvicorn app.main:app --reload --port 8000
```
**Frontend** (second terminal)
```powershell
cd frontend
npm install
npm run dev
```
Open http://localhost:5173.

On macOS/Linux use `source .venv/bin/activate` and `export ANTHROPIC_API_KEY=...`.

### All settings (environment variables)
| Variable | What it does |
|---|---|
| `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` | AI mode (reads scans, picks stories, writes copy). With OpenAI it also enables GPT Image pictures |
| `DEEPL_API_KEY` | Best-quality translation in basic mode (free key at deepl.com) |
| `CONTENT_HUB_TRANSLATOR` | Force `deepl`, `argos`, `google` or `mymemory` |
| `CONTENT_HUB_IMAGE_PROVIDER` | `openai`, `pollinations` or `off` (default: openai if key, else pollinations) |
| `CONTENT_HUB_IMAGE_MODEL` | OpenAI image model, default `gpt-image-1-mini` (OpenAI requires organisation verification for GPT Image) |
| `CONTENT_HUB_VIDEO_PROVIDER=sora` | Enables AI video clips (needs `OPENAI_API_KEY`); `CONTENT_HUB_VIDEO_MODEL` default `sora-2` |
| `CONTENT_HUB_AUTO_GENERATE=0` | Don't generate pictures automatically (only on request) |
| `CONTENT_HUB_AI_MODEL` | Override the text model |

### AI mode vs basic mode
* **With a key** (`ANTHROPIC_API_KEY` or `OPENAI_API_KEY`): the AI looks at the page images, so scanned magazines work. It translates to English, picks the stories, writes native copy per platform and can crop the best photo from a page. Optional: `CONTENT_HUB_AI_MODEL` to choose another model.
* **Without a key** (basic mode): still works, but needs internet for translation and pictures. Scanned pages are read with OCR (RapidOCR installs with `pip`; Tesseract with German data is used instead if installed), stories are found by their big headlines, text is translated with the free translators above, and captions come from templates. Pollinations' free tier is slow (about 1 picture per 15 seconds) and may add a small watermark.

Cost per 30-page magazine in AI mode is roughly one big request (all pages) plus one request per post idea. Check your provider's current prices.

### Tests
```powershell
cd backend
pip install -r requirements-dev.txt
pytest
```
18 tests: the original 12 plus the full 7-step flow, the AI path (fake AI), IDML/INDD, "German never reaches a post", "no translator → clear error", picture generation, and photo detection.

## What changed in the code

**Backend (FastAPI)**
* `app/ai.py`: Claude / OpenAI client (vision + JSON), switched by environment variable
* `app/ocr.py`: optional offline OCR (Tesseract or RapidOCR), column-aware reading order
* `app/translate.py`: the English guarantee (DeepL / Argos / Google / MyMemory chain + language detection)
* `app/photos.py`: finds and cuts out the photos inside scanned pages
* `app/imagegen.py`: new pictures (OpenAI GPT Image / Pollinations) and AI video clips (OpenAI Sora)
* `app/campaign_source.py`: turns PDFs (page renders, text, embedded photos), photos, text and IDML into "source pages"; language detection
* `app/campaign_ai.py`: step 2 (ideas) and step 3 (copy), each with an AI path and an offline path; platform rules and character limits
* `app/campaign_render.py`: platform-sized images (photo or "magazine page" style), TikTok MP4 (zoom + text scenes), trademark stamp
* `app/scheduler.py`: best-time schedule, .ics calendar with alarms, CSV for bulk upload tools
* `app/routers/campaign.py`: all campaign endpoints, background jobs with progress
* `app/idml.py`: reads InDesign IDML; `.indd` gets a clear "export as PDF or IDML" message (only InDesign itself can open .indd)
* `models.py`: new tables `campaigns`, `source_pages`, `post_ideas`, `social_posts`; `brands.trademark` (added automatically to existing databases)
* Upload limit 25 MB → 200 MB (`CONTENT_HUB_MAX_UPLOAD_MB`), SQLite WAL mode

**Frontend (React)**
* `pages/Campaign.tsx` + `components/campaign/*`: the step-by-step flow
* `pages/PostingCalendar.tsx`: all scheduled posts, "due now", mark as posted, calendar download
* `reminders.ts`: checks every minute, toast + browser notification, badge in the sidebar
* Settings: AI status + trademark line; links to the campaign from the editions list and the edition workspace
* Fixed: picking files with "click to browse" in the upload dialog attached nothing (only drag & drop worked)

## Limits to be honest about in the presentation
* The app does not post by itself. That needs each platform's API with an approved developer app, or a scheduler like Buffer (see below). It reminds you instead.
* Basic mode (no AI key) translates with free services and writes template captions. The AI mode is the real product.
* Photo detection in scans is a heuristic. It finds most photos, but now and then it misses one or includes part of a caption. You can always pick another picture.
* AI pictures are illustrations, not documentation: label them if your audience could mistake them for real photos of the people or places in the article.
* Login and user accounts are still the demo "Acting as" switch from the original code.

---

## Presentation talking points

### Full automation with Buffer (or similar)
* Buffer publishes to Instagram, LinkedIn, X, TikTok and more at scheduled times. Pricing (Buffer's pricing page, Nov 2026): **Essentials $6 per channel/month** ($5 billed yearly), **Team $12 per channel/month** ($10 yearly; adds unlimited users and approval workflows). Free plan: 3 channels, 10 queued posts each.
* Our 4 platforms: **$24/month on Essentials**, **$48/month on Team**. That's about the cost of one or two hours of a working student per month. In exchange, the whole "copy, download, open app, paste, post" routine disappears.
* How it plugs in: Buffer has an API (Essentials includes API keys). After step 6, instead of creating reminders, the app sends each approved post (media + caption + time) to the matching Buffer channel. The schedule we already compute becomes Buffer's queue. Until that is built, `schedule.csv` in the posting kit is the hand-over.
* Alternatives to mention: Hootsuite, Later, Metricool, or the native Meta Business Suite (Instagram/Facebook only, free).

### How we would implement it at kleiner & bold (or a university)
1. **Pilot** with one publication they already have (e.g. the latest customer magazine): run it through the tool, compare the time against the current manual process.
2. **Brand setup once**: colours, logo, trademark line, tone of voice.
3. **Human in the loop stays**: the AI proposes, people approve at three points (ideas, posts, schedule). Nobody loses control over what is published.
4. **Connect a scheduler** (Buffer) after the pilot, so approved posts publish themselves.
5. **Measure**: time per issue, number of posts per issue, reach and engagement before vs after.

### Why it's worth changing
* **Content already exists and is under-used**: a 30-page magazine holds 5–10 posts that are usually never made. The work (research, photos, interviews) is already paid for.
* **Time**: reading, picking, translating, resizing for 4 formats and writing 4 captions per story is hours of work per issue. Here it's minutes plus review.
* **Consistency**: every post is on-brand (colours, logo, ™) and in the right size for each platform. No more stretched or cropped images.
* **Reach in English**: international audiences, students and partners, without a translator per post.
* **Regular posting**: a schedule at good times keeps channels alive between print issues, which platforms reward with reach.
* **Low risk**: nothing is published without approval; it runs on top of existing tools; it's cheap to try.
* **Common objections and answers**: "AI makes mistakes" → humans approve every step, and the AI is told never to invent facts. "We already have a social media person" → they get their time back for community work and strategy. "Data protection" → only already-published material is processed, and with API use the provider does not train on the data (check the provider's terms for the contract).
