# AXE

**Less code. More done.**

Plan, build and review changes in your coding agent’s chat. AXE saves the scope, decisions and checks in the project so another session can pick up the work.

[![AXE interactive guide with the 3D mascot](AXE-preview.png)](AXE.html)

## Install once

Use a Git account with access to [discordchatuser/axe](https://github.com/discordchatuser/axe). AXE needs Python 3.11+ and project file access. Each plugin includes all seven skills. Your project records stay in the project.

### Codex

Run these two lines in a terminal, then start a new Codex chat. Restart the desktop app if needed.

```sh
codex plugin marketplace add discordchatuser/axe
codex plugin add axe@axe
```

Type `$axe` to find the skills in the picker. Select `$axe:axe` for guidance or `$axe:axe-new` to start a project. You can also say “Use AXE to plan my project.”

### Claude Code

Send these two messages separately in Claude Code.

```text
/plugin marketplace add discordchatuser/axe
```

```text
/plugin install axe@axe
```

Start a new chat. Use the plugin prefix, for example `/axe:axe-new` or `/axe:axe-status`.

### Gemini CLI

Run this once in a terminal.

```sh
gemini extensions install https://github.com/discordchatuser/axe
```

Start a new Gemini session and ask “Use the axe-new skill” followed by your idea.

## Start in chat

Open [AXE.html](AXE.html) locally for an interactive tutorial. The examples below use Codex names. In Claude Code, replace `$axe:` with `/axe:`. In Gemini, ask for the skill by name. Use one coordinator at a time.

## Try a small project

In a new folder, send each message after you’ve read the agent’s reply. Approve only if the scope and result match your intent.

1. $axe:axe-new Build a Python greeting. greet("Ada") should return "Hello, Ada!" and greet("") should return "Hello, friend!". Ask before closing the phase.
2. $axe:axe-plan I approve this scope. Plan one phase with a task for the greeting and an integration check for both examples.
3. $axe:axe-build 1. Build and test the greeting. Have the reviewer check the empty name too. Fix any findings and show me the integration result.
4. I approve phase 1.
5. Open a new chat in the same folder and send “$axe:axe-status What passed, and is anything still open?”

If the first version prints “Hello, !”, the reviewer should flag it. The agent fixes the fallback, runs both examples again and gets a new review. A separate integration check and review cover the entire phase. A correct first version needs no repair.

## Use it on your own project

| Send this in chat | What happens |
| --- | --- |
| `$axe:axe-new Use brief.md and follow our existing conventions.` | The agent reads the project, preserves your brief and shows the local scope for approval. |
| `$axe:axe-plan` | It lists tasks, difficulty estimates and checks in order. |
| `$axe:axe-build 1` | It works through the phase in order and stops at decisions. |
| `$axe:axe-review` | It coordinates review of the current checked change. |
| `$axe:axe-status` | It shows the last verified task, open findings and what comes next without changing files. |
| `$axe:axe-quick Fix the broken settings link.` | It uses one task with the same safeguards. |

Each task gets a short reason for its difficulty. **Easy** covers one area, **Medium** several areas in one system and **Hard** multiple systems. Access control, secrets, payments, possible data loss, migrations, production infrastructure and unclear impact always count as **Hard**. If new evidence raises the estimate, AXE keeps the original and explains the increase. The model and review steps stay the same.

## Decisions and review

Reply in plain language. At the start, say “Ask after every task,” “Ask after each phase” (default), or “Continue automatically.” Every mode requires scope approval and stops at blockers. A change of scope needs a new approval before archiving prior work and replanning.

By default, a fresh reviewer on the same provider sees only the relevant criteria, changes and evidence. If the agent cannot start an isolated reviewer, paste its handoff into a fresh chat and bring back the reply. You can explicitly choose self-review at setup or authorize sharing specific material with a named provider. The tracker checks whether a verdict is current. Reviewer identity and test coverage still require judgment.

Three requests for fixes on one item pause work for your decision. Set a different limit at setup, for example “Pause after two failed reviews.” Repairs require fresh checks and review.

## Local records

Open the same project in a fresh chat and ask for progress. After a task passes its check, review and required approval, AXE pairs the reviewer's recap with the passing criterion and approval. Ask about an earlier task by name or read `.axe/TASKS.md`. It lists verified and pending tasks separately. AXE refreshes it after saving `state.json`, which remains the source of truth.

Keep `.axe/PRD.md` and `.axe/state.json` together. AXE continues older projects in their existing `.harness/` folder. If both folders exist, AXE stops so you can choose which records to keep. Restore damaged records from a trusted backup. Keep secrets out of briefs, decisions, check arguments and findings. Check output stays out of the record. Inspect records before sharing.

Each check fingerprints project files, including untracked files. It skips `.git`, `.axe`, `.venv`, `node_modules`, `__pycache__`, `.pytest_cache` and `.DS_Store`. Links are hashed by target name only. Large trees may be slow. Keep generated output outside the project. Completed phases remain historical records.
