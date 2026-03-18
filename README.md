# TODO

Desktop-style Todo app (FastAPI + Jinja + HTML/CSS).

## Local development

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000`.

## Railway

- `Procfile` uses `$PORT` automatically.
- `requirements.txt` defines Python dependencies.