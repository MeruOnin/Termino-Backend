# Termino Backend

Django REST API and course-scheduling engine for the Termio/UnitPlan student course-planning client.

## Local development

1. Create and activate a virtual environment.
2. Install dependencies: `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` and set local values.
4. Run migrations: `python manage.py migrate`.
5. Start the server: `python manage.py runserver`.

The local management command uses `config.settings.dev`. The WSGI entry point defaults to `config.settings.prod` for deployment.

## API endpoints

- `GET /api/v1/health/`
- `POST /api/v1/schedules/generate/`

## Deployment

Set `DJANGO_SETTINGS_MODULE=config.settings.prod` and the required environment variables on the hosting provider. Never commit `.env` or production credentials.


## Free test deployment (Render + Neon)

This repository includes a Render Blueprint (`render.yaml`) and build script (`build.sh`).

1. Create a PostgreSQL project/database in Neon.
2. Create a new GitHub repository for this backend and push the contents of this folder.
3. In Render, create a Blueprint from that GitHub repository and use `render.yaml`.
4. When prompted for the `sync: false` values, copy the database name, role/user, password, and host from the Neon connection details into `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_HOST`. Keep `POSTGRES_PORT=5432` and `POSTGRES_SSLMODE=require`.
5. Deploy. The build script installs dependencies, collects static files, and runs migrations.

The frontend origin configured for CORS is `https://meruonin.github.io` (the origin does not include `/Termio/`).
The Render service hostname configured here is `termio-backend.onrender.com`; if you change the Render service name, update `DJANGO_ALLOWED_HOSTS` accordingly.

The free Render web service sleeps after 15 minutes without traffic and may take about a minute to wake up. Neon Free also scales its database compute to zero after inactivity. This setup is intended for testing, not production.
