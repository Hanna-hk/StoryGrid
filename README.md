# StoryGrid (Kleiner & Bold)

**Turn a magazine, brochure, or PDF into a month of ready-to-publish English social media posts.**

StoryGrid takes the print and media files your team already creates—magazines, PDFs (including scanned pages), InDesign IDML exports, text articles, and photos—and prepares social media campaigns for **Instagram, LinkedIn, X, and TikTok**. It finds the strongest stories, writes English captions in each platform's format, crops or generates matching visuals with your brand mark, proposes a posting schedule, reminds you when it is time to post, and can send finished posts straight to your **Discord** channel.

---

## The Idea Behind the Project

Teams with great print publications often lack the time to turn every issue into daily social media content across four different platforms. StoryGrid bridges that gap while keeping **humans in full control**:

- **The tool proposes, you approve.** Every campaign pauses for human review at three checkpoints: **Ideas**, **Posts**, and **Schedule**.
- **Nothing is published behind your back.** StoryGrid never posts directly to Instagram, LinkedIn, X, or TikTok on its own.
- **Built for international print teams.** Even if your magazine is in German or another language, StoryGrid translates everything into English so your social channels stay consistent.
- **Consistent brand look.** Your logo and trademark line (for example `kleiner & bold™`) are automatically stamped onto every social image and TikTok video frame.

---

## How to Use StoryGrid (Step-by-Step)

1. **Set up your brand (optional, one time)**
   Open **Settings → Brand kit** to set your brand name, colors, logo, voice notes, and the trademark text stamped on images and videos.

2. **Upload an issue**
   Open **Editions → New edition** and upload your PDF (scanned or digital), InDesign **IDML** export, text files, or photos (up to 40 files, 200 MB per file).

3. **Open Social campaign**
   Click **Social campaign** on your edition row on the **Editions** page.

4. **Step 1 — Plan & Ideas**
   Choose which platforms you want (**Instagram, LinkedIn, X, TikTok**) and either let StoryGrid decide how many posts the issue is worth or pick a number yourself. Review the proposed story ideas: edit titles/angles, drop ideas you don't want, swap or generate a different picture (**Change / generate picture**), ask for a fresh idea with feedback, and approve the ones you want.

5. **Step 2 — Posts & Review**
   StoryGrid creates one tailored post per idea per platform. For each post you can:
   - Edit the headline on the image, subline, caption, hashtags, or TikTok scene lines.
   - Change or regenerate the picture (or generate an AI video clip for TikTok if configured).
   - Request changes with feedback and regenerate individual posts or all platforms for an idea.
   - **Approve** posts or click **Send to Discord** / **Send all to Discord** to share them to your Discord channel.

6. **Step 3 — Schedule & Reminders**
   StoryGrid builds a suggested schedule—one story per posting day, using typical peak hours for each platform (LinkedIn `08:30`, X `09:30`, Instagram `11:00`, TikTok `18:30`). You can change the start date, stories per week, time zone, or drag/edit individual post times, then click **Approve schedule**.

   Once approved, the **Reminders** screen and **Posting calendar** give you:
   - **In-app & browser notifications** 10 minutes before a post is due (while a browser tab is open).
   - **Add to calendar (`.ics`)** to import every post into Outlook, Apple Calendar, or Google Calendar with 60-minute and 10-minute alarms.
   - **Download posting kit (`.zip`)** containing all images, videos, captions, and a `schedule.csv` ready for bulk-upload tools like Buffer or Hootsuite.
   - **Send all to Discord** / **Send to Discord** buttons and **Mark as posted** tracking.

---

## Platform Formats

| Platform | Media | Size | Caption Limit | Default Post Time |
|---|---|---|---|---|
| **Instagram** | Image | 1080 × 1350 (4:5) | 2,200 chars | 11:00 |
| **LinkedIn** | Image | 1200 × 1200 (1:1) | 3,000 chars | 08:30 |
| **X** | Image | 1600 × 900 (16:9) | 280 chars | 09:30 |
| **TikTok** | MP4 video | 1080 × 1920 (9:16) | 2,200 chars | 18:30 |

---

## Pictures, Video, and Translation

