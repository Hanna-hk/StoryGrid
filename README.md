# StoryGrid

**Turn a magazine into a month of social media posts.**

StoryGrid reads the media an organisation already has (magazines, brochures, PDFs, InDesign exports, photos) and prepares the social media posts for it. It proposes which stories are worth posting, writes English posts for **Instagram, LinkedIn, X and TikTok** at each platform's native size, plans when to post them, and reminds you when it is time. Built for **Kleiner & Bold**, and for any company or university with print material and little time for social media.

The AI proposes and people approve, at three points: the ideas, the posts and the schedule. Nothing is published without a human decision, and the app never posts on its own.

## How it works

| Step | What happens | Where in the app |
|---|---|---|
| 1. Input | Upload a magazine PDF (scans work), an InDesign **IDML** export, text or photos. Up to 200 MB per file and 40 files. | **New edition** |
| 2. Ideas | The AI decides how many posts are worth making (or you choose N) and which stories. It waits for your approval. You can edit, drop, ask for "another idea" with feedback, or regenerate. | **Plan**, then **Ideas** |
| 3. Posts | One post per idea per platform: image or video, caption and hashtags, all in English, in the right size. | **Posts** |
| 4. Review | Approve each post, edit the text (the picture is redrawn), request changes, or regenerate with feedback. | **Posts** |
| 5. Schedule | A schedule is built automatically: one story per day, with a default time for each platform. | **Schedule** |
| 6. Adjust | Move any post to another date or time, change the start date, posts per week or time zone, then approve. | **Schedule** |
| 7. Remind | An in-app pop-up and browser notification when a post is due, a calendar file with alarms, "Mark as posted", and a ZIP posting kit with all media and captions. | **Reminders**, **Posting calendar** |

Every image and video frame carries your **trademark line** (for example `kleiner & bold™`) and your logo, if you uploaded one. Set it in *Settings, then Brand kit*.

### Platform formats

| Platform | Output | Size | Caption limit | Default post time |
|---|---|---|---|---|
| Instagram | Image | 1080 x 1350 (4:5) | 2,200 | 11:00 |
| LinkedIn | Image | 1200 x 1200 (1:1) | 3,000 | 08:30 |
| X | Image | 1600 x 900 (16:9) | 280 | 09:30 |
| TikTok | MP4 video | 1080 x 1920 (9:16) | 2,200 | 18:30 |

### Everything is English
Every text that can reach a post goes through a translation check. If the source is German or another language it is translated, and **if no translator can be reached the step stops with a clear error instead of producing posts in the wrong language.**

### Pictures and video
1. **A photo from the article itself.** Photos are found inside scanned pages and cut out, or taken from digital PDFs. Uploaded photos are used as they are.
2. **A generated picture** when a story has no photo (OpenAI image model with an OpenAI key, otherwise the free Pollinations service).
3. The whole magazine page, only as a last resort or when you choose it.

"Change picture" on every idea and post lets you pick another article photo, describe a new picture in your own words, or use a whole page. The TikTok video is an animated video built from the article's photos, one scene per text line. With an OpenAI key and `CONTENT_HUB_VIDEO_PROVIDER=sora`, you can generate a real AI clip instead (paid per second).

## Quick start

