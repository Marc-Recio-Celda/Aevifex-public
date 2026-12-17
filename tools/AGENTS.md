# The tools: their rules

<!-- why: what every agent follows whenever it writes or changes a tool in Aevifex's `tools/` or the guard in `.claude/hooks/`: the place's rows of `RULES.md` (the company's AX-7 and AX-22; the instance's AX-11, and AX-6's half for scripts; `POINTING.md`), written in R9 and R11, on 2026-10-02 and 03 (`NEXUS/00-09_System/02_Office/blueprint/debate-r9.md`, `debate-r11.md`). Changed with the owner's yes (the desk). -->

Its tests are in `tests/`, and `bash tools/tests/run.sh` runs every one, the guard's in `.claude/hooks/` among them.

- Before a new tool or check is written, search the archive's waiting boxes for the need it would meet: the lines «waiting for» in `NEXUS/00-09_System/09_Archive/INDEX.md`. A box that fits is proposed to the owner, to come back adapted to today's system, before anything is written from zero (R11).
- A check, a guard or a hook lands with a planted fault that fires it, planted against the format rather than in the file's own style, and a control that stays silent. Its test is found by its name: its own `--selftest`, or `tests/test_<name>.sh`; `run.sh` fails on a check with none (the company's AX-7).
- A check says "could not run" as its own result, exit 2, never a pass, and its header says so, which is how `run.sh` knows it for a check (the company's AX-22).
- A maintenance script is idempotent and only shows what it would change until it is told to (`--apply`, `--write`): a second run changes nothing (the instance's AX-11).
- A script that touches a note's frontmatter rewrites it whole, keeping every key it does not understand (the instance's AX-6).
- A tool names no project, person or private path of his: it takes the vault's folders from its settings or its arguments, and changes with the folders it reads (the gate; `TREE.md`'s rename map).
- A test's plants are invented, and the paths the gate's check 2 reads as his work, `98_PROJECTS/<name>`, are built when it runs, never written out: the gate runs over the tools themselves (`test_gate.sh`).
- A guard or a hook is tried on a scratch copy with invented names, never on his folders, and changes only with the owner's yes (the desk's Never section).
