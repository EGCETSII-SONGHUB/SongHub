# Fakenodo

Lightweight Zenodo mock API built with Flask and SQLite for local development and testing.

## Configuration

- `FAKENODO_DB_PATH`: Path to the SQLite database file (defaults to `/data/fakenodo.db`).

## Running tests

From the `fakenodo/` directory:

```bash
pip install -r requirements.txt
pip install pytest
python -m pytest tests -v
```

## Deploying on Render

Deploy as a separate **Docker Web Service** with:

- **Dockerfile Path**: `docker/images/Dockerfile.fakenodo`
- **Health Check Path**: `/health`
- Mount persistent storage at `/data` and set `FAKENODO_DB_PATH=/data/fakenodo.db`.
  Without persistent storage, Render can discard the SQLite database on a restart or
  deploy. SongHub can then retain links to deposition IDs that FakeNodo no longer has.
  Restore the SQLite backup to the mounted path before starting FakeNodo to retain
  existing deposition IDs and DOIs. Render's free web services do not support
  persistent disks.
- Then configure `ZENODO_API_URL=https://<fakenodo-service>.onrender.com/api/deposit/depositions` in SongHub's Render environment variables.

When a published deposition is unavailable, SongHub's dataset page can show the
metadata and file names it has stored locally. The response identifies SongHub as
the source of that information.
