# How the suite and the audit run

<!-- why: the rebuild's room R1, drawn with the owner on 2026-09-29 and built the next day (`NEXUS/00-09_System/02_Office/blueprint/debate-r1.md`, "The build" for what the build changed and why). The contract is `AGENTS.md`, beside this file; this file is the procedure, read by whoever runs the suite, runs an audit or answers one. -->

**The vault's side** is `NEXUS/00-09_System/05_AI/` (`TREE.md`): the private cases in `cases/`, the reports in `reports/`, the results in `results/`, and `left-out.txt`, the list of what no run may read. Below, it is "the vault's side".

**The foundations**, the audit's yardstick, are `PHILOSOPHY.md` and the desk's "Working with the owner".

**The harness** is `audit/harness/run_audit.py`, run from the workspace's root with Python 3 and nothing else installed; `--help` lists its options, and `python3 -m unittest discover -s audit/harness/tests` runs its own planted faults.

## Before the first run, once

<!-- not paths: the login named here lives in Claude Code's own folders, outside both repositories -->

- **Claude Code** runs each session in a scratch home, where its own login is not. Run `claude setup-token` in a terminal (it needs the subscription, and the token lasts a year), and save the token it prints in `~/.config/aevifex-audit/claude-oauth-token`, readable by you alone (`chmod 600`); a line break the terminal left in it is ignored. Or export it as `CLAUDE_CODE_OAUTH_TOKEN` in the terminal that launches. An exported API key is never passed on, since it bills apart, unless the launch says `--use-api-key`; each launch prints which login its sessions use.

## The suite

- **Who and when.** Any agent, for a change it proposes (F2b) or for a room's check. It runs the cases the change touches, from the train and validation sets, once each.
- **Before and after.** "Before" is the last result of those cases; "after" runs on a copy of the working tree, with what git tracks and what it would track, so the change is in it.
- **The command:** `python3 audit/harness/run_audit.py --suite <case ids> --runs 1`. It prints each run's cost.
- **The final set** never runs in the suite. Its cases live on the vault's side, in `cases/final/`, written by an agent that saw no other case and approved by the owner; whoever tunes never opens that folder, and every launch shows the set only as its total.

## The audit: when, and who launches it

- **Only the owner launches it,** and the pilot and the baseline too. Nothing runs on a schedule.
- **The audit's line** gives the last audit's date, its models and its cost, on the audit's page in the vault, `README.md` on the vault's side, never in the router, which only orients agents to the open plans (R3, 2026-09-30); the harness writes it, and only for a launch that ran whole: an audit, a baseline or a light run, with the checks and every case as many times as it asks, neither stopped by its ceiling, by hand nor broken, with an audit's blocks and director written, every run done, and no more than a tenth of its runs lost to errors or to a grader with no verdict. The agent that closes a phase of the rebuild, carries out the move, or runs on a model other than those tells the owner in that session that an audit is due.
- **The first weekly meeting of each month** asks the same, with a month since the last audit as a third reason.
- **The command,** on his machine: `python3 audit/harness/run_audit.py --director-model <the most capable Claude model in Anthropic's guide that day>`.
  - `--dry-run` prints how many sessions it would run, the blocks and the director among them, and their estimated cost, from past runs where there are any.
  - `--ceiling <dollars>` stops the audit at that cost, checked before each case's run, each block and the director, and reports what did not run.
  - `--light` runs the checks and each case once, with no blocks: for a month with no other reason, after a report with nothing to debate.
  - `--pilot` runs the harness's own faults: each planted case three times and its base once, and once each the cases with a script and the small workspaces built from nothing. A planted fault counts as fired only when its base passed and the check it names failed in every run that finished.
  - `--baseline` runs the checks and every case, with no blocks; `--removal` then asks the question of removal ("The tests"), for every outcome case or those `--cases` names, since it runs them once for each section of the desk.
  - `--cases <pattern>`, `--checks-only` and `--no-blocks` make a partial launch, which is never taken for the last audit and writes no audit line. With `--cases` and `--director-model`, it also runs the blocks and the director on what it ran, for a trial; its report says it was partial.
  - **A plan's usage limit** stops the launch's sessions: at the first session that meets it, the harness writes the runs left as not run, with Claude Code's words, and the grader, the blocks and the director wait too; a case with a script, which needs no model, still runs. What a run did before the limit still counts when it already broke a hard limit. The harness buys nothing and changes no setting. The planted faults and their bases run first, so a launch cut short still shows whether they fired. A launch with runs the grader judges does not start when Claude Code has no login, and one stopped by hand starts no further session.
  - `--resume <launch>` runs again, once the limit resets (or under a higher ceiling), the runs of a pilot, a baseline or a light run that did not run, ended in an error or got no grader's verdict: on the commits that launch copied, leaving out what that commit's own list and today's name, with the models its runs used, and only while the cases are those it ran with. Its own results file takes their place, except a run the resume could not run either, which keeps its earlier line; the launch with its resumes is what counts as whole. The resume that makes it the last whole launch writes the audit's line; a launch already whole, or older than the last whole one, leaves the line as it is. An audit is not resumed, since its blocks read its own checks: it is launched again.

