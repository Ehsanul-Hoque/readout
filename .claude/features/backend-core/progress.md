## Progress log

## [2026-12-14 10:00] TASK-001: scaffold backend uv project
- What changed: new `backend/` Python 3.12 project managed by uv, with FastAPI, uvicorn, Pydantic, pydantic-settings, httpx and num2words; dev tools pytest, pytest-asyncio, respx and ruff. Smoke test, `.env.example`, and root `.gitignore` rules for secrets, Python and Android.
- Files modified: `.gitignore`, `backend/pyproject.toml`, `backend/uv.lock`, `backend/.python-version`, `backend/.env.example`, `backend/app/__init__.py`, `backend/tests/test_smoke.py`.
- Notes for next developer: run everything from `backend/` with `uv run ...`. `pythonpath = ["."]` lets tests import `app` without packaging it. The project is a virtual (non-installed) uv project on purpose. `uv` was installed with Homebrew on 2026-12-14; CI will use `astral-sh/setup-uv`. Resolved versions are in `uv.lock` (FastAPI 0.168, Pydantic 2.14, ruff 0.17.7).

## [2026-12-14 10:30] TASK-002: backend CI workflow
- What changed: GitHub Actions workflow `backend` with one job ("lint and test") that installs with `uv sync --locked`, then runs ruff check, ruff format --check and pytest from `backend/`.
- Files modified: `.github/workflows/backend.yml`.
- Notes for next developer: the workflow only triggers on changes under `backend/` or to itself, so Android-only PRs won't run it. `--locked` fails the build if `uv.lock` is out of date with `pyproject.toml`: run `uv lock` locally and commit the lock. Verified locally only; the first real run is the text-prep PR (REVIEW-001 step). If GitHub branch protection is added later, require the check named "backend / lint and test".

## [2026-12-14 11:15] TASK-003: text-prep pipeline and Markdown stripping
- What changed: new `app/textprep.py` with a `Rule` type alias, an ordered `RULES` list and `prepare_text()`, which applies the rules in order. The first rule, `strip_markdown`, removes headings, emphasis (bold, italic, strikethrough), list markers, blockquotes and horizontal rules, turns links into their text and drops images, then tidies the leftover spaces while keeping paragraph breaks (the chunker needs blank lines).
- Files modified: `backend/app/textprep.py`, `backend/tests/test_textprep.py`, `backend/pyproject.toml` (pytest-asyncio loop scope).
- Mutation results (each restored afterwards):
  - Link rule removed: the `link` case failed.
  - Image rule removed: the `image` case failed.
  - Italic regex made naive (`\*(.+?)\*|_(.+?)_`): `underscores-inside-words` failed, because snake_case got mangled.
  - List-marker regex not anchored to the line start: `lone-asterisk` and `star-emphasis` failed.
  - Blank-line collapse removed: `horizontal-rule` failed.
  - Blank lines squashed to one newline: `paragraphs-kept` and `horizontal-rule` failed.
- Notes for next developer: rules are plain regexes, not a Markdown parser. That's deliberate: the input is pasted prose, and a parser would add a dependency and hide the rules from a reader. Code fences and inline code are not handled yet (TASK-004), and the code rules must run before `strip_markdown`, because emphasis and list rules would mangle code. `_tidy_whitespace` is private; later rules can call it if they leave gaps.

## [2026-12-14 12:00] TASK-004: code blocks and inline code
- What changed: two new rules run before `strip_markdown`.
  - `replace_code_blocks`: fenced blocks (``` or ~~~, with or without a language, unclosed to the end of the text) become "Code sample skipped.".
  - `speak_inline_code`: drops backticks and speaks identifiers. `max_size` becomes "max size", `client.stream` becomes "client dot stream", `run()` becomes "run", and `__init__` becomes "dunder init". Expressions like `x == 1` or `timeout = 2.5` keep their text for the math and number rules.
- Files modified: `backend/app/textprep.py`, `backend/tests/test_textprep.py`.
- Mutation results (each restored afterwards):
  - Markdown rules before the code rules: `dunder` failed (the bold rule eats `__init__`).
  - No end-of-text close for fences: `unclosed` failed.
  - Keeping the `()`: `call-parens-dropped` and `two-spans` failed.
  - Identifier guard removed: survived at first, because no case exercised it. Added `expression-keeps-decimal` and it then failed (`2.5` would become "2 dot 5").
  - Inline-code rule before the fence rule: survived. That's correct, not a test gap: the inline regex `` `([^`\n]+)` `` can't match across a fence, so only "code before Markdown" is load-bearing, and the code comment now says exactly that.
- Notes for next developer: "dunder" is the community spoken form for Python magic names. Identifier speech only covers ASCII-style identifiers (`[A-Za-z_][\w.]*`, optional `()`). The math rule (TASK-006) will speak operators inside kept expressions, and the number rule (TASK-007) the decimals.
