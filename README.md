# AXE

**Less code. More done.**

Plan, build and review changes in your coding agent’s chat. AXE saves the scope, decisions and checks in the project so another session can pick up the work.

[Download the interactive guide](https://github.com/discordchatuser/axe/blob/HEAD/AXE.html) and open the saved HTML file in a browser. It includes the tutorial and an offline copy of all seven skills.

[![AXE interactive guide with the 3D mascot](AXE-preview.png)](AXE.html)

## Start in chat

Open the project you want to work on in your coding agent. If your agent can access [the private repository](https://github.com/discordchatuser/axe) through GitHub CLI, just send the message below. Otherwise, attach `axe.zip` from the guide or include its local path. Skip setup if AXE is already installed.

> Install AXE for this project only. Use the supplied axe.zip or fetch site/dist/axe.zip from discordchatuser/axe with my signed-in GitHub CLI. Inspect the archive and code first. Reject links, unsafe paths and unexpected files. Copy only the seven skill folders into this agent’s project skills directory. Never overwrite files. Check Python 3.11+ and load the AXE skill.

In this source checkout you can skip installation. Ask the agent to read [axe/SKILL.md](axe/SKILL.md) and use the sibling skills here.

The agent needs project file access and Python 3.11+ to run checks. Setup uses only the standard library. Install only the six named skills below and the shared `axe` folder with its helper. Keep the bundled README separate. Reject absolute paths, traversal, duplicate entries and links, including links in the destination. Stop on conflicts and preserve existing work.

- **Codex** uses `.agents/skills/`. Send the skill names below in chat.
- **Claude Code** uses `.claude/skills/`. Choose the matching skill from the slash menu, for example `/axe-status`.
- **Gemini** can use `.agents/skills/`. Ask “Use the axe-status skill to show where we left off.”

Reopen the project if discovery needs a refresh. If the skills aren’t listed, ask “Read axe/SKILL.md in this project’s skills folder and follow it for this request.” You can also start with `$axe` for guidance. Use one coordinator at a time.

## Try a small project

In a new folder, send each message after you’ve read the agent’s reply. Approve only if the scope and result match your intent.

1. $axe-new Build a Python greeting. greet("Ada") should return "Hello, Ada!" and greet("") should return "Hello, friend!". Ask before closing the phase.
2. $axe-plan I approve this scope. Plan one phase with a task for the greeting and an integration check for both examples.
3. $axe-build 1. Build and test the greeting. Have the reviewer check the empty name too. Fix any findings and show me the integration result.
4. I approve phase 1.
5. Open a new chat in the same folder and send “$axe-status What passed, and is anything still open?”

If the first version prints “Hello, !”, the reviewer should flag it. The agent fixes the fallback, runs both examples again and gets a new review. A separate integration check and review cover the entire phase. A correct first version needs no repair.

## Use it on your own project

| Send this in chat | What happens |
| --- | --- |
| `$axe-new Use brief.md and follow our existing conventions.` | The agent reads the project, preserves your brief and shows the local scope for approval. |
| `$axe-plan` | It turns approved requirements into ordered tasks and checks. |
| `$axe-build 1` | It works through the phase in order and stops at decisions. |
| `$axe-review` | It coordinates review of the current checked change. |
| `$axe-status` | It reports checks, findings and next steps without changing files. |
| `$axe-quick Fix the broken settings link.` | It uses one task with the same safeguards. |

## Decisions and review

Reply in plain language. At the start, say “Ask after every task,” “Ask after each phase” (default), or “Continue automatically.” Every mode requires scope approval and stops at blockers. A change of scope needs a new approval before archiving prior work and replanning.

By default, a fresh reviewer on the same provider sees only the relevant criteria, changes and evidence. If the agent cannot start an isolated reviewer, paste its handoff into a fresh chat and bring back the reply. You can explicitly choose self-review at setup or authorize sharing specific material with a named provider. The tracker checks whether a verdict is current. Reviewer identity and test coverage still require judgment.

Three requests for fixes on one item pause work for your decision. Set a different limit at setup, for example “Pause after two failed reviews.” Repairs require fresh checks and review.

## Local records

Keep `.axe/PRD.md` and `.axe/state.json` together. AXE continues older projects in their existing `.harness/` folder. If both folders exist, AXE stops so you can choose which records to keep. Restore damaged records from a trusted backup. Keep secrets out of briefs, decisions, check arguments and findings. Check output stays out of the record. Inspect records before sharing.

Each check fingerprints project files, including untracked files. It skips `.git`, `.axe`, `.venv`, `node_modules`, `__pycache__`, `.pytest_cache` and `.DS_Store`. Links are hashed by target name only. Large trees may be slow. Keep generated output outside the project. Completed phases remain historical records.
