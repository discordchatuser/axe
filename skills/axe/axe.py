#!/usr/bin/env python3
"""Run from the project root. The agent supplies the plan and review judgments."""
import argparse
import ast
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
LEVELS = ("Easy", "Medium", "Hard")
SKIP = {".git", ROOT.name, ".venv", "__pycache__", "node_modules", ".pytest_cache", ".DS_Store"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def text(value):
    require(isinstance(value, str) and value.strip(), "Expected nonempty text.")
    return value.strip()


def brief(value):
    require(isinstance(value, str) and value.isprintable() and len(value) <= 240,
            "Use one line of at most 240 characters.")
    return text(value)


def check_command(command):
    require(command, "Use check -- PROGRAM ARG ...")
    program = Path(command[0]).name.lower().removesuffix(".exe")
    require(program != "true", "Choose a check that exercises the criterion.")
    # shortcut: catch inline Python no-ops. Leave task-specific coverage to the reviewer.
    if not program.startswith("python") or "-c" not in command[1:-1]:
        return
    index = command.index("-c")
    if any(not opt.startswith("-") or opt in ("-m", "--") for opt in command[1:index]):
        return
    try:
        body = ast.parse(command[index + 1]).body
    except SyntaxError:
        return  # Let the actual interpreter report syntax errors.
    require(any(not isinstance(node, (ast.Import, ast.ImportFrom, ast.Pass)) for node in body),
            "An import or pass alone proves no behavior. Check an observable result.")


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


def replace(path, content, previous):
    tmp = tempfile.NamedTemporaryFile(dir=ROOT, mode="w", encoding="utf-8", newline="\n", delete=False)
    try:
        with tmp as out:
            out.write(content)
            out.flush()
            os.fsync(out.fileno())
        require(not path.is_symlink() and (path.read_bytes() if path.exists() else None) == previous,
                f"{path} changed in another session. Run status.")
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def task_line(item, recap=False):
    line = item["title"]
    if item.get("estimates"):
        line += " — " + " → ".join(f"{e['difficulty']} ({e['reason']})" for e in item["estimates"])
    if recap and item["stage"] == "done":
        accepted, approved = item["history"][-2:]
        line += f" — {accepted['note']} | Passed: {item['criterion']} | {approved['note']}"
    return " ".join(line.splitlines())


def proof_dir(ticket):
    require(len(ticket) == 12 and all(c in "0123456789abcdef" for c in ticket), "Invalid proof ticket.")
    folder = ROOT / "proof" / ticket
    require(not folder.parent.is_symlink() and not folder.is_symlink(), "Refusing linked proof directory.")
    return folder


def validate_cases(rows):
    require(isinstance(rows, list) and rows, "Expected at least one evidence row.")
    for row in rows:
        require(isinstance(row, list) and len(row) == 3, "Invalid evidence row.")
        for value in row:
            brief(value)


def proof_digest(ticket, cases):
    folder = proof_dir(ticket)
    digest = hashlib.sha256()
    for expected, observed, name in cases:
        path = folder / name
        brief(str(path))
        require(path.name == name and not path.is_symlink() and path.is_file()
                and path.stat().st_nlink == 1 and path.stat().st_size,
                "Use a nonempty, unlinked proof file in the ticket directory.")
        digest.update(json.dumps([expected, observed, name]).encode())
        with path.open("rb") as src:
            digest.update(hashlib.file_digest(src, "sha256").digest())
    return digest.hexdigest()


def proof_current(ticket, passed):
    try:
        return "tested" in passed and proof_digest(ticket, passed["tested"]) == passed["proof"]
    except (OSError, ValueError):
        return False


def proof_lines(verdict):
    for expected, observed, source in verdict.get("evidence", []):
        yield f"Expected: {expected} | Observed: {observed} | Evidence: {source} | Review: {verdict['via']}"


def save(state, previous):
    replace(STATE, json.dumps(state, indent=2, ensure_ascii=False) + "\n", previous)
    path = ROOT / "TASKS.md"
    header = "# AXE tasks\n\nGenerated from state.json. Changes will be overwritten.\n"
    try:
        prior = None
        if os.path.lexists(path):
            require(not path.is_symlink() and path.is_file() and path.stat().st_nlink == 1,
                    "Linked or non-regular file.")
            prior = path.read_bytes()
            require(prior.startswith((header.encode(), header.replace("\n", "\r\n").encode())), "File belongs to the project.")
        lines = [header]
        decisions = [item["history"][-2]["decision"] for item in state["work"]
                     if item["stage"] == "done" and "decision" in item["history"][-2]]
        if decisions:
            lines.append("\n## Decisions\n\n")
            lines.extend(f"    {decision}\n" for decision in decisions)
        for section, done in (("Verified", True), ("Pending", False)):
            lines.append(f"\n## {section}\n\n")
            for item in state["work"]:
                if (item["stage"] == "done") != done:
                    continue
                if item["kind"] == "integration":
                    if not done or "evidence" not in item["history"][-2]:
                        continue
                    lines.append("    Integration: " + task_line(item) + "\n")
                else:
                    lines.append("    " + task_line(item, recap=True) + "\n")
                if done:
                    lines.extend(f"      {line}\n" for line in proof_lines(item["history"][-2]))
        replace(path, "".join(lines), prior)
    except (OSError, ValueError) as error:
        print(f"State saved. Could not refresh {path}: {error}", file=sys.stderr)


def estimate(item, args):
    if args.difficulty is not None or args.reason is not None:
        require(item["kind"] == "task" and args.difficulty and args.reason,
                "Use --difficulty and --reason together on a task.")
        estimates = item.setdefault("estimates", [])
        require(not estimates or LEVELS.index(args.difficulty) > LEVELS.index(estimates[-1]["difficulty"]),
                "Only increase difficulty when new evidence warrants it.")
        estimates.append(dict(difficulty=args.difficulty, reason=text(args.reason)))


def needs_task(work, current):
    if current["kind"] != "integration":
        return False
    pos = work.index(current)
    return pos == 0 or work[pos-1]["kind"] != "task"


def records(state):
    require(state["version"] == 1, "Unsupported record version.")
    require(state["mode"] in MODES and state["reviewer"] in REVIEWERS and
            type(state["limit"]) is int and state["limit"] > 0, "Invalid settings.")
    require(isinstance(state["work"], list) and isinstance(state["decisions"], list),
            "Invalid project records.")
    for note in state["decisions"]:
        text(note)
    if "verify" in state:
        brief(state["verify"])
    if state["scope"] is not None:
        require(len(text(state["scope"])) == 64, "Invalid scope.")
    if "approved_prd" in state:
        require(hashlib.sha256(state["approved_prd"].encode()).hexdigest() == state["scope"],
                "Stored approval does not match its PRD.")
    work = state["work"]
    require(not work or (state["scope"] and work[-1]["kind"] == "integration"), "Invalid plan.")
    pending = False
    for item in work:
        text(item["title"])
        text(item["criterion"])
        require(item["kind"] in ("task", "integration") and
                item["stage"] in ("check", "review", "blocked", "approve", "done")
                and isinstance(item["history"], list), "Invalid work record.")
        if "estimates" in item:
            estimates = item["estimates"]
            require(item["kind"] == "task" and isinstance(estimates, list) and estimates,
                    "Invalid task estimates.")
            previous = -1
            for entry in estimates:
                text(entry["reason"])
                require(entry["difficulty"] in LEVELS[previous + 1:], "Invalid task difficulty or increase.")
                previous = LEVELS.index(entry["difficulty"])
        if item["stage"] == "done":
            require(not pending, "Out-of-order completion.")
        else:
            require(not pending or (item["stage"] == "check" and not item["history"]),
                    "Out-of-order evidence.")
            pending = True
        for event in item["history"]:
            text(event["note"])
            if "tested" in event or "proof" in event:
                require(event["result"] == "pass" and len(text(event["proof"])) == 64, "Invalid Tester evidence.")
                validate_cases(event["tested"])
            if "via" in event:
                require(event["result"] in ("fix", "accept") and
                        (event["via"] == state["reviewer"] or
                         event["via"] == "handoff" and state["reviewer"] != "self"),
                        "Review method does not match the project settings.")
            if "evidence" in event:
                require(event["result"] == "accept" and "via" in event, "Only acceptance can include evidence.")
                validate_cases(event["evidence"])
            for key in ("verify", "decision"):
                if key in event:
                    require(event["result"] == "accept", "Only accepted reviews can include guidance or decisions.")
                    brief(event[key])
            if "retry" in event:
                text(event["retry"])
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


def describe(state, current, scope, full=False, *, snapshot=None):
    print(f"Mode {state['mode']} | Reviewer {state['reviewer']} | Limit {state['limit']}")
    decisions = state["decisions"]
    if not full and len(decisions) > 1:
        print(f"Showing the latest of {len(decisions)} decisions. Check status --all for constraints.")
    for note in decisions if full else decisions[-1:]:
        print("Decision:", note)
    if state["scope"] != scope:
        print(f"Next: inspect {PRD} and approve" +
              (" --replan to archive the previous plan." if state["work"] else "."))
        return
    last = next((i for i in reversed(state["work"]) if i["kind"] == "task" and i["stage"] == "done"), None)
    if last:
        print("Last verified task:", task_line(last, recap=True))
    if not current:
        print("Next: add a phase." if not state["work"] else "Complete. All phases passed integration review.")
        return
    phase = next(i for i in state["work"] if i["kind"] == "integration" and i["stage"] != "done")
    print("Phase:", phase["title"])
    print(current["kind"].capitalize() + ":", task_line(current))
    print("Check:", current["criterion"])
    history = current["history"]
    if not history:
        print("No checks run.")
    elif not full:
        latest = next((e for e in reversed(history) if e["result"] in ("pass", "fail")), None)
        # Preserve outstanding findings even when a later check failed.
        history = [e for e in history if e is latest or e is history[-1]
                   or (e["result"] in ("fix", "release") and current["stage"] != "approve")]
        if len(history) < len(current["history"]):
            print("Earlier attempts available in status --all.")
    for event in history:
        if "retry" in event:
            print("Retry:", event["retry"])
        print(event["result"], event["note"])
    stage = current["stage"]
    if stage in ("approve", "review"):
        if current["snapshot"] != (snapshot or fingerprint()):
            print("Next: files changed. Run check again.")
            return
        passed = history[-2 if stage == "approve" else -1]
        if snapshot is None and "tested" in passed and not proof_current(current["ticket"], passed):
            print("Next: missing or changed proof. Recheck and test again.")
            return
    if stage == "review":
        folder = proof_dir(current["ticket"])
        if not folder.is_dir():
            print("Next: missing proof directory. Run check again.")
            return
        if "tested" not in history[-1]:
            print(f"Next: run Tester. Ticket {current['ticket']} Proof: {folder}")
            return
        for expected, observed, name in history[-1]["tested"]:
            print(f"Tester: {expected} | Observed: {observed} | Evidence: {folder / name}")
        print(f"Next: {state['reviewer']} review. Ticket {current['ticket']}")
        print("Return accept with expected behavior, observed result and source per case, or fix with findings.")
    elif stage == "blocked":
        print("Blocked. A human must decide how to proceed. Record the decision with unblock.")
    elif stage == "approve":
        if "evidence" not in history[-1] or "tested" not in current["history"][-2]:
            print("Next: legacy review lacks evidence. Recheck and review again.")
            return
        for line in proof_lines(history[-1]):
            print(line)
        print(f"Next: get human approval for this result. Ticket {current['ticket']}")
    elif history and history[-1]["result"] in ("pass", "accept"):
        print("Next: decision changed. Recheck and review under the new constraints.")
    elif needs_task(state["work"], current):
        print("Next: add a task.")
    else:
        if sum(e["result"] in ("fail", "fix") for e in current["history"]) >= 2:
            print("If two failed fixes share the same assumption, test it before another edit.")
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
    prd = content.decode()
    text(prd)
    scope = hashlib.sha256(content).hexdigest()
    status = 0
    snapshot = None
    if cmd == "status":
        if "verify" in state:
            print("Project check:", state["verify"])
        if args.all:
            for i, item in enumerate(work, 1):
                print(f"{i}. {item['kind']} [{item['stage']}] {task_line(item)} — {item['criterion']}")
                if item["stage"] == "done":
                    verdict = item["history"][-2]
                    if "decision" in verdict:
                        print("   Decision:", verdict["decision"])
                    for line in proof_lines(verdict):
                        print("  ", line)
        describe(state, current, scope, args.all)
        return
    if state["scope"] == scope:
        state.setdefault("approved_prd", prd)  # Capture a legacy brief while its hash still matches.
    if cmd == "approve" and args.ticket is None:
        require(state["scope"] != scope, "PRD unchanged. Use approve --ticket TICKET for reviewed work.")
        require(not args.replan or work, "There is no plan to archive.")
        require(not work or args.replan, "PRD changed. Use approve --replan to archive existing progress.")
        if state["scope"] is not None:
            previous = state.get("approved_prd")
            if previous is None:
                print("Legacy approval has no saved PRD text. Keep the original backup.", file=sys.stderr)
            state.setdefault("archives", []).append(dict(scope=state["scope"], prd=previous, work=work))
            state["work"] = []
        state.update(scope=scope, approved_prd=prd)
    elif cmd == "note":
        state["decisions"].append(text(args.reason))
        if current and current["stage"] in ("review", "approve"):
            current["stage"] = "check"
            current.pop("ticket")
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
                task = add("task", args.title, args.criterion)
                estimate(task, args)
                work.insert(-1, task)
        else:
            require(current is not None, "No open work.")
            require(not needs_task(work, current), "Add a task first.")
            stage = current["stage"]
            history = current["history"]
            if cmd == "check":
                require(stage != "blocked", "Human decision required.")
                estimate(current, args)
                command = args.argv
                if command[:1] == ["--"]:
                    command = command[1:]
                check_command(command)
                before = fingerprint()
                label = shlex.join(command)
                retry = text(args.retry) if args.retry is not None else None
                if history and history[-1]["result"] == "fail":
                    last = history[-1]
                    if last.get("snapshot") == before and last["note"].rpartition(" (exit ")[0] == label:
                        require(retry and retry != last.get("retry"),
                                "Same check failed on unchanged files. Change the approach or give new evidence with --retry.")
                status = subprocess.run(command).returncode
                require(STATE.read_bytes() == raw and PRD.read_bytes() == content, "Project records changed during check.")
                snapshot = fingerprint()
                note = f"{label} (exit {status})"
                if snapshot != before:
                    note += " Files changed during check. Run a stable check."
                    status = 1
                # Compare retry inputs even if the failed check wrote files. A pass requires identical snapshots.
                history.append(dict(result="fail" if status else "pass", note=note, snapshot=before))
                if retry:
                    history[-1]["retry"] = retry
                current.update(snapshot=snapshot, stage="check" if status else "review", ticket=secrets.token_hex(6))
                if not status:
                    proof_dir(current["ticket"]).mkdir(mode=0o700, parents=True)
            elif cmd == "unblock":
                require(stage == "blocked", "No blocker to release.")
                history.append(dict(result="release", note=text(args.reason)))
                current["stage"] = "check"
            else:
                require(stage == ("approve" if cmd == "approve" else "review"), "Wrong step. Run status.")
                require(args.ticket == current["ticket"], "Expired or incorrect review ticket.")
                snapshot = fingerprint()
                require(current["snapshot"] == snapshot, "Files changed. Run check again.")
                passed = history[-2 if cmd == "approve" else -1]
                if cmd == "test":
                    require("tested" not in passed, "Tester already reported. Run check again.")
                    if args.evidence:
                        validate_cases(args.evidence)
                        passed["proof"] = proof_digest(args.ticket, args.evidence)
                        passed["tested"] = args.evidence
                    else:
                        history.append(dict(result="fix", note="Tester: " + brief(args.fail), ticket=args.ticket))
                elif cmd == "review" and args.verdict == "fix":
                    require("tested" in passed, "Run Tester before review.")
                    require(not (args.evidence or args.verify or args.decision), "Only acceptance can add evidence or guidance.")
                    history.append(dict(result="fix", note=text(args.reason), ticket=args.ticket, via=args.via))
                else:
                    require(proof_current(args.ticket, passed),
                            "Missing or changed Tester evidence. Recheck and test again.")
                if cmd == "review" and args.verdict == "accept":
                    history.append(dict(result=args.verdict, note=text(args.reason), ticket=args.ticket, via=args.via))
                    folder = proof_dir(args.ticket)
                    history[-1]["evidence"] = [[e, o, str(folder / name)] for e, o, name in passed["tested"]]
                    history[-1]["evidence"].extend(args.evidence or [])
                    for key in ("verify", "decision"):
                        value = getattr(args, key)
                        if value is not None:
                            history[-1][key] = brief(value)
                    current["stage"] = "approve"
                if history[-1]["result"] == "fix":
                    last = max((i for i,e in enumerate(history) if e["result"] == "release"), default=-1)
                    rounds = sum(e["result"] == "fix" for e in history[last+1:])
                    current["stage"] = "blocked" if rounds >= state["limit"] else "check"
                if current["stage"] == "approve":
                    require("evidence" in history[-1], "Legacy review lacks evidence. Recheck and review again.")
                    human = cmd == "approve"
                    gate = "task" if current["kind"] == "task" else "phase"
                    if human or state["mode"] != gate:
                        if "verify" in history[-1]:
                            state["verify"] = history[-1]["verify"]
                        history.append(dict(result="approved", note="Human approval" if human else "Automatic"))
                        current["stage"] = "done"
    next_item = records(state)
    save(state, raw)
    describe(state, next_item, scope, snapshot=snapshot)
    return 1 if status else 0


def main():
    if sys.version_info < (3, 11):
        sys.exit("AXE needs Python 3.11+. Run axe.py with a newer Python interpreter.")
    sys.stdout.reconfigure(errors="backslashreplace")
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
    approval = sub.add_parser("approve", help="Record human approval").add_mutually_exclusive_group()
    approval.add_argument("--replan", action="store_true")
    approval.add_argument("--ticket", help="Ticket shown with the result awaiting approval")
    phase = sub.add_parser("phase", help="Append a phase")
    task = sub.add_parser("task", help="Append a task")
    for item in (phase, task):
        item.add_argument("title")
        item.add_argument("criterion")
    check = sub.add_parser("check", help="Run an inspected command")
    check.add_argument("--retry", help="New evidence for repeating a failed check on unchanged files")
    check.add_argument("argv", nargs=argparse.REMAINDER)
    for parser in (task, check):
        parser.add_argument("--difficulty", choices=LEVELS, type=str.capitalize)
        parser.add_argument("--reason")
    test = sub.add_parser("test", help="Record runtime proof or a Tester finding")
    test.add_argument("ticket")
    result = test.add_mutually_exclusive_group(required=True)
    result.add_argument("--evidence", nargs=3, action="append", metavar=("EXPECTED", "OBSERVED", "FILE"))
    result.add_argument("--fail", help="Observed failure and proof location")
    review = sub.add_parser("review", help="Record the selected reviewer's verdict")
    review.add_argument("ticket")
    review.add_argument("verdict", choices=("accept", "fix"))
    review.add_argument("reason")
    review.add_argument("--via", choices=(*REVIEWERS, "handoff"), required=True)
    review.add_argument("--evidence", nargs=3, action="append", metavar=("EXPECTED", "OBSERVED", "SOURCE"))
    review.add_argument("--verify", help="Reusable project check and expected result")
    review.add_argument("--decision", help="Important choice, reason and evidence for TASKS.md")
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
