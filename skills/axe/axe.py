#!/usr/bin/env python3
"""Run from the project root. The agent supplies the plan and review judgments."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import shlex
import subprocess
import sys
import tempfile

ROOT = Path(".harness") if os.path.lexists(".harness") else Path(".axe")
PRD = ROOT / "PRD.md"
STATE = ROOT / "state.json"
MODES = ("phase", "task", "auto")
REVIEWERS = ("fresh", "self", "cross")
SKIP = {".git", ROOT.name, ".venv", "__pycache__", "node_modules", ".pytest_cache", ".DS_Store"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def text(value):
    require(isinstance(value, str) and value.strip(), "Expected nonempty text.")
    return value.strip()


def fingerprint():
    """Include untracked inputs, even outside Git. Never follow directory links."""
    digest = hashlib.sha256()
    def fail(error):
        raise error
    for base, dirs, files in os.walk(".", onerror=fail):
        dirs[:] = sorted(set(dirs) - SKIP)
        for name in dirs.copy():
            if (Path(base) / name).is_symlink():
                dirs.remove(name)
                files.append(name)
        for name in sorted(set(files) - SKIP):
            path = Path(base) / name
            if path.is_symlink():
                value = "link " + os.readlink(path)
            elif path.is_file():
                with path.open("rb") as src:
                    value = str(path.stat().st_mode) + hashlib.file_digest(src, "sha256").hexdigest()
            else:
                continue
            digest.update(os.fsencode(path) + b"\0" + os.fsencode(value) + b"\0")
    return digest.hexdigest()


def save(state, previous):
    with tempfile.NamedTemporaryFile(dir=ROOT, mode="w", delete=False) as out:
        tmp = Path(out.name)
        try:
            json.dump(state, out, indent=2, ensure_ascii=False)
            out.write("\n")
            out.flush()
            os.fsync(out.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        require((STATE.read_bytes() if STATE.exists() else None) == previous,
                "State changed in another session. Run status.")
        os.replace(tmp, STATE)
    finally:
        tmp.unlink(missing_ok=True)


def needs_task(work, current):
    pos = work.index(current)
    return current["kind"] == "integration" and (pos == 0 or work[pos-1]["kind"] != "task")


def records(state):
    require(state["version"] == 1, "Unsupported record version.")
    require(state["mode"] in MODES and state["reviewer"] in REVIEWERS and
            type(state["limit"]) is int and state["limit"] > 0, "Invalid settings.")
    require(isinstance(state["work"], list) and isinstance(state["decisions"], list),
            "Invalid project records.")
    for note in state["decisions"]:
        text(note)
    if state["scope"] is not None:
        require(len(text(state["scope"])) == 64, "Invalid scope.")
    work = state["work"]
    require(not work or (state["scope"] and work[-1]["kind"] == "integration"), "Invalid plan.")
    pending = False
    for item in work:
        text(item["title"])
        text(item["criterion"])
        require(item["kind"] in ("task", "integration") and
                item["stage"] in ("check", "review", "blocked", "approve", "done")
                and isinstance(item["history"], list), "Invalid work record.")
        if item["stage"] == "done":
            require(not pending, "Out-of-order completion.")
        else:
            require(not pending or (item["stage"] == "check" and not item["history"]),
                    "Out-of-order evidence.")
            pending = True
        for event in item["history"]:
            text(event["note"])
            require(event["result"] in ("pass", "fail", "fix", "accept", "release", "approved"),
                    "Invalid event.")
        if item["stage"] in ("review", "approve", "done"):
            size = {"review": 1, "approve": 2, "done": 3}[item["stage"]]
            evidence = item["history"][-size:]
            require([e["result"] for e in evidence] == ["pass", "accept", "approved"][:size]
                    and len(text(item["snapshot"])) == 64 and text(item["ticket"])
                    and item["snapshot"] == evidence[0]["snapshot"]
                    and (size == 1 or item["ticket"] == evidence[1]["ticket"]),
                    "Incomplete evidence.")
    return next((i for i in state["work"] if i["stage"] != "done"), None)


def describe(state, current, scope):
    print(f"Mode {state['mode']} | Reviewer {state['reviewer']} | Limit {state['limit']}")
    for note in state["decisions"]:
        print("Decision:", note)
    if state["scope"] != scope:
        print(f"Next: inspect {PRD} and approve" +
              (" --replan to archive the previous plan." if state["work"] else "."))
        return
    if not current:
        print("Next: add a phase." if not state["work"] else "Complete. All phases passed integration review.")
        return
    phase = next(i for i in state["work"] if i["kind"] == "integration" and i["stage"] != "done")
    print("Phase:", phase["title"])
    print(current["kind"].capitalize() + ":", current["title"])
    print("Check:", current["criterion"])
    if not current["history"]:
        print("No checks run.")
    for event in current["history"]:
        print(event["result"], event["note"])
    stage = current["stage"]
    if stage in ("approve", "review") and current["snapshot"] != fingerprint():
        print("Next: files changed. Run check again.")
    elif stage == "review":
        print(f"Next: {state['reviewer']} review. Ticket {current['ticket']}")
        print("Inspect the change, check evidence and apply the skill rules. Return accept or fix with reasons.")
    elif stage == "blocked":
        print("Blocked. A human must decide how to proceed. Record the decision with unblock.")
    elif stage == "approve":
        print("Next: get human approval and run approve.")
    elif needs_task(state["work"], current):
        print("Next: add a task.")
    else:
        print("Next: implement or repair as needed, then run check.")


def add(kind, title, criterion):
    return dict(kind=kind, title=text(title), criterion=text(criterion), stage="check", history=[])


def run(args):
    cmd = args.command
    require(not (ROOT.name == ".harness" and os.path.lexists(".axe")),
            "Both .axe and .harness exist. Choose one set of records before continuing.")
    require(not any(p.is_symlink() for p in (ROOT, STATE, PRD)), "Refusing linked AXE records.")
    if cmd == "init":
        require(args.limit > 0, "Limit must be positive.")
        content = args.prd.read_text() if args.prd else "# Product requirements\n\n" + text(args.idea) + "\n"
        text(content)
        existing = sorted(p.name for p in Path(".").iterdir() if p.name not in SKIP | {".agents", ".claude", ".gemini"})
        ROOT.mkdir()
        PRD.write_text(content)
        state = dict(version=1, mode=args.mode, reviewer=args.reviewer, limit=args.limit,
                     scope=None, work=[], decisions=[])
        save(state, None)
        print("Existing project. Inspect conventions and test commands in: " + ", ".join(existing[:15])
              if existing else "New project.")
        print(f"Refine {PRD} with your agent. Get approval before planning.")
        return

    raw = STATE.read_bytes()
    state = json.loads(raw)
    current = records(state)
    work = state["work"]
    content = PRD.read_bytes()
    text(content.decode())
    scope = hashlib.sha256(content).hexdigest()
    status = 0
    if cmd == "status":
        if args.all:
            for i, item in enumerate(work, 1):
                print(f"{i}. {item['kind']} [{item['stage']}] {item['title']} — {item['criterion']}")
        describe(state, current, scope)
        return
    if cmd == "approve" and state["scope"] != scope:
        require(not work or args.replan, "PRD changed. Use approve --replan to archive existing progress.")
        if work:
            state.setdefault("archives", []).append(dict(scope=state["scope"], work=work))
            state["work"] = []
        state["scope"] = scope
    elif cmd == "note":
        state["decisions"].append(text(args.reason))
    else:
        require(scope == state["scope"], "Approve the current PRD first.")
        if cmd in ("phase", "task"):
            if cmd == "phase":
                require(not work or len(work) >= 2 and work[-2]["kind"] == "task",
                        "Give the last phase at least one task.")
                work.append(add("integration", args.title, args.criterion))
            else:
                require(work and work[-1]["stage"] == "check" and not work[-1]["history"],
                        "Create an open phase first.")
                work.insert(-1, add("task", args.title, args.criterion))
        else:
            require(current is not None, "No open work.")
            require(not needs_task(work, current), "Add a task first.")
            stage = current["stage"]
            history = current["history"]
            if cmd == "check":
                require(stage != "blocked", "Human decision required.")
                command = args.argv
                if command[:1] == ["--"]:
                    command = command[1:]
                require(command, "Use check -- PROGRAM ARG ...")
                before = fingerprint()
                status = subprocess.run(command).returncode
                require(STATE.read_bytes() == raw and PRD.read_bytes() == content, "Project records changed during check.")
                after = fingerprint()
                note = f"{shlex.join(command)} (exit {status})"
                if after != before:
                    note += " Files changed during check. Run a stable check."
                    status = 1
                history.append(dict(result="fail" if status else "pass", note=note, snapshot=after))
                current.update(snapshot=after, stage="check" if status else "review", ticket=secrets.token_hex(6))
            elif cmd == "unblock":
                require(stage == "blocked", "No blocker to release.")
                history.append(dict(result="release", note=text(args.reason)))
                current["stage"] = "check"
            else:
                require(stage == ("review" if cmd == "review" else "approve"), "Wrong step. Run status.")
                require(current["snapshot"] == fingerprint(), "Files changed. Run check again.")
                if cmd == "review":
                    require(args.ticket == current["ticket"], "Expired or incorrect review ticket.")
                    history.append(dict(result=args.verdict, note=text(args.reason), ticket=args.ticket))
                    if args.verdict == "fix":
                        last = max((i for i,e in enumerate(history) if e["result"] == "release"), default=-1)
                        rounds = sum(e["result"] == "fix" for e in history[last+1:])
                        current["stage"] = "blocked" if rounds >= state["limit"] else "check"
                    else:
                        current["stage"] = "approve"
                if current["stage"] == "approve":
                    human = cmd == "approve"
                    gate = "task" if current["kind"] == "task" else "phase"
                    if human or state["mode"] != gate:
                        history.append(dict(result="approved", note="Human approval" if human else "Automatic"))
                        current["stage"] = "done"
    next_item = records(state)
    save(state, raw)
    describe(state, next_item, scope)
    return 1 if status else 0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="Start with a PRD or idea")
    group = init.add_mutually_exclusive_group(required=True)
    group.add_argument("--idea")
    group.add_argument("--prd", type=Path)
    init.add_argument("--mode", choices=MODES, default="phase")
    init.add_argument("--reviewer", choices=REVIEWERS, default="fresh")
    init.add_argument("--limit", type=int, default=3)
    sub.add_parser("status", help="Show current work and handoff").add_argument("--all", action="store_true", help="Include the full plan in execution order")
    sub.add_parser("approve", help="Record human approval").add_argument("--replan", action="store_true")
    for name in ("phase", "task"):
        item = sub.add_parser(name, help="Append a " + name)
        item.add_argument("title")
        item.add_argument("criterion")
    sub.add_parser("check", help="Run an inspected command").add_argument("argv", nargs=argparse.REMAINDER)
    review = sub.add_parser("review", help="Record the selected reviewer's verdict")
    review.add_argument("ticket")
    review.add_argument("verdict", choices=("accept", "fix"))
    review.add_argument("reason")
    for name in ("note", "unblock"):
        sub.add_parser(name).add_argument("reason")
    try:
        return run(p.parse_args())
    except (KeyError, IndexError, TypeError, AttributeError, json.JSONDecodeError, UnicodeError):
        p.error(f"Invalid project record. Inspect {ROOT} and restore a known good copy.")
    except (OSError, ValueError) as error:
        p.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
