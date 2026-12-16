#!/usr/bin/env python3
"""Mutation check: apply each mutation alone, run the named tests, restore, prove the restore.

Usage: python3 -I .claude/scripts/mutate-python.py <mutations.json> [--dry-run] [--update]

mutations.json:
{
  "project": "backend",                       # optional, "backend" by default: where pytest runs
  "tests": ["tests/test_textprep.py"],        # pytest paths or node ids, relative to the project;
                                              # [] runs the whole suite
  # or, instead of project / tests: "command": ["uv", "run", "--directory", "backend", "ruff", "check"]
  # — any check run from the repository root; its failing means KILLED, its passing SURVIVED
  "timeout": 60,                              # optional, seconds per run (60 by default)
  "mutations": [
    # one edit:
    {"name": "link rule dropped", "file": "backend/app/textprep.py",
     "line": 31, "old": "text = _LINK.sub(r\"\\1\", text)", "new": "pass"},
    # several edits, in one file or several, applied together as one mutation:
    {"name": "guard and its fallback removed", "edits": [
       {"file": "...", "line": 40, "old": "if x:\\n", "new": "if False:\\n"},
       {"file": "...", "line": 88, "old": "return y", "new": "return None"}
    ]}
  ]
}

Each edit names a 1-based line and an anchor string that must **start on that line** and occur exactly
once in the lines it spans (an anchor with "\\n" in it spans several lines). An anchor matching anywhere
else in the file is never the one changed. Line numbers always refer to the file as it is on disk — a
file's edits are applied from the bottom up — and edits that overlap are refused. A mutation that
cannot be placed is reported NOT-APPLIED and nothing runs for it.

Every touched file is restored from the bytes read before mutating and checked byte for byte; any
mismatch stops the run. `--dry-run` places each mutation and prints it as a diff, runs nothing and
writes nothing.

Line drift: when later code moves an anchor off its stated line, the edit follows it — to its only
occurrence, or to the occurrence nearest the stated line — and the result line says "[moved: ...]".
Check moved mutations with --dry-run. `--update` writes the new lines back into the spec.

Results: KILLED (a test failed; the failing test names are listed), COMPILE (the mutant could not be
imported or collected — a syntax or import error says nothing about the tests), HUNG (the run passed the
time limit — a mutant that loops for ever; it counts as killed), SURVIVED, NOT-APPLIED.
Exit status 0 only if every mutation is KILLED, COMPILE or HUNG.
"""

import difflib
import json
import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parents[2]

# pytest exit codes: 1 = tests failed, 2 = interrupted (collection/import errors), 4 = usage error.
PYTEST_TESTS_FAILED = 1


def failed_tests(report: pathlib.Path) -> list[str]:
    if not report.exists():
        return []
    failed = []
    for case in ET.parse(report).getroot().iter("testcase"):
        if case.find("failure") is not None or case.find("error") is not None:
            failed.append(case.get("name") or case.get("classname") or "?")
    return failed


def edits_of(mutation: dict) -> list[dict]:
    if "edits" in mutation:
        return mutation["edits"]
    return [mutation]  # the spec's own dict, so --update can write a moved line back


def occurrences(lines: list[str], old: str) -> list[int]:
    """1-based lines where [old] starts and occurs exactly once in the lines it spans."""
    span = old.count("\n") + 1
    first = old.split("\n")[0]
    return [
        i + 1
        for i in range(len(lines) - span + 1)
        if first in lines[i] and "\n".join(lines[i : i + span]).count(old) == 1
    ]


def follow_drift(lines: list[str], e: dict, moves: list[str]) -> None:
    """If the anchor no longer starts on e["line"] (later code moved it), move the edit to where it
    is now: its only occurrence, or the occurrence nearest the old line when there are several."""
    line, old = e["line"], e["old"]
    if line in occurrences(lines, old):
        return
    found = occurrences(lines, old)
    if not found:
        return  # let place() report it
    new = min(found, key=lambda n: abs(n - line))
    moves.append(f"line {line} -> {new}" + (f" (nearest of {found})" if len(found) > 1 else ""))
    e["line"] = new


def place(text: str, edits: list[dict], moves: list[str] | None = None) -> str:
    """Apply [edits] (all for this file) to [text]; raise ValueError if any cannot be placed exactly."""
    lines = text.split("\n")
    spans = []
    for e in edits:
        follow_drift(lines, e, moves if moves is not None else [])
        line, old = e["line"], e["old"]
        if not old:
            raise ValueError(f"line {line}: an empty anchor")
        last = line + old.count("\n")
        if not 1 <= line <= last <= len(lines):
            raise ValueError(f"lines {line}–{last} are outside the file ({len(lines)} lines)")
        segment = "\n".join(lines[line - 1 : last])
        count = segment.count(old)
        # The segment is exactly the lines the anchor spans, so a match can only start on [line].
        if count != 1:
            raise ValueError(
                f"line {line}: the anchor occurs {count} times in lines {line}–{last}: "
                f"{lines[line - 1].strip()!r}"
            )
        spans.append((line, last, e))
    spans.sort(key=lambda s: s[0])
    for (a_start, a_end, _), (b_start, _, _) in zip(spans, spans[1:], strict=False):
        if b_start <= a_end:
            raise ValueError(f"edits at lines {a_start} and {b_start} overlap")
    for line, last, e in reversed(spans):
        segment = "\n".join(lines[line - 1 : last])
        lines[line - 1 : last] = segment.replace(e["old"], e["new"]).split("\n")
    return "\n".join(lines)


