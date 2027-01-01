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
- Public wish route with server-rendered Open Graph metadata
- Curated Quranic dua collection with Arabic text, cited sources, and concise English/Hausa meanings
- Optional server-side Gemini wish generation with deterministic template fallback
- Secure input validation and rate limiting

## Database migrations

```powershell
$env:FLASK_APP="backend.run:app"
flask db init
flask db migrate -m "initial schema"
flask db upgrade
```

## Tests

```powershell
py -m pytest tests -q
```

## Recipient music asset

The recipient page does not bundle third-party audio. To enable its user-controlled music button, add a licensed or original track at `frontend/audio/celebration.mp3`. Playback starts only after the recipient presses Play; if the asset is absent, the page reports that music is unavailable.

## Deployment

The existing Render Web Service serves both Flask and the frontend. Use:

- Build command: `pip install -r backend/requirements.txt`
- Start command: `gunicorn backend.run:app`
- Health check path: `/api/health`

Set `DATABASE_URL` to the existing Render PostgreSQL internal connection string. The application maps Render's `postgres://` or `postgresql://` URL to the installed psycopg 3 driver. Do not use the localhost URL from `.env.example` in production.

### Optional Gemini wish generation

Set `GEMINI_API_KEY` in the server environment to enable Gemini-generated wishes. The integration uses Google's Interactions API with a JSON response schema, a 12-second request timeout, and server-side validation; if the request fails or its response is invalid, the app logs the failure and uses its built-in templates. `GEMINI_MODEL` defaults to `gemini-helium`. Never expose the API key in frontend code. When enabled, sender and recipient names and the selected relationship are sent to Google Gemini; without a key, generation remains local.

The curated dua catalog is served at `/api/duas`. Its Arabic text and references were checked against the Quran.com API v4 verse endpoint. The English and Hausa display meanings are concise paraphrases cross-checked against Saheeh International (translation 20) and Abubakar Mahmoud Gumi (translation 32); each entry links to Quran.com for the full text. Gemini is not used to create or alter dua text.

Set `APP_ENV=production`, `SECRET_KEY` to a generated secret, `PUBLIC_BASE_URL` to the deployed HTTPS origin, `ALLOWED_ORIGINS` to the allowed frontend origin(s), and `SESSION_COOKIE_SECURE=true` for HTTPS. The app refuses to start in production without `SECRET_KEY`. If the frontend and API are served by this same service, the frontend uses the current origin for API requests.

Keep all real secrets in the Render environment. Never commit `.env` or put credentials in frontend JavaScript. The Render start command runs `backend.init_db` before Gunicorn starts. It uses SQLAlchemy `create_all()` to create missing tables in the configured existing database, including tables needed for visitor events; it does not drop tables, delete rows, or alter existing table definitions. Confirm `DATABASE_URL` points to the intended existing database before deploying. For schema changes to existing tables, use reviewed database migrations instead.
