#!/usr/bin/env python3
"""Validate a kanban.json against the format in .claude/skills/generate-kanban/SKILL.md.

Usage:
    python3 -I .claude/scripts/validate_kanban.py <path/to/kanban.json> [--repo <git dir>] [--legacy]

Optional `cycle` field: once any item has one, every item needs one, and every cycle must have a
review item that follows all of the cycle's non-superseded items through depends_on.

Errors make the exit status 1; warnings do not. --legacy treats the fields added on 2026-10-27
(actual_steps, commit, verify, found_in) as optional, for kanbans written before them.
Only the standard library is used, and nothing is written.
"""
import json
import re
import subprocess
import sys

STATUSES = {"todo", "in-progress", "to-be-tested", "done", "superseded", "blocked"}
CATEGORIES = {"task": "TASK", "fix": "FIX", "refactor": "REFACTOR", "review": "REVIEW"}
VERIFY = {"host-test", "mutation-checked", "device", "real-api", "deployed", "docs-only", "review"}
FOUND_IN_FREE = {"maintainer", "planning"}
SHA = re.compile(r"^[0-9a-f]{7,40}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ID = re.compile(r"^(TASK|FIX|REFACTOR|REVIEW)-\d{3}$")


def as_list(value):
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    legacy = "--legacy" in argv
    repo = None
    if "--repo" in argv:
        repo = argv[argv.index("--repo") + 1]
        args = [a for a in args if a != repo]
    if len(args) != 1:
        print(__doc__)
        return 2
    path = args[0]
    errors, warnings = [], []

    def err(item_id, text):
        errors.append(f"{item_id}: {text}")

    def warn(item_id, text):
        warnings.append(f"{item_id}: {text}")

    try:
        with open(path, encoding="utf-8") as f:
            items = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"ERROR: cannot read {path}: {e}")
        return 1
    if not isinstance(items, list):
        print("ERROR: the top level must be a list of items")
        return 1

    by_id = {}
    for i, item in enumerate(items):
        item_id = item.get("id", f"<item {i}>") if isinstance(item, dict) else f"<item {i}>"
        if not isinstance(item, dict):
            err(item_id, "not an object")
            continue
        if not isinstance(item.get("id"), str) or not ID.match(item["id"]):
            err(item_id, "id must look like TASK-001 / FIX-001 / REFACTOR-001 / REVIEW-001")
        elif item["id"] in by_id:
            err(item_id, "duplicate id")
        else:
            by_id[item["id"]] = item

    def sha_exists(sha):
        if repo is None:
            return True
        r = subprocess.run(["git", "-C", repo, "cat-file", "-e", f"{sha}^{{commit}}"], capture_output=True)
        return r.returncode == 0

    for item_id, item in by_id.items():
        category = item.get("category")
        if category not in CATEGORIES:
            err(item_id, f"category must be one of {sorted(CATEGORIES)}")
        elif not item_id.startswith(CATEGORIES[category] + "-"):
            err(item_id, f"id prefix does not match category '{category}'")
        if not isinstance(item.get("priority"), int):
            err(item_id, "priority must be an integer")
        if not isinstance(item.get("description"), str) or not item["description"].strip():
            err(item_id, "description is missing")
        if not isinstance(item.get("created"), str) or not DATE.match(item["created"]):
            err(item_id, "created must be YYYY-MM-DD")

        status = item.get("status")
        if status not in STATUSES:
            err(item_id, f"status must be one of {sorted(STATUSES)}")
        if status == "blocked":
            if not isinstance(item.get("blocked_on"), str) or not item["blocked_on"].strip():
                err(item_id, "a blocked item needs a non-empty blocked_on")
        elif item.get("blocked_on"):
            warn(item_id, "blocked_on set on an item that is not blocked")

        steps = item.get("steps")
        if not isinstance(steps, list) or not steps or not all(isinstance(s, str) for s in steps):
            err(item_id, "steps must be a non-empty list of strings")
        elif category != "review" and "commit" not in steps[-1].lower():
            warn(item_id, "the last planned step does not mention a commit")
        elif any("Amended while building" in s for s in steps) and not legacy:
            warn(item_id, "amendments belong in actual_steps, not steps")

        deps = item.get("depends_on")
        if deps is not None and not isinstance(deps, (str, list)):
            err(item_id, "depends_on must be null, an id, or a list of ids")
        for dep in as_list(deps):
            if not isinstance(dep, str):
                err(item_id, f"depends_on entry {dep!r} is not an id")
            elif dep == item_id:
                err(item_id, "depends on itself")
            elif dep not in by_id:
                err(item_id, f"depends_on {dep} does not exist")

        for link in ("supersedes", "superseded_by"):
            target = item.get(link)
            if target is not None and target not in by_id:
                err(item_id, f"{link} {target} does not exist")
        if status == "superseded" and not item.get("superseded_by"):
            err(item_id, "a superseded item needs superseded_by")

        has = lambda key: key in item  # noqa: E731
        missing = [k for k in ("actual_steps", "commit", "verify") if not has(k)]
        if category == "fix" and not has("found_in"):
            missing.append("found_in")
        for key in missing:
            (warn if legacy else err)(item_id, f"missing field {key}")

        actual = item.get("actual_steps")
        if actual is not None and (not isinstance(actual, list) or not all(isinstance(s, str) for s in actual)):
            err(item_id, "actual_steps must be a list of strings")
        if status == "done" and has("actual_steps") and not actual:
            err(item_id, "a done item needs its actual_steps filled")
        if status in ("todo",) and actual:
            warn(item_id, "actual_steps filled on an item still todo")

        commit = item.get("commit")
        if commit is not None and not isinstance(commit, (str, list)):
            err(item_id, "commit must be null, a SHA, or a list of SHAs")
        for sha in as_list(commit):
            if not isinstance(sha, str) or not SHA.match(sha):
                err(item_id, f"commit {sha!r} is not a SHA")
            elif not sha_exists(sha):
                err(item_id, f"commit {sha} is not in the repository")
        if status == "done" and has("commit") and not commit and category != "review":
            if not any("no commit" in s.lower() for s in as_list(actual)):
                err(item_id, "a done item needs a commit, or an actual_steps entry saying why there is none")

        verify = item.get("verify")
        if verify is not None:
            if not isinstance(verify, list) or not verify:
                err(item_id, "verify must be a non-empty list")
            else:
                for v in verify:
                    if v not in VERIFY:
                        err(item_id, f"verify value {v!r} not in {sorted(VERIFY)}")

        found_in = item.get("found_in")
        if found_in is not None and found_in not in by_id and found_in not in FOUND_IN_FREE:
            err(item_id, f"found_in {found_in!r} must be an item id or one of {sorted(FOUND_IN_FREE)}")

    # Cycles in depends_on.
    state = {}

    def visit(node, trail):
        state[node] = "visiting"
        for dep in as_list(by_id[node].get("depends_on")):
            if dep not in by_id:
                continue
            if state.get(dep) == "visiting":
                err(node, "dependency cycle: " + " -> ".join(trail + [node, dep]))
            elif dep not in state:
                visit(dep, trail + [node])
        state[node] = "done"

    for node in by_id:
        if node not in state:
            visit(node, [])

    # Optional `cycle` grouping: a kanban split into cycles (one branch + PR each) must give every
    # item a cycle, and close every cycle with one review item that follows all of the cycle's work.
    if any(isinstance(it, dict) and "cycle" in it for it in items):
        def ancestors(node, seen):
            for dep in as_list(by_id[node].get("depends_on")):
                if dep in by_id and dep not in seen:
                    seen.add(dep)
                    ancestors(dep, seen)
            return seen

        cycles = {}
        for item_id, item in by_id.items():
            cycle = item.get("cycle")
            if not isinstance(cycle, str) or not cycle.strip():
                err(item_id, "cycle must be a non-empty string once any item in the kanban has one")
                continue
            cycles.setdefault(cycle, []).append(item_id)
        for cycle, ids in cycles.items():
            reviews = [i for i in ids if by_id[i].get("category") == "review"]
            work = [i for i in ids if by_id[i].get("category") != "review"
                    and by_id[i].get("status") != "superseded"]
            if not reviews:
                err(f"cycle {cycle!r}", "has no review item; every cycle ends with one")
                continue
            if len(reviews) > 1:
                warn(f"cycle {cycle!r}", f"has {len(reviews)} review items: {', '.join(reviews)}")
            for review in reviews:
                missing = [i for i in work if i not in ancestors(review, set())]
                if missing:
                    err(review, f"must follow every item in cycle {cycle!r} through depends_on; "
                                f"not reached: {', '.join(missing)}")
                last = max((by_id[i].get("priority", 0) for i in work), default=0)
                if isinstance(last, int) and by_id[review].get("priority", 0) <= last:
                    warn(review, f"priority should be lower (a larger number) than every item in cycle {cycle!r}")

    for line in errors:
        print(f"ERROR   {line}")
    for line in warnings:
        print(f"warning {line}")
    print(f"{len(by_id)} items, {len(errors)} errors, {len(warnings)} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
