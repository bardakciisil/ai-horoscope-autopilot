# 🔮 Daily Horoscope Turkey — AI Horoscope Autopilot

**A fully autonomous, serverless astrology studio that writes, designs, films and publishes a Turkish daily horoscope to Instagram every day — with zero human input.**

Every morning a Cloud Run Job reads the **real sky** (planet positions, Moon sign and phase, retrogrades), has **Claude** write a fresh general reading for all 12 zodiac signs, paints new background art with **Gemini 3.1 Flash-Lite Image**, typesets the Turkish text on top in code, and publishes two image posts at **11:00**. At **14:00** a second job writes a themed reading — rotating daily **love → money & abundance → health** — and turns it into a ~70-second Reel over a dreamy **Veo 3.1 Lite** video with ambient sound. Everything goes out to [**@dailyhoroscopeturkey**](https://www.instagram.com/dailyhoroscopeturkey) through the official **Instagram Graph API**, and a Telegram bot reports every step.

<p>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white">
  <img alt="Google Cloud" src="https://img.shields.io/badge/Google%20Cloud-Run%20Jobs%20%7C%20Scheduler%20%7C%20Firestore-4285F4?logo=googlecloud&logoColor=white">
  <img alt="Gemini" src="https://img.shields.io/badge/Images-Gemini%203.1%20Flash--Lite%20Image-8E75B2?logo=googlegemini&logoColor=white">
  <img alt="Veo" src="https://img.shields.io/badge/Video-Veo%203.1%20Lite-EA4335?logo=google&logoColor=white">
  <img alt="Claude" src="https://img.shields.io/badge/LLM-Claude-D97757?logo=anthropic&logoColor=white">
  <img alt="Instagram" src="https://img.shields.io/badge/Instagram-Graph%20API-E4405F?logo=instagram&logoColor=white">
  <img alt="FFmpeg" src="https://img.shields.io/badge/FFmpeg-video-007808?logo=ffmpeg&logoColor=white">
  <img alt="Docker" src="https://img.shields.io/badge/Docker-container-2496ED?logo=docker&logoColor=white">
</p>

> 🇹🇷 **Kısaca:** [@dailyhoroscopeturkey](https://www.instagram.com/dailyhoroscopeturkey) Instagram hesabı için kendi kendine çalışan bir burç yorumu stüdyosu. Her gün **11:00**'de 12 burcun günlük genel yorumunu iki görsel gönderi olarak (ilk 6 burç + son 6 burç), **14:00**'te ise 12 burcun konulu yorumunu sesli bir Reels olarak paylaşır; konu her gün sırayla değişir: aşk → para ve zenginlik → sağlık. Yorumları o günün **gerçek gökyüzü** verisine (Ay'ın burcu ve evresi, retro gezegenler, Venüs/Mars konumu) dayanarak Claude yazar; görsellerin arka planını Gemini, Reels videosunu Veo üretir, Türkçe metinler ise harf hatası olmasın diye kodla yazılır. Tamamen sunucusuz (Google Cloud) çalışır, her adımı kaydeder, hata olursa kaldığı yerden devam eder ve Telegram'dan haber verir. Kurulum rehberi: [docs/KURULUM.md](docs/KURULUM.md)

---

## 🎯 Why

Daily horoscope pages are among the most consistent content formats on Instagram — but they only work if they appear **every single day, on time**, with texts that feel fresh rather than copy-pasted. That is exactly the kind of work that burns out a human and suits a machine. The goal of this project is an account that runs itself:

- **A reliable daily rhythm** — followers learn that the readings drop at 11:00 and the themed Reel (love / money / health) at 14:00.
- **Credible content** — every text is grounded in the actual planetary positions of the day, not generic filler.
- **An on-brand, premium look** — new artwork every day, always the same midnight-and-gold identity.
- **Flawless Turkish** — image models still misspell long Turkish text (ş, ğ, ı, İ…), so they only paint the art; every letter is typeset by code.
- **Zero maintenance** — idempotent, resumable and self-healing, with Telegram as the only dashboard needed.

## 🖼️ What it publishes

<table>
  <tr>
    <th>11:00 · Post 1/2 — Aries → Virgo</th>
    <th>11:00 · Post 2/2 — Libra → Pisces</th>
    <th>14:00 · Reel (love / money / health)</th>
  </tr>
  <tr>
    <td><img src="docs/images/post1.jpg" width="270" alt="Post 1: daily horoscope for the first six signs"></td>
    <td><img src="docs/images/post2.jpg" width="270" alt="Post 2: daily horoscope for the last six signs"></td>
    <td><img src="docs/images/reel_intro.jpg" width="150" alt="Reel intro card"> <img src="docs/images/reel_sign.jpg" width="150" alt="Reel sign card"></td>
  </tr>
</table>

| | |
|---|---|
| 🔭 **Reads the sky** | Computes the day's tropical-zodiac positions of the Sun, Moon, Mercury, Venus, Mars, Jupiter and Saturn, the retrogrades and the Moon phase (`ephem`). |
| ✍️ **Writes** | One Claude call returns a general reading for all 12 signs (posts) plus the day's theme and hashtags; a second call writes the Reel's reading on the day's topic (love → money & abundance → health, rotating daily), a one-line summary per sign (caption), a hook and hashtags — in natural Turkish, referencing the real transits and avoiding what was said on previous days. |
| 🎨 **Designs** | Gemini 3.1 Flash-Lite Image paints a new, text-free 4:5 celestial artwork for each post. Pillow lays the brand on top: title, date, Moon badge and six glass cards with gold zodiac glyphs, with each reading auto-fitted to its card. |
| 🎬 **Films** | Veo 3.1 Lite renders an 8-second 9:16 romantic cosmic clip **with ambient music**. FFmpeg loops it seamlessly (ping-pong) and fades in an intro card, 12 sign cards (5.5 s each) and an outro — about 72 s, 1080×1920, H.264/AAC. |
| 📤 **Publishes** | Short-lived signed URLs → Graph API containers → wait until processed → publish exactly at 11:00 / 14:00 → permalinks. Captions carry the full readings, calls to action and hashtags, kept under Instagram's 2,200-character limit. |
| 🔔 **Reports** | Telegram: 🔮/💘 started → ✅ live links, ⚠️ when a fallback was used, ❌ with the failing step and the reason. |

## 🏗️ Architecture

```mermaid
flowchart LR
    S1[⏰ Scheduler<br/>10:50 Istanbul] --> J1[🐳 Cloud Run Job<br/>horoscope-posts]
    S2[⏰ Scheduler<br/>13:30 Istanbul] --> J2[🐳 Cloud Run Job<br/>horoscope-reel]
    J1 --> A[🔭 Sky engine<br/>ephem]
    A --> C[✍️ Claude<br/>12 general + 12 love/money/health readings]
    C --> F[(🔥 Firestore<br/>daily run state)]
    J1 --> N[🎨 Gemini 3.1 Flash-Lite Image<br/>background art]
    N --> P[🖋️ Pillow<br/>Turkish typesetting]
    J2 --> F
    J2 --> V[🎬 Veo 3.1 Lite<br/>9:16 clip + audio]
    V --> X[🎞️ FFmpeg<br/>loop + 14 text cards]
    P --> G[(☁️ Cloud Storage<br/>30-day lifecycle)]
    X --> G
    G --> U[🔗 V4 signed URL<br/>signed via IAM]
    U --> I[📤 Instagram Graph API<br/>2 posts at 11:00 · Reel at 14:00]
    J1 <--> K[🔐 Secret Manager]
    J2 <--> K
    J1 --> T[🔔 Telegram bot]
    J2 --> T
```

The posts job writes the day's texts once and stores them in Firestore; the Reel job reuses them, so both formats tell the same story. Each job starts early, prepares everything and then waits for the publishing minute.

## 🛠️ Engineering highlights

- **Text by code, art by AI** — the image model is told never to draw letters. Pillow typesets every word with auto-fitting, Turkish-aware uppercasing (`i → İ`, `ı → I`) and fonts that cover every Turkish character and zodiac glyph, so a misspelled post can never go out.
- **Grounded astrology** — the prompt carries the computed sky of the day, so readings mention transits that are actually happening (e.g. *Venus in Scorpio*, *Saturn retrograde*, *new Moon*).
- **Idempotent by design** — one Firestore document per day. Steps that are already published are skipped, so a retry or a manual re-run can never double-post.
- **Resumable pipeline** — every step (texts → images → Veo clip → video → containers → publish) is checkpointed. A retry after an Instagram error reuses the rendered media instead of paying for it again.
- **Graceful degradation** — if Gemini fails, the post gets a procedurally drawn starfield; if Veo is blocked or down, the Reel uses a slowly drifting Gemini still, then the starfield. The content always goes out, and Telegram says which fallback was used.
- **Publishes on the minute** — rendering and Instagram's video processing happen *before* the deadline; `media_publish` is only called at 11:00 / 14:00.
- **Never repeats itself** — recent themes and readings are fed back to Claude, and Veo scenes rotate without repeating on consecutive days.
- **Zero secrets in code** — keys live in Secret Manager. A setup script validates every credential against its real API before storing it (and turns a Facebook-Login token into a non-expiring Page token) and never prints a value. Instagram-Login tokens are refreshed automatically.
- **Least privilege** — a dedicated service account with only the roles it needs, per-secret access, and signed URLs produced through the IAM `signBlob` API, so no key files exist anywhere.
- **Cost guard-rails** — one LLM call, two images and one 8-second clip per day; media auto-delete after 30 days; `--dry-run`, `USE_AI_IMAGES=0` and `USE_VEO=0` switches.
- **Official APIs only** — no password-based bots or scraping, so the account is never put at risk.

## 📁 Project structure

```
├── src/
│   ├── main.py         # orchestrator: posts | reel | preview (idempotent, resumable, --dry-run, --no-wait)
│   ├── astro.py        # real planet positions, retrogrades, Moon phase (tropical zodiac)
│   ├── content.py      # Claude: 12 general + 12 themed Reel readings, captions, hashtags
│   ├── topics.py       # Reel topic rotation: love -> money -> health
│   ├── image_gen.py    # Gemini 3.1 Flash-Lite Image background art (Vertex AI, global endpoint)
│   ├── render.py       # Pillow: post designs, Reel text cards, starfield fallback
│   ├── veo.py          # Veo 3.1 Lite background clip with ambient audio
│   ├── video.py        # FFmpeg: seamless loop + timed text cards + audio
│   ├── instagram.py    # Graph API: image posts, Reels, token refresh
│   ├── storage.py      # Cloud Storage upload/download, IAM-signed URLs
│   ├── state.py        # Firestore run history
│   ├── notify.py       # Telegram notifications (never break the pipeline)
│   ├── signs.py        # the 12 signs, Turkish dates and uppercasing
│   └── config.py
├── data/
│   ├── post_backgrounds.yaml   # art directions for the post backgrounds
│   ├── reel_backgrounds.yaml   # scene pool for the Veo clips
│   └── sample_content.json     # sample readings for offline previews
├── assets/fonts/        # Cinzel, Montserrat, Noto Sans Symbols (SIL Open Font License)
├── assets/music/        # optional royalty-free tracks that replace the Veo audio
├── scripts/
│   ├── setup_gcp.ps1      # one-time: service account, roles, bucket, registry
│   ├── setup_secrets.py   # validate every credential, then push to Secret Manager
│   └── deploy.ps1         # build → push → 2 Cloud Run Jobs → 2 Cloud Scheduler triggers
├── docs/KURULUM.md      # step-by-step setup guide (Turkish)
├── Dockerfile           # python:3.12-slim + ffmpeg
└── .env.example
```

## 🚀 Run it yourself

**Prerequisites:** a Google Cloud project with billing, `gcloud` and Docker, an Instagram Business/Creator account with a Meta app (`instagram_business_content_publish` or `instagram_content_publish`), an Anthropic API key and a Telegram bot. The full walkthrough (in Turkish) is in [docs/KURULUM.md](docs/KURULUM.md).

```powershell
# 0. Try it locally first: no cloud needed, renders both posts and the Reel into output/preview/
docker build -t horoscope-local .
docker run --rm -v ${PWD}\output:/app/output horoscope-local preview --sample

# 1. Enable the APIs
gcloud services enable aiplatform.googleapis.com run.googleapis.com cloudscheduler.googleapis.com `
  storage.googleapis.com secretmanager.googleapis.com firestore.googleapis.com artifactregistry.googleapis.com

# 2. Fill .env (copy .env.example), then create the service account, bucket and registry
.\scripts\setup_gcp.ps1

# 3. Validate the credentials and upload them to Secret Manager
python scripts\setup_secrets.py

# 4. Deploy both jobs and the daily 10:50 / 13:30 triggers
.\scripts\deploy.ps1

# 5. Dry run: everything except publishing (preview links arrive on Telegram)
gcloud run jobs execute horoscope-posts --region us-central1 --args="posts,--dry-run"
gcloud run jobs execute horoscope-reel  --region us-central1 --args="reel,--dry-run"
```

Change the look in `data/post_backgrounds.yaml` and `data/reel_backgrounds.yaml`, the voice in the system prompt in `src/content.py`, and the timing with the `POSTS_TIME`, `REEL_TIME` and `REEL_SIGN_S` environment variables.

## 🗺️ Roadmap

- [ ] Weekly and monthly horoscope carousels
- [ ] Turkish voice-over for the Reel (TTS)
- [ ] Instagram Insights feedback loop — learn which themes and visuals perform best
- [ ] Stories with a "pick your sign" sticker
- [ ] Cross-post to YouTube Shorts and TikTok

## 🔐 Privacy

The app only publishes to its owner's account and stores no data about other users. Privacy policy: <https://producing.global/privacy-policy>

---

<p align="center">Built with ☁️ Google Cloud · 🎨 Gemini · 🎬 Veo · ✍️ Claude — and a little help from the stars. ✨</p>