def mutants(mutation: dict, moves: list[str]) -> dict[pathlib.Path, tuple[bytes, str]]:
    """Each touched file: its bytes on disk, and its text once mutated."""
    by_file: dict[str, list[dict]] = {}
    for e in edits_of(mutation):
        by_file.setdefault(e["file"], []).append(e)
    out = {}
    for file, edits in by_file.items():
        path = ROOT / file
        original = path.read_bytes()
        try:
            out[path] = (original, place(original.decode(), edits, moves))
        except ValueError as err:
            raise ValueError(f"{file}: {err}") from None
    return out


def run_with_limit(command: list[str], cwd: pathlib.Path, limit: int) -> subprocess.CompletedProcess | None:
    """Run [command]; on timeout kill its whole process group (uv starts pytest as a child) and return None."""
    # A fresh, empty bytecode cache for every run. Python trusts a .pyc whose source has the same
    # mtime (to the second) and size, so two same-length mutants run within one second would
    # otherwise test the first mutant twice.
    with tempfile.TemporaryDirectory(prefix="mutate-pycache-") as pycache:
        env = {**os.environ, "PYTHONPYCACHEPREFIX": pycache}
        proc = subprocess.Popen(
            command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            start_new_session=True,
        )
        try:
            out, err = proc.communicate(timeout=limit)
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            return None
    return subprocess.CompletedProcess(command, proc.returncode, out, err)


def judge(spec: dict, report: pathlib.Path, limit: int) -> tuple[str, str]:
    if "command" in spec:
        run = run_with_limit(spec["command"], ROOT, limit)
        if run is None:
            return "HUNG", f"past {limit} s"
        if run.returncode != 0:
            lines = (run.stdout + run.stderr).strip().splitlines()
            return "KILLED", (lines[0].strip() if lines else "the check failed")
        return "SURVIVED", ""

    report.unlink(missing_ok=True)
    command = ["uv", "run", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={report}"]
    command += spec.get("tests", [])
    run = run_with_limit(command, ROOT / spec.get("project", "backend"), limit)
    if run is None:
        return "HUNG", f"past {limit} s"
    failed = failed_tests(report)
    if run.returncode == PYTEST_TESTS_FAILED and failed:
        return "KILLED", ", ".join(sorted(set(failed)))
    if run.returncode != 0:
        # Collection or import errors (exit 2), or a crash: the mutant never reached the tests.
        lines = [line for line in (run.stdout + run.stderr).splitlines() if "Error" in line]
        return "COMPILE", (lines[0].strip() if lines else f"pytest exited {run.returncode}")
    return "SURVIVED", ""


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    dry = "--dry-run" in sys.argv[2:]
    update = "--update" in sys.argv[2:]
    spec_path = pathlib.Path(sys.argv[1])
    spec = json.loads(spec_path.read_text())
    limit = spec.get("timeout", 60)
    report = pathlib.Path(tempfile.gettempdir()) / f"mutate-{os.getpid()}.xml"

    tally: dict[str, int] = {}
    any_moved = False
    for m in spec["mutations"]:
        moves: list[str] = []
        try:
            files = mutants(m, moves)
        except ValueError as err:
            verdict, detail = "NOT-APPLIED", str(err)
        else:
            if dry:
                print(f"--- {m['name']}")
                for path, (original, mutated) in files.items():
                    diff = difflib.unified_diff(
                        original.decode().splitlines(),
                        mutated.splitlines(),
                        fromfile=str(path.relative_to(ROOT)),
                        tofile="mutant",
                        lineterm="",
                        n=0,
                    )
                    print("\n".join(diff))
                verdict, detail = "PLACED", ""
            else:
                try:
                    for path, (original, mutated) in files.items():
                        path.write_text(mutated)
                        if path.read_bytes() == original:
                            raise RuntimeError(f"{path} reads back unchanged")
                    verdict, detail = judge(spec, report, limit)
                finally:
                    for path, (original, _) in files.items():
                        path.write_bytes(original)
                for path, (original, _) in files.items():
                    if path.read_bytes() != original:
                        print(f"RESTORE FAILED for {path} — stopping", flush=True)
                        return 2
        tally[verdict] = tally.get(verdict, 0) + 1
        moved = f" [moved: {'; '.join(moves)}]" if moves else ""
        any_moved = any_moved or bool(moves)
        print(f"{verdict:11} | {m['name']}{moved} | {detail}", flush=True)

    report.unlink(missing_ok=True)
    if update and any_moved:
        # edits_of() hands back the spec's own dicts, so follow_drift already updated their lines.
        spec_path.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n")
        print(f"{spec_path}: moved lines written back")
    note = "nothing written" if dry else "every file restored byte for byte"
    print(" · ".join(f"{k} {v}" for k, v in sorted(tally.items())), "|", note)
    return 0 if set(tally) <= {"KILLED", "COMPILE", "HUNG", "PLACED"} else 1


if __name__ == "__main__":
    sys.exit(main())
