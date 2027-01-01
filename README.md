# Happy New Year 2027

Production-oriented Happy New Year 2027 greeting platform built with HTML, CSS, vanilla JavaScript, Flask, SQLAlchemy, and PostgreSQL.

## Local development

From the project root:

```powershell
py -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
py -m pip install -r backend\\requirements.txt
copy .env.example .env
py -m backend.run
```

Open `http://localhost:5000`.

PostgreSQL is the production database. For local-only development, leave `DATABASE_URL` unset to use SQLite. Set `DATABASE_URL` to a PostgreSQL URL for PostgreSQL testing.

## Current implementation

- Premium responsive homepage foundation
- Countdown and local-time celebration state
- English, Hausa, and Arabic interface selection
- Reduced-motion and visual-effects controls
- Personalized wish form and live preview
- Goal submission form
- Flask wish and goal APIs
- Anonymous event recording
- Public wish route with server-rendered Open Graph/Twitter metadata and a personalized 1200 x 630 PNG preview
- Curated Quranic dua collection with Arabic text, cited sources, and concise English/Hausa meanings
- Six-title, six-message wish carousel with relationship and wish-category personalization
- Relationship-aware carousel cards and recipient pages using complete category-specific palettes, symbols, and decorative arrangements
- Optional server-side Gemini generation with strict diversity/content validation and deterministic fallback
- Secure input validation and rate limiting

## Database migrations

```powershell
py -m flask --app backend.run:app db upgrade
```

The checked-in migrations are additive and preserve existing greeting and analytics records. Do not run `flask db init` on an existing deployment or use `drop_all`/database resets. Render applies migrations before starting Gunicorn. Production uses the existing PostgreSQL `DATABASE_URL`; SQLite remains available only for local/test development.

## Tests

```powershell
py -m pytest tests -q
```

## Recipient welcome and audio

The recipient welcome is selected when Flask renders `/w/<public-id>`, before the letter is opened. `OCCASION_COUNTRY` defaults to `NG` and `OCCASION_TIMEZONE` to `Africa/Lagos`. Public holiday dates come from Nager.Date; Hijri dates are read from AlAdhan's Gregorian-to-Hijri calendar endpoint, rather than calculated locally. If a provider is unavailable, the page logs the lookup failure and uses a small fallback for fixed Gregorian holidays and Mother's/Father's Day; for Nigeria the Mother's Day fallback follows Mothering Sunday (the fourth Sunday of Lent). It never guesses an Eid date. AlAdhan calendar dates can differ from a local moon-sighting announcement. The timezone and both provider URL templates can be overridden with the `OCCASION_*` environment variables shown in `.env.example`.

When `GEMINI_API_KEY` is configured, a separate short Gemini request creates the occasion-aware welcome using only the verified occasion/date/time context; the six stored wish cards are not regenerated or modified. If Gemini fails or is not configured, a local personalized welcome is used. Welcome generation has a four-second default timeout, configurable with `WELCOME_GEMINI_TIMEOUT_SECONDS`.

The page preloads two original locally generated audio assets: `frontend/audio/welcome-burst.wav` for the opening celebration and `frontend/audio/letter-music.wav` for the letter. It attempts the short burst on page load and retries on an existing welcome interaction if browser autoplay blocks it. Opening the letter stops the burst and starts the separate, softly faded-in soundtrack. The only audio control is a mute/unmute icon; its choice lasts for the current page visit. Browsers may block autoplay, and audio playback is never guaranteed before a user gesture.

## Deployment

The existing Render Web Service serves both Flask and the frontend. Use:

- Build command: `pip install -r backend/requirements.txt`
- Start command: `python -m flask --app backend.run:app db upgrade && gunicorn backend.run:app`
- Health check path: `/api/health`

Set `DATABASE_URL` to the existing Render PostgreSQL internal connection string. The application maps Render's `postgres://` or `postgresql://` URL to the installed psycopg 3 driver. Do not use the localhost URL from `.env.example` in production.

### Optional Gemini wish generation

Set `GEMINI_API_KEY` in the server environment to enable Gemini-generated wishes. The integration uses Google's Interactions API with a JSON response schema, a 12-second request timeout, and server-side checks for six unique titles, different openings/messages, the requested language, and unsourced religious claims. If the request fails or its response is invalid, the app logs the failure, displays that local templates are being used, and returns deterministic category/relationship-aware wishes. `GEMINI_MODEL` defaults to `gemini-helium`. Never expose the API key in frontend code. When enabled, sender and recipient names, relationship, wish category, and optional custom instructions are sent to Google Gemini. For a requested supplication, Gemini is instructed to write original personal words and never invent or authenticate a Quranic verse or hadith.

The curated dua catalog is served at `/api/duas`. Its Arabic text and references were checked against the Quran.com API v4 verse endpoint. The English and Hausa display meanings are concise paraphrases cross-checked against Saheeh International (translation 20) and Abubakar Mahmoud Gumi (translation 32); each entry links to Quran.com for the full text. Gemini is not used to create or alter dua text.

### Greeting and visitor analytics

PostgreSQL is the source of truth for greeting records and analytics. `Wish` stores the greeting ID, sender, recipient, relationship, selected wish/card, canonical greeting URL, and creation time. `GreetingVisit` stores each recipient open and has foreign keys to both the greeting and the existing anonymous `Visitor` record. Visit IDs make client retries idempotent. Device and browser values are derived from ordinary user-agent strings; no invasive fingerprinting is used.

The administrator can switch visitor analytics on or off from the protected dashboard. It is off by default. When off, public page analytics and recipient visit/device/browser tracking are not written, the recipient notice is hidden, and the API rejects attempts to submit those events. When on, the recipient notice is shown before recipient visit analytics are recorded. IP addresses are never stored unless the visitor explicitly opts in through the notice. Turning tracking off preserves already-recorded data but stops future analytics collection. Core greeting and goal submissions continue to be saved for the application to work. The admin dashboard and CSV downloads require the configured administrator login; visitor details are not returned by public routes.

### WhatsApp link previews

Every `/w/<public-id>` page is rendered by Flask with personalized `og:title`, `og:description`, `og:url`, and `og:image` metadata plus Twitter large-card tags. Its public `/w/<public-id>/preview.png` route generates a personalized 1200 x 630 PNG; both URLs use the HTTPS `PUBLIC_BASE_URL`. Verify the deployed page and image over HTTPS after a deploy. WhatsApp caches preview scrapes and there is no guaranteed immediate refresh. Wait for the cache to expire or share the same greeting URL with a new query version, for example `https://your-site/w/<public-id>?v=2`; the metadata and image URLs retain that version. The Meta [Sharing Debugger](https://developers.facebook.com/tools/debug/) can confirm what its Open Graph scraper reads, but it does not guarantee WhatsApp has refreshed its own cache.

Set `APP_ENV=production`, `SECRET_KEY` to a generated secret, `PUBLIC_BASE_URL` to the deployed HTTPS origin, `ALLOWED_ORIGINS` to the allowed frontend origin(s), and `SESSION_COOKIE_SECURE=true` for HTTPS. The app refuses to start in production without `SECRET_KEY`. If the frontend and API are served by this same service, the frontend uses the current origin for API requests.

Keep all real secrets in the Render environment. Never commit `.env` or put credentials in frontend JavaScript. Render runs `flask db upgrade` before Gunicorn starts. Confirm `DATABASE_URL` points to the intended existing PostgreSQL database before deploying. Migrations add schema only; they do not drop tables or delete existing rows.

Public pages display the exact footer branding “POWERED BY CODEX CYBERSQUAD.” No company URL is configured, so the branding is not linked.
