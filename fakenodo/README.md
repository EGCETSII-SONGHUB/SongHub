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
