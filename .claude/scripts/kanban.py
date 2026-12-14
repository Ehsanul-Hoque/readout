"""Read and update a kanban.json without loading the whole file into the conversation.

    python3 -I .claude/scripts/kanban.py phase  <feature-folder>
    python3 -I .claude/scripts/kanban.py next   <kanban.json>
    python3 -I .claude/scripts/kanban.py list   <kanban.json> [--cycle NAME]
    python3 -I .claude/scripts/kanban.py show   <kanban.json> ID
    python3 -I .claude/scripts/kanban.py tidy   <kanban.json>
    python3 -I .claude/scripts/kanban.py update <kanban.json> ID [--status S] [--commit SHA[,SHA]]
                                                  [--blocked-on TEXT | --unblock] [--step TEXT]...

phase  - which /feature phase a feature folder is in; for phase 3 it also prints the next item.
next   - the next actionable item as JSON (the /feature Phase 3 rules), or NONE.
list   - one line per item: id, status, cycle, description.
show   - one item as JSON.
update - change status, commit, blocked_on, or append actual_steps; `steps` is never touched.
tidy   - rewrite every item with its keys in the canonical order (save() always does this).

Run validate_kanban.py after any update.
"""

import argparse
import json
import sys
from pathlib import Path

CATEGORY_ORDER = {"fix": 0, "refactor": 1, "task": 2, "review": 3}
TERMINAL = {"done", "to-be-tested", "superseded"}
STATUSES = {"todo", "in-progress", "to-be-tested", "done", "superseded", "blocked"}


def load(path: str) -> list[dict]:
    text = Path(path).read_text(encoding="utf-8").strip()
    return json.loads(text) if text else []


# Every item is written with its keys in this order, however it was built; unknown keys go last.
KEY_ORDER = [
    "_comment", "id", "category", "priority", "cycle", "depends_on", "description", "steps",
    "actual_steps", "commit", "verify", "found_in", "status", "blocked_on", "created",
    "supersedes", "superseded_by",
]


def ordered(item: dict) -> dict:
    rank = {key: n for n, key in enumerate(KEY_ORDER)}
    return dict(sorted(item.items(), key=lambda kv: rank.get(kv[0], len(KEY_ORDER))))


def save(path: str, items: list[dict]) -> None:
    text = json.dumps([ordered(i) for i in items], indent=4, ensure_ascii=False)
    Path(path).write_text(text + "\n", encoding="utf-8")


def as_list(value) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def next_item(items: list[dict]) -> dict | None:
    status = {i["id"]: i.get("status") for i in items}
    eligible = [
        i
        for i in items
        if i.get("status") in ("todo", "in-progress")
        and all(status.get(dep) == "done" for dep in as_list(i.get("depends_on")))
    ]
    eligible.sort(key=lambda i: (CATEGORY_ORDER.get(i.get("category"), 9), i.get("priority", 0)))
    return eligible[0] if eligible else None


def has_content(path: Path) -> bool:
    """A template file holding only `[//]: #` comments or a bare heading counts as empty."""
    if not path.exists():
        return False
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("[//]: #") and line not in ("## Progress log", "[", "]"):
            return True
    return False


def cmd_phase(args) -> int:
    folder = Path(args.folder)
    kanban = folder / "kanban.json"
    if not folder.exists():
        print("phase 0: folder does not exist")
    elif not has_content(folder / "prd.md"):
        print("phase 1: prd.md is empty" + ("" if has_content(folder / "idea.md") else " (and so is idea.md)"))
    elif not load(kanban):
        print("phase 2: kanban.json is empty")
    else:
        items = load(kanban)
        open_items = [i for i in items if i.get("status") not in TERMINAL]
        if not open_items:
            print("phase 4: all items terminal" + ("; qa.md already written" if has_content(folder / "qa.md") else ""))
        else:
            item = next_item(items)
            if item is None:
                blocked = [i["id"] for i in open_items if i.get("status") == "blocked"]
                waiting = [i["id"] for i in open_items if i.get("status") != "blocked"]
                print(f"phase 3: nothing actionable; blocked={blocked} waiting_on_dependencies={waiting}")
            else:
                print("phase 3: next item")
                print(json.dumps(item, indent=2, ensure_ascii=False))
    return 0


def cmd_next(args) -> int:
    item = next_item(load(args.kanban))
    print(json.dumps(item, indent=2, ensure_ascii=False) if item else "NONE")
    return 0


def cmd_list(args) -> int:
    for i in load(args.kanban):
        if args.cycle and i.get("cycle") != args.cycle:
            continue
        cycle = f" [{i['cycle']}]" if i.get("cycle") else ""
        print(f"{i['id']:<12} {i.get('status', '?'):<13}{cycle} {i.get('description', '')}")
    return 0


def find(items: list[dict], item_id: str) -> dict:
    for i in items:
        if i.get("id") == item_id:
            return i
    sys.exit(f"no item {item_id}")


def cmd_show(args) -> int:
    print(json.dumps(find(load(args.kanban), args.id), indent=2, ensure_ascii=False))
    return 0


def cmd_tidy(args) -> int:
    items = load(args.kanban)
    save(args.kanban, items)
    print(f"{len(items)} items written in key order")
    return 0


def cmd_update(args) -> int:
    items = load(args.kanban)
    item = find(items, args.id)
    if args.status:
        if args.status not in STATUSES:
            sys.exit(f"status must be one of {sorted(STATUSES)}")
        item["status"] = args.status
    if args.commit:
        shas = [s.strip() for s in args.commit.split(",") if s.strip()]
        item["commit"] = shas[0] if len(shas) == 1 else shas
    if args.blocked_on:
        item["status"] = "blocked"
        item["blocked_on"] = args.blocked_on
    if args.unblock:
        item.pop("blocked_on", None)
    item.setdefault("actual_steps", []).extend(args.step or [])
    save(args.kanban, items)
    print(f"{item['id']}: status={item.get('status')} commit={item.get('commit')} "
          f"actual_steps={len(item['actual_steps'])}")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("phase")
    p.add_argument("folder")
    p.set_defaults(func=cmd_phase)

    p = sub.add_parser("next")
    p.add_argument("kanban")
    p.set_defaults(func=cmd_next)

    p = sub.add_parser("list")
    p.add_argument("kanban")
    p.add_argument("--cycle")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("show")
    p.add_argument("kanban")
    p.add_argument("id")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("tidy")
    p.add_argument("kanban")
    p.set_defaults(func=cmd_tidy)

    p = sub.add_parser("update")
    p.add_argument("kanban")
    p.add_argument("id")
    p.add_argument("--status")
    p.add_argument("--commit", help="one SHA, or several separated by commas")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--blocked-on", help="sets status to blocked with this reason")
    group.add_argument("--unblock", action="store_true", help="removes blocked_on")
    p.add_argument("--step", action="append", help="append one actual_steps entry (repeatable)")
    p.set_defaults(func=cmd_update)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
