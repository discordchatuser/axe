# AXE

**Less code. More done.**

Plan, build, test and review changes in your coding agent’s chat. AXE saves the scope, decisions and checks in the project so another session can pick up the work.

The idea behind AXE is to cut unnecessary work and prove the rest. If the project already meets every requirement, a verified result with no edits counts as success.

[![AXE interactive guide with the 3D mascot](AXE-preview.png)](https://harness-field-guide-vk.greensporevall46687.chatgpt.site/)

## Install once

AXE needs Git, Python 3.11+ and project file access. Each plugin includes all seven skills. Your project records stay in the project.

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

Try the [live tutorial](https://harness-field-guide-vk.greensporevall46687.chatgpt.site/#tutorial) or open [AXE.html](AXE.html) offline. The examples below use Codex names. In Claude Code, replace `$axe:` with `/axe:`. In Gemini, ask for the skill by name. Use one coordinator at a time.

## Try a small project

In a new folder, send each message after you’ve read the agent’s reply. Approve only if the scope and result match your intent.

1. $axe:axe-new Build a Python greeting. greet("Ada") should return "Hello, Ada!" and greet("") should return "Hello, friend!". Ask before closing the phase.
2. $axe:axe-plan I approve this scope. Plan one phase with a task for the greeting and an integration check for both examples.
3. $axe:axe-build 1. Build the greeting. Show me what the Tester gets for both names. Fix any findings and show me the integration result.
4. I approve phase 1.
5. Open a new chat in the same folder and send “$axe:axe-status What passed, and is anything still open?”

If `greet("")` returns “Hello, !”, the Tester reports the failure. The Builder fixes the fallback. After the checks pass, a fresh Tester calls the function with both names and saves the results for review. Integration repeats the exercise with its own evidence and review.

## Use it on your own project

| Send this in chat | What happens |
| --- | --- |
| `$axe:axe-new Use brief.md and follow our existing conventions.` | The agent reads the project, preserves your brief and shows the local scope for approval. |
| `$axe:axe-plan` | It lists tasks, estimates and checks, including how to reach each feature and what result to expect. |
| `$axe:axe-build 1` | It works through the phase, shows the evidence and stops at decisions. |
| `$axe:axe-review` | It coordinates review of the current checked change. |
| `$axe:axe-status` | It shows the last verified task, open findings and what comes next without changing files. |
| `$axe:axe-quick Fix the broken settings link.` | It uses one task with the same safeguards. |

Each task gets a short reason for its difficulty. **Easy** covers one area, **Medium** several areas in one system and **Hard** multiple systems. Access control, secrets, payments, possible data loss, migrations, production infrastructure and unclear impact always count as **Hard**. If new evidence raises the estimate, AXE keeps the original and explains the increase. The model and review steps stay the same.

## How AXE picks the next step

AXE rates difficulty by scope and risk. When a fix depends on an assumption, AXE runs the cheapest safe check that can settle it. Once the next step is clear, it stops exploring and favors changes that are easy to test and undo.

![Compare behavior with the goal. If work remains, make a small edit or test an assumption, assess progress and compare again. Once the goal is met, run checks, test and review.](site/dist/axe-loop.svg)

A failed attempt can still meet part of the goal, rule out a cause or improve a test. If it does none of these, AXE changes course.

## How agents find code

During planning and before edits, the coordinator follows the relevant code to its callers and tests. Ask “Before changing this, show me what depends on it and which tests cover it.” No extra command or installation is needed.

The bundled [code map](skills/axe/code_map.py) reads local Python and relative JavaScript and TypeScript imports. It shows direct dependencies and traces importers back toward tests. For example, `tests/test_app.py:4 -> app.py` means line 4 imports the app. The map reads the working tree on demand, runs no project code and saves no index. It prioritizes direct test files within its 40-link limit. It skips hidden folders, common dependency and build folders, and files over 1 MB. If the target cannot be parsed, the map labels the gap and still shows known importers.

If the project already has a trusted local [CodeGraph connection](https://github.com/colbymchenry/codegraph/blob/main/site/src/content/docs/reference/mcp-server.md), the agent can query symbols directly. The agent checks references in source and uses language tools or search for aliases, dynamic calls and other languages. The reviewer traces callers independently. See the shared [agent instructions](skills/axe/SKILL.md).

## What the Tester shows you

The Tester uses the project’s existing tools to try the same steps a user or API client would take. For example, suppose you need to verify that renaming a project survives a reload.

| Interface | Action and proof |
| --- | --- |
| Browser | Type “Atlas” into the project name field, click **Save** and reload. Compare screenshots of the filled form and the saved name after reload. |
| API | Send `PUT /api/project` with `{"name":"Atlas"}`. Save the sanitized request and response, including the status and returned name. Call `GET /api/project` to confirm it still returns “Atlas”. |
| CLI | Run the rename command, then read the project back in a new invocation. Save the commands, exit codes and relevant output. |

If Save reports success but the old name returns, the test fails. If the Tester cannot safely run the flow or capture proof, AXE reports the blocker. Each result pairs the expected behavior with the observation and a link to the evidence.

## Decisions and review

Reply in plain language. At the start, say “Ask after every task,” “Ask after each phase” (default), or “Continue automatically.” Every mode requires scope approval and stops at blockers. A change of scope needs a new approval before archiving prior work and replanning.

Each human approval of a task or phase applies to the exact reviewed result. Your agent handles the ticket. A new recorded constraint or a change to the checked files requires another check and review.

One coordinator tracks approvals, checks and verdicts. It loads instructions as needed and handles exploration and building in the current chat by default. A delegated agent gets its own role and only the relevant task details.

| Role | Handoff |
| --- | --- |
| [Explorer](skills/axe/roles/explorer.md) | Reads the relevant code and returns locations, affected callers, candidate tests and unknowns. |
| [Builder](skills/axe/roles/builder.md) | Works on the approved task and reports changed files, checks and observed results to the coordinator. |
| [Tester](skills/axe/roles/tester.md) | Independently exercises the running product and returns evidence for each case. |
| [Reviewer](skills/axe/roles/reviewer.md) | Independently inspects the evidence and code, identifies safe simplifications and returns the ticket with `accept` or `fix`. |

After each passing check, the coordinator starts a fresh Tester on the same provider. Once the Tester demonstrates each case, a separate read-only Reviewer checks the evidence and code. This applies to tasks, repairs, work that already meets the requirements and the final integration. Each gets its own evidence.

The coordinator reports how the review happened. If the host cannot isolate a Tester or Reviewer, paste the handoff into a clean chat and bring back the reply. For review, you can explicitly choose self-review at setup or authorize sharing specific material with a named provider. Only the host controls what each agent inherits.

The tracker rejects simple no-op checks such as an inline Python import alone. It checks that the proof files are nonempty and verifies their hashes again at review and human approval. The Reviewer judges whether the evidence proves the requirement.

For a bug fix, the agent runs the same regression test on the broken and corrected behavior when possible. If it cannot safely reproduce the fault, it reports the gap. An immediate repeat of a failed check on unchanged files requires new evidence, such as a restored service. Otherwise the agent changes its approach or explains what blocks progress.

Tester failures and Reviewer requests for fixes count toward the same limit. Three on one item pause work for your decision. Set a different limit at setup, for example “Pause after two requests for fixes.”

If two fixes rely on the same assumption and both fail, the Builder tests that assumption before another edit. For example, if changing a timeout twice leaves the same failure, check whether the request reaches the server.

## Local records

AXE keeps sanitized screenshots, responses and transcripts in `.axe/proof/<ticket>/` after the test environment shuts down. Older projects use `.harness/proof/<ticket>/`. Keep these files private and out of version control.

After approval, AXE can remember one short project check for the next session. The coordinator verifies it against current scripts before reuse and replaces it when the procedure changes. Important decisions appear in `.axe/TASKS.md` with a reason and evidence, for example “Keep integer cents to avoid rounding drift. See test_totals.py:18.” Each entry is limited to 240 characters. Keep secrets and raw logs out of both.

Open the same project in a fresh chat and ask for progress. Routine updates show the last verified task, latest note, current check, open findings and next step. Ask for the full plan to see approved decisions and evidence under each task and integration. The coordinator checks earlier constraints on resume. Read `.axe/TASKS.md` for verified results and pending tasks. AXE refreshes it after saving `state.json`, which remains the source of truth.

AXE saves the exact approved PRD in `state.json` and archives it with the old plan when scope changes. For older records, AXE can capture the original text on the next write while the PRD still matches its approved hash. Keep a backup before changing a legacy brief. A hash alone cannot recover missing text. Previously completed work remains in history. An older result awaiting approval needs a new check and review if it lacks evidence.

Keep `.axe/PRD.md` and `.axe/state.json` together. AXE continues older projects in their existing `.harness/` folder. If both folders exist, AXE stops so you can choose which records to keep. Restore damaged records from a trusted backup. Keep secrets out of briefs, decisions, check arguments and findings. Check output stays out of the record. Inspect records before sharing.

Each check fingerprints project files, including untracked files. It skips `.git`, `.axe`, `.venv`, `node_modules`, `__pycache__`, `.pytest_cache` and `.DS_Store`. Links are hashed by target name only. Large trees may be slow. Keep other generated output outside the project. Completed phases remain historical records.

## Where AXE comes from

The Tester adapts Lauren Tan’s [Create a Verification Skill](https://github.com/cursor/plugins/blob/main/pstack/skills/create-verification-skill/SKILL.md) and [Maintain a Verification Skill](https://github.com/cursor/plugins/blob/main/pstack/skills/maintain-verification-skill/SKILL.md) from Cursor’s pstack. The same project’s [Attack the Premise](https://github.com/cursor/plugins/blob/main/pstack/skills/principle-attack-the-premise/SKILL.md) informs retries and [Show Me Your Work](https://github.com/cursor/plugins/blob/main/pstack/skills/show-me-your-work/SKILL.md) informs the decision history.

[Get Shit Done](https://github.com/gsd-build/get-shit-done) inspired the path from a brief to phases and tasks. [Ponytail](https://github.com/dietrichgebert/ponytail) inspired the smallest complete change. [The Grug Brained Developer](https://grugbrain.dev/) and [Joshua David Thomas’s review skill](https://github.com/joshuadavidthomas/agent-skills/blob/main/grug-brained-dev/SKILL.md) inspired the question “What can we safely remove?” AXE adapts the short instructions and consistent vocabulary of [ASD-STE100 Simplified Technical English](https://www.asd-ste100.org/about.html).

These studies informed the workflow. They evaluated other systems and benchmarks. AXE has no published performance results.

| Design choice | Research behind it |
| --- | --- |
| Verify before editing | [FixedBench](https://arxiv.org/abs/2605.07769) found that agents often proposed changes to already resolved issues. Partial fixes also fooled them, so AXE checks the whole request. |
| Show that a test catches the bug | [SWT-Bench](https://arxiv.org/abs/2406.12952) evaluates whether a test reproduces a reported issue on the original code and passes after the fix. |
| Review complexity before deleting code | [How Much Do Coding Agents Over-Edit, and Why?](https://arxiv.org/abs/2611.34875) found that automated pruning with visible tests also removed needed code. |
| Keep history available and recheck its relevance | [MemDev-Bench](https://arxiv.org/abs/2610.27524) found that previous work can help agents locate code, but reusing outdated assumptions can introduce failures. |