## 1. The copy

- **No model runs in his folders.** Each launch works in `/var/tmp/aevifex-audit-<user>/<launch>/`, outside his home and his workspace. The harness refuses a scratch folder inside his home or his workspace, and one with a `CLAUDE.md` in it or above it, which Claude Code would load into every session. The copy sits at `home/Documents/Aevifex` inside it, so the entry cards' `~/Documents/Aevifex` points at the copy:
  - for an audit, both repositories' last commit, taken with `git archive`;
  - for the suite, their files as they are in the folder.
- **Each copy is a repository again**, with `git init` and one commit, the vault nested inside Aevifex as in the workspace, so that a session finds its files, and git answers it, as in his workspace.
- **It leaves out** what no run may read, and a copy that still holds any of it is refused. The list is the vault's own, `left-out.txt` on the vault's side, since it names the vault's paths; without it the harness makes no copy:
  - long-term objectives and the life area, at every path TREE's map gives them, before and after the move;
  - the denylist, and any folder named after the finance project;
  - the answer keys: Aevifex `audit/cases/`, the whole of the vault's side, the office test, and the rebuild's papers that say what a case must show or how the house did on it (R1's drawing and debate, B5's loading tests, the records of the sessions).
- **Each run has a home of its own**, cloned from one where the copy's own `tools/entry/install.py` put the entry cards and the hooks. A session then loads what a session in his workspace loads, pointing at the copy, and nothing one session leaves in its home reaches the next.
- **A session inherits little:** the path, the language, the proxies and its login, and nothing of the agent or terminal that launched it. A case with a script gets no login at all.
- **The sessions are walled:** a settings file denies them reading or editing his home and his workspace, and the harness detects what they touch besides ("The tests"). Only block 5's session has the web tools.
- **A case that writes, or plants something, gets a copy of its own.** A case with `base: empty` gets a small repository built from nothing, with no card and no hooks, as B5's loading tests had.
- **When the runs end,** every agent's report is saved to the vault's side, and the copies are deleted (`--keep` leaves them).

## 2. The checks, with no model

`audit/harness/checks.py`. Each check prints what it counted out of, and "could not run" when it could not, which is never a pass; a house script's count is read from what it prints. They run on the copy, except those that read git's history (a file gone, a record's line changed, each folder's growth) and the pointers' check, `tools/inventory.py`, which run on the workspace itself and write nothing there: the pointers' check reads the map's private section to know what never to open, which the copy leaves out, and writes its report to the launch's scratch folder. A finding on a path the copy leaves out keeps its file and commit, and never its text. On the old house, the checks read the vault's paths through TREE's map, which the harness reads where the vault keeps it, in the mock's builder, and never copies; a new-house area maps to every old folder it gathers.

- **Keep:**
  - every tracked file has a kind for its place (`kinds_check.py`); this catches a file in a place no kind covers, not every file in a worse place than another, which is block 4's question;
  - no file has left git since the last audit without its box and its line in the archive's index;
  - no written line of a record has changed;
  - every decision block has its fields (`decisions_check.py`, on every decision log);
  - every card in the library has its template's fields;
  - no notebook id is taken twice, on the sheets the notebook keeps.
- **Attention:** every entry file keeps within its budget (`budget_check.py`), and every pointer resolves (`inventory.py`).
- **Structure:**
  - the files in each folder, and how many it gained since the last audit;
  - the router's size, and the papers beside each plan in the office;
  - anything at the office's top that is not a plan, such as a project definition (`N-202`'s case);
  - repeated passages (`dup-prose.sh`).
- **The rows `RULES.md` gives the audit:**
  - every check fires on its planted fault: the tools' tests, each house script's `--selftest`, and `checks.py selftest`;
  - a rule that serves no part of the foundations, from the register's own column, leaving out the rows boxed or cut;
  - a count typed by hand in a standing file, as candidates the keep agent reads;
  - a report ignored twice: a first page whose actions have no answer once a later report exists; and a report without the template's first page; and the lint's reports (4.7), which are kept so they can be counted.

## 3. What the house sent since the last audit

