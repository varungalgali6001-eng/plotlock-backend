# PlotLock Backend V3

FastAPI + SQLite, R1–R10 from the SRS. A clean database seeds 40 titles and 8 labelled demo posts. Existing databases receive additive schema migration without clearing user records.

Start: `python -m uvicorn main:app --reload --port 8000` after `pip install -r requirements.txt`.

Test: `python -m pytest -q test_plotlock.py`.

Watchlist endpoints: `GET /watchlist`, `POST /watchlist/{title_id}`, `DELETE /watchlist/{title_id}` (all require a bearer session). Never expose moderator credentials or deploy without HTTPS, a persistent database, and carefully configured allowed origins.
