## Progress log

## [2026-12-14 10:00] TASK-001: scaffold backend uv project
- What changed: new `backend/` Python 3.12 project managed by uv, with FastAPI, uvicorn, Pydantic, pydantic-settings, httpx and num2words; dev tools pytest, pytest-asyncio, respx and ruff. Smoke test, `.env.example`, and root `.gitignore` rules for secrets, Python and Android.
- Files modified: `.gitignore`, `backend/pyproject.toml`, `backend/uv.lock`, `backend/.python-version`, `backend/.env.example`, `backend/app/__init__.py`, `backend/tests/test_smoke.py`.
- Notes for next developer: run everything from `backend/` with `uv run ...`. `pythonpath = ["."]` lets tests import `app` without packaging it. The project is a virtual (non-installed) uv project on purpose. `uv` was installed with Homebrew on 2026-12-14; CI will use `astral-sh/setup-uv`. Resolved versions are in `uv.lock` (FastAPI 0.168, Pydantic 2.14, ruff 0.17.7).

## [2026-12-14 10:30] TASK-002: backend CI workflow
- What changed: GitHub Actions workflow `backend` with one job ("lint and test") that installs with `uv sync --locked`, then runs ruff check, ruff format --check and pytest from `backend/`.
- Files modified: `.github/workflows/backend.yml`.
- Notes for next developer: the workflow only triggers on changes under `backend/` or to itself, so Android-only PRs won't run it. `--locked` fails the build if `uv.lock` is out of date with `pyproject.toml`: run `uv lock` locally and commit the lock. Verified locally only; the first real run is the text-prep PR (REVIEW-001 step). If GitHub branch protection is added later, require the check named "backend / lint and test".