- **Pictures:** StoryGrid prefers real photos extracted from the article itself (from digital PDFs, scanned pages, or uploaded photos). If a story has no usable photo, it can generate an illustration (via OpenAI if configured, or the free Pollinations service), falling back to the magazine page only as a last resort. You can override any image with **Change / generate picture**.
- **TikTok Video:** Builds an animated vertical MP4 video from the article's photos and text scenes. Optionally, with an OpenAI key and `CONTENT_HUB_VIDEO_PROVIDER=sora`, it can generate AI video clips.
- **English Output:** Non-English source material is translated into English. If no translator can be reached when non-English text is detected, the step stops with a clear error rather than publishing untranslated posts.

---

## AI Mode vs. Basic Mode

StoryGrid works both **with** an AI key and **without** one:

| Feature | AI Mode (`GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, or `OPENAI_API_KEY`) | Basic Mode (No AI key) |
|---|---|---|
| **Reading scanned PDFs** | AI vision reads the page images directly | Built-in offline OCR (RapidOCR or Tesseract) |
| **Choosing stories** | AI selects the best stories and explains why | Rule-based headline & text scoring |
| **Translation to English** | Handled directly by the AI (with English safety check) | **DeepL** (if `DEEPL_API_KEY` is set), then Argos (if installed), free Google Translate, or MyMemory *(needs internet)* |
| **Writing captions** | Natural, platform-native copy + feedback rewrites | Clean templates |

> **Note about `DEEPL_API_KEY`:** DeepL is a translation service only—it improves translation quality in Basic Mode, while full AI mode (reading page images and writing/rewriting posts) requires a `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, or `OPENAI_API_KEY`.

---

## Sending Posts to Discord

1. In Discord, open your target channel and go to **Edit Channel → Integrations → Webhooks → New Webhook → Copy Webhook URL**.
2. Open the `.env` file in the main project folder and set:
   ```env
   DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/...
   ```
3. Restart the app.
4. Inside any edition's **Social campaign**, on the **Posts** or **Reminders** screen, click **Send to Discord** on an individual post or **Send all to Discord** at the top right.

Each post is delivered with its caption, hashtags, image, and video (files larger than `DISCORD_MAX_UPLOAD_MB`, default `8` MB, are omitted with a note to download them from the app). Mentions like `@everyone` are automatically neutralized. StoryGrid does not track which posts were already sent to Discord, so clicking send twice posts twice.

---

## Limitations & Important Notes

- **No automatic posting to social networks:** Direct auto-publishing to Instagram, LinkedIn, X, and TikTok requires approved developer/business platform integrations. StoryGrid prepares all assets, supports Discord sharing, reminds you when posts are due, and exports a `.zip` + `schedule.csv` for third-party schedulers (such as Buffer or Hootsuite).
- **In-app reminders require an open browser tab:** Browser pop-ups only trigger while StoryGrid is open. Use **Add to calendar (`.ics`)** for reliable reminders even when your browser is closed.
- **No login or user accounts:** The **Profile / Acting as** selector in the top-right header is only a workflow role toggle (`Editor`, `Art director`, `Publisher`). Do not expose StoryGrid directly to the public internet without placing authentication/access control in front of it.
- **`.indd` InDesign files cannot be opened directly:** `.indd` is a closed binary format. In InDesign, export via **File → Export → Adobe PDF** or **File → Save As → IDML**.
- **Scanned photo detection is automatic/heuristic:** It finds most article photos automatically, though occasionally a crop may miss a photo or include a caption—use **Change / generate picture** whenever you want to adjust it.
- **AI-generated images are illustrations:** Label generated images if readers might mistake them for real photographs of people or events.
- **Keep `.env` private:** Your `.env` file holds secret keys (`DISCORD_WEBHOOK_URL`, AI keys). Never share `.env` or commit it to Git.

---

## Starting the App

### Option 1: Docker (Recommended for non-technical use)
Needs [Docker Desktop](https://www.docker.com/products/docker-desktop/) (on Windows, WSL is also required).

```bash
docker compose up --build
```
Then open **<http://localhost:8080>**. Your database and uploaded files are saved in the `kb-data` Docker volume, and settings in `.env` are loaded automatically.

Or with plain `docker`:
```bash
docker build -t kleiner-bold .
docker run -p 8080:8000 -v kb-data:/data --env-file .env kleiner-bold
```

### Option 2: One-command local script (macOS / Linux / Windows Git Bash)
Needs **Python 3.10+** and **Node.js 18+**.
```bash
./run.sh                # installs dependencies, loads .env, starts backend & frontend, opens browser
./run.sh --no-browser   # start without opening a browser
./run.sh --test         # run backend tests
```
Then open **<http://localhost:5173>**.

### Option 3: Manual start (PowerShell / Terminal)
```powershell
# Terminal 1 — Backend (loads .env automatically on startup)
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# Terminal 2 — Frontend
cd frontend
npm install
npm run dev
```
Then open **<http://localhost:5173>**.

---

## Configuration (`.env`)

All settings are optional environment variables in `.env`:

| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` | Enables AI mode using Google Gemini (default `gemini-3.5-flash-lite`). |
| `ANTHROPIC_API_KEY` | Enables AI mode using Anthropic Claude (checked before OpenAI/Gemini). |
| `OPENAI_API_KEY` | Enables AI mode using OpenAI (default `gpt-4o-mini`) and OpenAI image generation. |
| `CONTENT_HUB_AI_MODEL` | Override the default AI model name for the active provider. |
| `CONTENT_HUB_AI_TIMEOUT` | Seconds to wait for an AI response (default `180`). |
| `DEEPL_API_KEY` | Improves translation to English in Basic Mode (DeepL API Free supported). |
| `CONTENT_HUB_TRANSLATOR` | Force translator: `deepl`, `argos`, `google`, or `mymemory`. |
| `CONTENT_HUB_IMAGE_PROVIDER` | `openai`, `pollinations`, or `off` (default: `openai` if OpenAI key is set, else `pollinations`). |
| `CONTENT_HUB_IMAGE_MODEL` | OpenAI image model (default `gpt-image-1-mini`). |
| `CONTENT_HUB_IMAGE_TIMEOUT` | Seconds to wait for image generation (default `180`). |
| `CONTENT_HUB_VIDEO_PROVIDER` | Set to `sora` for AI TikTok clips (requires `OPENAI_API_KEY`). |
| `CONTENT_HUB_AUTO_GENERATE` | Set to `0` to generate AI pictures only when manually requested. |
| `DISCORD_WEBHOOK_URL` | Discord channel webhook URL to enable **Send to Discord** buttons. |
| `DISCORD_MAX_UPLOAD_MB` | Max total attachment size per Discord message in MB (default `8`). |
| `DISCORD_SEND_DELAY` | Delay in seconds between posts when sending a whole campaign (default `1.0`). |
| `CONTENT_HUB_MAX_UPLOAD_MB` | Maximum upload file size in MB (default `200`). |
| `CONTENT_HUB_PUBLIC_URL` | Base web URL used in newsletter links (e.g. `http://localhost:5173`). |
| `CONTENT_HUB_CORS` | Comma-separated allowed browser origins. |
| `CONTENT_HUB_DB`, `CONTENT_HUB_STORAGE` | Paths for the SQLite database and stored media files. |

---

## Project Structure & Tests

```text
backend/                  FastAPI + SQLite backend
  app/
    routers/              API endpoints (campaign flow, Discord, editions, brands, projects)
    ai.py                 AI provider layer (Anthropic, OpenAI, Gemini)
    campaign_source.py    Extracts pages, text, and photos from PDF, IDML, images, and text
    campaign_ai.py        Story selection and social post generation (AI & Basic modes)
    campaign_render.py    Platform-sized images, trademark stamping, TikTok MP4 rendering
    ocr.py, photos.py     Offline OCR (Tesseract/RapidOCR) and photo detection on scans
    translate.py          English translation pipeline (DeepL, Argos, Google, MyMemory)
    scheduler.py          Schedule generation, .ics calendar with alarms, CSV export
    discord.py            Discord webhook delivery
  tests/                  Pytest suite (uses mock AI and fake Discord server)
frontend/                 React + TypeScript + Vite + Tailwind web app
  src/pages/              Dashboard, Editions, Campaign, Posting calendar, Media library, Settings
  src/components/         Step-by-step campaign screens and shared UI
Dockerfile                Single-container build (frontend + backend)
docker-compose.yml        Docker Compose configuration
run.sh                    One-command local setup and runner
```

To run the backend test suite:
```bash
cd backend
pip install -r requirements-dev.txt
pytest
```
