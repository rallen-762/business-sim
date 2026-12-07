# Headphone Market Simulator

A classroom economics simulation: teams of students run competing headphone
companies over 10 rounds per class period ("World"), with a teacher
controlling round pacing from a Teacher Dashboard.

Flask + SQLAlchemy + PostgreSQL, deployed on Vercel with a Neon database (see CLAUDE.md, "Hosting"). No LLM/AI API calls
anywhere -- this is a deterministic, formula-driven simulation.

## Local development

```powershell
python -m venv venv
.\venv\Scripts\pip install -r requirements.txt
.\venv\Scripts\python -m pytest tests/ -v
```

Runs on SQLite by default (`dev.db`) when `DATABASE_URL` isn't set -- no
local Postgres needed for development.

To run the dev server locally:

```powershell
$env:FLASK_APP = "app:create_app"
.\venv\Scripts\flask run
```

## Deploying

The game runs on **Vercel** (free plan) with a **Neon** Postgres database. Pushing to `main` deploys it. The three
settings (`DATABASE_URL`, `SECRET_KEY`, `TEACHER_PASSWORD`) live only in the Vercel dashboard. See `CLAUDE.md`,
sections "Hosting (Vercel + Neon)" and "`flask init-db`", for the region, the connection, and the one manual step
(`flask init-db` against Neon after a deploy that adds a column).

## Known limitations / not yet built

- No authentication beyond Game Code + Team Password / a single teacher
  password (no per-teacher accounts) -- acceptable for a single-teacher
  classroom tool, not for multi-teacher use without further work.
- No schema migration tool (e.g. Alembic) -- `flask init-db` only adds
  missing tables. A future schema *change* (not just a new table) will
  need a manual step, not just re-running this command.
- No avatar/graphics customization beyond the bundled Kenney "City Kit
  Industrial" image set.
