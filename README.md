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

## Deployment

Use the Render Web Service for Flask and Render PostgreSQL for the database. Deploy the frontend and backend together for this initial setup, or split the frontend to a Render Static Site and configure `ALLOWED_ORIGINS` and `PUBLIC_BASE_URL` accordingly.

Set all real secrets in the Render environment. Never commit `.env` or put credentials in frontend JavaScript.
