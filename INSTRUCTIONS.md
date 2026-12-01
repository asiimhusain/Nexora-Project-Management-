# Development and Execution Instructions

## Start the full application

1. Copy the example environment file:

   ```powershell
   Copy-Item .env.example .env
   ```
2. Generate a signing key and set it as `JWT_SECRET_KEY` in `.env`:

   ```powershell
   $bytes = New-Object byte[] 48
   $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
   $rng.GetBytes($bytes)
   [Convert]::ToBase64String($bytes)
   $rng.Dispose()
   ```
3. Start all containers:

   ```powershell
   docker compose up --build
   ```

   The backend waits for PostgreSQL, applies migrations, and starts the API. Nginx serves the frontend after the backend health check passes.
4. Visit `http://localhost:8080`. Swagger: `http://localhost:8080/docs`.

## Stop, rebuild, and inspect

```powershell
docker compose down
docker compose up --build
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f db
```

Use `Ctrl+C` to stop attached Compose logs/application startup.

## Environment configuration

Edit `.env` for `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `BACKEND_PORT`, `FRONTEND_PORT`, and `APP_ENV`. Use a URL-safe letters/numbers value for `POSTGRES_PASSWORD` because Compose places it in the backend SQLAlchemy URL. The sample `DATABASE_URL` is for local backend development; Compose constructs the internal URL using the database service variables. Keep `.env` private.

## Database setup and migrations

Compose applies the current migration automatically at startup. Run it manually:

```powershell
docker compose run --rm backend alembic upgrade head
```

For local work, install Python dependencies (`python -m pip install -r requirements.txt` from the repository root), export a PostgreSQL `DATABASE_URL` and a sufficiently long `JWT_SECRET_KEY`, then execute `alembic upgrade head` from `backend/`.

## Run backend tests

```powershell
Set-Location backend
$env:JWT_SECRET_KEY = "local-test-signing-key-at-least-32-characters"
$env:DATABASE_URL = "sqlite://"
python -m pytest -q
```

Tests create an isolated in-memory SQLite schema and do not use development PostgreSQL data.

## Run frontend production build

```powershell
Set-Location frontend
npm ci
npm run build
```

## Access API documentation

- Swagger UI: `http://localhost:8080/docs` or `http://localhost:8000/docs`
- OpenAPI JSON: `http://localhost:8080/openapi.json`
- Health endpoint: `http://localhost:8080/health`

## Troubleshooting

- **Missing environment variables:** create `.env` from `.env.example`; ensure `JWT_SECRET_KEY` is 32+ characters and all PostgreSQL variables are set.
- **Database is not ready:** inspect `docker compose logs db`; Compose health checks delay backend startup until PostgreSQL accepts connections.
- **Migration error:** check `docker compose logs backend`, then run `docker compose run --rm backend alembic upgrade head`.
- **Port already in use:** change `BACKEND_PORT` or `FRONTEND_PORT` in `.env`, then rebuild/restart.
- **Login returns 401:** verify the email/password and inspect backend logs; a new registration is required if the database volume was reset.
- **Browser API errors:** confirm frontend/backend health and that the browser uses the Compose frontend URL, not a stale local Vite origin.

## Reset development data

This removes all PostgreSQL volume data and is destructive:

```powershell
docker compose down -v
docker compose up --build
```

Register a fresh account after the services become healthy.