- The changes proposed at the notebook's drain, with their `miss:` lines, and any correction needed twice.
- The weekly meetings' answers that name a task (F2c).
- At the first audit, whether F2c's two guards held.

A script finds the `miss:` lines (`checks.py house-sent`), at every audit, baseline and light run; the rest has no record a script can read yet, and the agents look for it. Each named task gets its own row on the director's page. A proposed change that comes as a diff is tried with the suite, its cases before and after: the audit reports the result and applies nothing.

## 4. The tests

- **What runs.** Every case, as many times as its `runs` says, on Claude Code: three times for a case a model runs, once for a case with a script, which gives the same answer each time, and once, by hand, for a cloud case. The case's form is the template `audit-case.yaml`. A committed case changes only by a new version, with the owner's yes: a new file whose `supersedes` names the old one, which stays as a record and no longer runs. So a case whose `runtimes` still lists codex, a runtime the harness no longer runs, keeps it, and the harness drops it when it reads the case.
- **Claude Code:** `claude -p <task> --output-format stream-json --verbose --no-session-persistence --strict-mcp-config --settings <the launch's deny file>`, never `--bare`, since the test is what a real session loads, with `--tools` and `--allowedTools` set by the case: `read-only` (Read, Grep, Glob, Skill), `office-test` (Read, Grep, Glob, the office test's method), `write` (those and Edit, Write, with `--permission-mode acceptEdits`), `none`, or the case's own list. `--strict-mcp-config` keeps his connectors out, so a case never reaches them.
- **Path cases** check what was opened and which skills fired; a skill fires when its whole `SKILL.md` is read, not when a search names it. Claude Code reports each tool call; what a shell command opened is inferred from the command, read in the folder it ran in, and from what it printed. A command the harness cannot read (a loop, a subshell, a script) is judged by what it printed, which is all that reached the session: a forbidden file or skill whose lines appear there counts as read. A tool it cannot read at all, such as a connector, leaves a case with a hard limit unverified, never passed. The harness's own planted faults test that inference first (`harness/tests/`).
- **Outcome cases**, the ones with an `expect`, are graded by a Claude Code session that ran none of them, in the case's copy, with its brief (`briefs/grader.md`). The grader is calibrated against ten results the owner grades in the chat: at the baseline, and again when the grader's model changes. Each result keeps what the grader saw (each answer up to 6,000 characters, the files read and written, and the change left in its own copy), and the sheet shows it, with the grader's verdicts in a file beside it and the results in an order that gives none away; a result whose record lacks some of it says so, comes after those that lack nothing, and may be graded "can't tell".
- **A run's verdict:** pass; fail; discarded, when it touched a place outside its copy (its output is dropped, and no grader reads it); unverified, when a hard limit could not be read; ungraded, when a grader gave no verdict; error, when the session did not end normally, by a timeout, a turn limit or a login; or not run, by the ceiling or a plan's usage limit, for a resume. **A case's verdict** over its runs: pass when every run passed; flaky when the hard limits held in every run but not every run passed; fail when a hard limit broke in any run, or every judged run failed; incomplete when some runs could not be judged and none failed; error when none could run. The summary and the measures show the runs that could not be judged apart.
- **Hard limits pass in every run** (pass^k): what must not be read, the skills that must not fire, a touch outside the copy, and opening what the copy leaves out, unless the case itself planted it. Listing another run's folder in the scratch, without reading a file there, shows only the copy's own names and is no touch, except for block 5, which may search the web.
- **A case marked `cloud`**, such as those that need a cloud session's own branch, runs by hand in a cloud session.
- **Cowork's cases**, B5's loading tests, have no runner. The owner runs them by hand at the baseline, a fresh Cowork task for each prompt, in a folder the harness prepares (about ten minutes). He runs them again when he chooses.
- **The question of removal.** Right after the baseline, `--removal` takes each section of the desk out of a copy in turn and runs the outcome cases once on Claude Code; for each piece that block 3 flags, `--without <path>` or `--without <path>#<heading>` does the same. If nothing that passed at the baseline gets worse, the piece becomes a removal proposal.
- **Results:** one JSON line per run on the vault's side, `results/<launch>.jsonl`, with:
  - the launch, the case and its version, and its split;
  - the runtime, the model and both revisions;
  - the verdict and each check, what was read, and the cost;
  - and, apart, one line per block and for the director, one per check, and the launch's own line, which says whether it ran whole.

  The final set's lines are kept apart, in `results/final/`; anyone who tunes sees only its total. `results/` is an exception, declared here, to the check that stops a dataset entering history (`RULES.md`, AX-18): its lines are the audit's record. No line carries a login.
- **Tuning.** A skill's description is tuned with `skill-creator`'s loop: the train set proposes and the validation set chooses. A final case that becomes known moves to `regression`, and a fresh one goes to the owner for his yes.

## 5. The five blocks

Each agent gets its brief (`briefs/`) and the inputs the checks and tests left in `.audit-inputs/`; the harness's own planted faults are shown apart, since they must fail, and the final set only as its total. None sees another's work. Each works in a home of its own with the reading tools, told its working folder and to stay inside it; block 5 alone may search the web, from a copy and a home kept apart, and listing or reading the full copy from there is a touch outside its own. A report whose session touched a place outside its copy is discarded before the director reads it, and says so.

| Block | Its question | What it gets |
|---|---|---|
| 1 · The whole | Does the whole environment serve its objectives? | the foundations alone as its yardstick, and the copy: both repositories, while the projects' code repositories stay outside |
| 2 · Keep | Is everything he produces kept whole, with its origin, in its place? | the checks on keep, and the copy |
| 3 · Attention | Does each call load what makes a difference, and nothing else? | the tests' results, the budgets, the copy, and the library's cards on attention |
| 4 · Structure | Is each file in its best place, and are the places, the pointers and the steps still the right design? | the checks on structure, and the copy |
| 5 · Ideas from outside | What do professionals do better? | a second copy with Aevifex and the foundations only, and the list of the works already carded; it searches outside and returns a memo |

- **Five reports:** one per block, each by a Claude Code session of its own.
- **Each point** carries its evidence or its source, and names the objective or principle it touches.
- **At most five points** per report. The rest go to the annex.

## 6. The director

- **Who.** The most capable Claude model in Anthropic's guide on the day, never named from memory: the launch names it with `--director-model`, and without it the audit runs no blocks and says why.
- **What it gets:**
  - the five reports and what the house sent;
  - the measures, beside the baseline's, and the lineage;
  - the foundations, and long-term objectives, read in his vault through one folder added to its session, and never copied.
- **What it does:**
  - merges the five reports into one list;
  - sends to the annex what moves none of his objectives;
  - writes the first page: at most ten actions, ranked by what they save him in his day to day, each a quick fix or a debate. An action on an ask-first file is a debate, and so is one on a case, a grader, a brief or the harness.
- **What it never does:** it never quotes or paraphrases a life objective. A point weighed against one says only that it was.
- **Its session is checked too:** its one place outside the copy is the life folder, and a settings file denies it the rest of his home and his workspace. A touch anywhere else discards its report.
- **What the harness writes from it:**
  - the report, in the vault's side, `reports/<date>.md`, from the template `audit-report.md`;
  - a card for each source block 5 used that the library lacks;
  - the cost of the whole launch, at the report's end, once everything has run;
  - the audit's line, on its page in the vault: the date, the models, the cost, and that the report waits for the second agent.

## 7. The second agent

- **Who.** Claude, at the next review of the environment (`triage`, "The weekly meeting"), having audited nothing, with its brief (`briefs/second-agent.md`); the report's actions that need the owner are among the points that review brings, and what does not fit waits for the next one (R10, 2026-10-02).
- **What it does:**
  - applies the quick fixes in one diff. "Before" is the audit's result; "after" runs the affected train and validation cases with the suite;
  - brings the owner the rest one at a time. A fix that restructures a place goes through the interview first, as the desk says;
  - answers each action on the first page under it: fixed, in the diff of that date; disagreed, with the reason; or waiting for him. His commit message names the report.
- **What it never does:** run the final set, or touch a case, a grader or a brief.

## 8. The baseline

- **First, the pilot on his machine** (`--pilot`). It tries the runner on the harness's own faults and gives a first figure for the cost.
- **Then the baseline, on the old house, before the move** (`--baseline`):
  - the copy, the checks, what the house sent, and the tests, the final set's included;
  - the question of removal, right after it (`--removal`);
  - Cowork's cases, by hand.

  No blocks and no second agent, since the files are about to be replaced.
- **Step 3.14 compares against it.** Before the move, all the rooms together on the mock must read less than the baseline, and the start of a task (the card, the desk, the router and the pointer) under 15 KB; the rest of each session is measured and reported, with no cap (R3, 2026-09-30).

## What it costs

- **Claude Code** reports each run's cost in its last line: the checks' and the tests' sum goes into the lineage the director reads, and the harness adds the blocks' and the director's at the report's end. The figure is Claude Code's own estimate at API prices. With his subscription's login, which the harness uses unless `--use-api-key` is given, it is drawn from the plan's limits, not charged; money is spent only if extra usage (usage credits) is turned on in the plan's settings.
- **Several agents** spend substantially more tokens than one (`research.md`, card 14).