### Option A: Docker (one image, one command)
Needs only [Docker Desktop](https://www.docker.com/products/docker-desktop/). On Windows, Docker Desktop also needs WSL (`wsl --install` in an administrator PowerShell, then restart).

```bash
docker build -t storygrid .
docker run -p 8080:8000 -v storygrid-data:/data storygrid
```
Open <http://localhost:8080>. The first build takes several minutes (the OCR libraries are large). Your database and files are kept in the `storygrid-data` volume. To pass settings, copy `.env.example` to `.env` and add `--env-file .env` to the `docker run` line. To share the built image with someone who has Docker:

```bash
docker save -o storygrid-image.tar storygrid        # send this file
docker load -i storygrid-image.tar                  # on the other computer
```

### Option B: one script (macOS, Linux, Windows with Git Bash)
Needs Python 3.10+ and Node.js 18+.
```bash
./run.sh                # installs what is missing, starts backend and frontend, opens the browser
./run.sh --test         # run the tests instead
./run.sh --no-browser   # start without opening a browser
```
Put settings in a `.env` file next to the script (see `.env.example`). Stop with Ctrl+C.

### Option C: manual
```powershell
# Backend (terminal 1)
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# Frontend (terminal 2)
cd frontend
npm install
npm run dev
```
Open <http://localhost:5173>.

## AI mode and basic mode

| | With an AI key | Without a key (basic mode) |
|---|---|---|
| Reading scans | The AI looks at the page images, so scans work well | OCR (RapidOCR, or Tesseract if installed), read column by column |
| Choosing stories | The AI picks stories and explains why | Stories are found by their big headlines and scored with rules |
| Translation | The AI writes English directly, with a safety-net check | DeepL (if a key is set), then Argos (if installed), Google Translate (free), MyMemory (free). **Needs internet.** |
| Captions | Written natively per platform | Templates |

Set `ANTHROPIC_API_KEY` (recommended) or `OPENAI_API_KEY` to turn AI mode on. Basic mode works, but AI mode is the real product. Cost in AI mode is roughly one large request per magazine plus one per post idea; check your provider's current prices.

## Configuration

Settings are environment variables. All are optional.

| Variable | Purpose |
|---|---|
| `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` | Turn on AI mode. An OpenAI key also enables generated pictures. |
| `CONTENT_HUB_AI_MODEL` | Use a different text model. |
| `CONTENT_HUB_AI_TIMEOUT` | Seconds to wait for the AI (default 180). |
| `DEEPL_API_KEY` | Best translation quality in basic mode (free tier available). |
| `CONTENT_HUB_TRANSLATOR` | Force `deepl`, `argos`, `google` or `mymemory`. |
| `CONTENT_HUB_IMAGE_PROVIDER` | `openai`, `pollinations` or `off`. Default is `openai` with a key, otherwise `pollinations`. |
| `CONTENT_HUB_IMAGE_MODEL` | OpenAI image model (default `gpt-image-1-mini`). |
| `CONTENT_HUB_IMAGE_TIMEOUT` | Seconds to wait for a picture (default 180). |
| `CONTENT_HUB_VIDEO_PROVIDER` | Set to `sora` for AI video clips (needs `OPENAI_API_KEY`). `CONTENT_HUB_VIDEO_MODEL` defaults to `sora-2`. |
| `CONTENT_HUB_AUTO_GENERATE` | Set to `0` to generate pictures only on request. |
| `CONTENT_HUB_MAX_UPLOAD_MB` | Largest file accepted (default 200). |
| `CONTENT_HUB_PUBLIC_URL` | Public web address used for links in exported newsletters. |
| `CONTENT_HUB_CORS` | Allowed browser origins (default is the local dev server). |
| `CONTENT_HUB_DB`, `CONTENT_HUB_STORAGE` | Where the database and files are kept. |
| `DISCORD_WEBHOOK_URL` | Enables "Send to Discord" (see below). |
| `DISCORD_MAX_UPLOAD_MB` | Largest file attached to a Discord message (default 8). |

## Send posts to Discord

1. In Discord open the channel, then **Edit Channel, Integrations, Webhooks, New Webhook, Copy Webhook URL**.
2. Put the URL in `.env` as `DISCORD_WEBHOOK_URL=...` and restart.
3. In the app, use **Send to Discord** on a post, or **Send all to Discord** on the Posts or Saved screen.

Each post arrives as one message with its caption, hashtags and picture (and the video, if it fits under the size limit). Captions cannot ping `@everyone` or anyone else. **Treat the webhook URL as a secret**: anyone who has it can post in your channel. The app does not remember what it has sent, so sending twice posts twice.

## Project structure

```
backend/                  FastAPI + SQLite
  app/
    routers/              HTTP endpoints (campaign flow, Discord, editions, brands)
    campaign_source.py    PDFs, photos, text and IDML become "source pages"
    campaign_ai.py        step 2 (ideas) and step 3 (copy), each with an AI path and an offline path
    campaign_render.py    platform-sized images, TikTok video, trademark stamp
    scheduler.py          posting schedule, .ics calendar, CSV
    ai.py, ocr.py, photos.py, translate.py, imagegen.py, idml.py, discord.py
  tests/                  pytest suite
frontend/                 React + TypeScript + Vite + Tailwind
  src/pages/              Campaign flow, Posting calendar, Settings
  src/components/campaign/  the step-by-step screens
Dockerfile                one image: website + server
run.sh                    one-command local start
docs/                     presentation notes and change notes
```
The original print PDF, newsletter and approval workflow still work and are reachable via "Print & newsletter".

## Tests
```bash
cd backend
pip install -r requirements-dev.txt
pytest
```
24 tests cover the full 7-step flow, the AI path (with a fake AI), IDML and `.indd` handling, "German never reaches a post", "no translator gives a clear error", picture generation, photo detection, and Discord sending (against a fake Discord server). The tests do not call any real AI or Discord service.

## Limitations

- **It does not publish by itself.** Posting directly needs each platform's API with an approved developer app, or a scheduler such as Buffer. StoryGrid reminds you instead and exports a posting kit.
- **Reminders only fire while the app is open in a browser tab.** With the tab closed, the downloadable calendar file (`.ics`) is the reliable reminder.
- **There are no user accounts.** The "Acting as" switch is a demo. Do not expose the app to the open internet without putting access control in front of it.
- **Basic mode** translates with free online services and writes template captions. Quality varies, and it needs internet access.
- **Photo detection in scans is a heuristic.** It finds most photos but sometimes misses one or includes part of a caption. You can always choose another picture.
- **AI pictures are illustrations.** Label them if your audience could mistake them for real photos of the people or places in the article.
- **`.indd` files cannot be read** (a closed format). In InDesign use *File, Export, Adobe PDF* or *File, Save As, IDML*.

## Roadmap ideas

Not built yet: server-side reminders by email or Slack, user accounts, direct publishing through a scheduler such as Buffer, and engagement analytics to tune posting times.

## More

- [`docs/PRESENTATION.md`](docs/PRESENTATION.md): talking points for presenting the project
- [`docs/CHANGES.md`](docs/CHANGES.md): how this version differs from the original prototype
- [`frontend/BRAND.md`](frontend/BRAND.md): how to change the colours, fonts and logo

## License

No license has been chosen yet. Add a `LICENSE` file before others use or contribute to the project.