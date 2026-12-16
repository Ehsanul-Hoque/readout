## Progress log

## [2026-12-17 09:00] TASK-001: backend mutation script renamed to mutate-python.py
- What changed: `.claude/scripts/mutate.py` is now `mutate-python.py`. The feature command and the `tdd` skill now name both scripts (`mutate-python.py` for `backend/`, `mutate-android.py` for `android/`, which TASK-003 adds). `backend/README.md` and the backend-core mutations README point at the new name.
- Files modified: `.claude/scripts/mutate-python.py` (renamed), `.claude/commands/feature.md`, `.claude/skills/tdd/SKILL.md`, `backend/README.md`, `.claude/features/backend-core/mutations/README.md`.
- Notes for next developer: backend-core's kanban, progress and review reports still say `mutate.py`; they are history and stay as written. Proof: the TASK-019 spec dry-runs cleanly (10 placed).
