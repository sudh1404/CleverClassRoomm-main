# Maintenance scripts

One-off helpers for a local database (`mongodb://localhost:27017`). Run from `backend/`:

| Script | What it does |
|---|---|
| `python scripts/inspect_quizzes.py` | Prints the quizzes stored in the database, to check what was generated |
| `python scripts/cleanup_quizzes.py` | Deletes old test quizzes created before per-user quiz tracking |
