---
name: full-design
description: Designs interfaces piece by piece before any implementation starts — establishing a shared contract and synthetic world first, generating parallel competing attempts with an independent judge and cold critic, presenting an interactive Yes/No/Discuss HTML approval page, and verifying 1:1 decision coverage before handing off to build. Use when designing or redesigning UI sections.
---

# full-design

Turns plain-language requirements into visually verified, owner-approved designs ready for deterministic implementation. It draws, critiques, and asks; it modifies no application code until approval is logged.

## 1 · Shared contract first

When designing multiple views of one product, establish **the shared contract** once before drawing individual pages:
- **Frame, header bar and navigation:** test the contract simultaneously against the densest page, the emptiest page, a split/side-panel state, and the narrowest viewport so rules never break mid-project.
- **Unified vocabulary and tokens:** one settled label per concept, consistent light/dark design tokens, typography and spacing.
- **One synthetic world (`world/`):** one shared set of invented projects, dates, counts and records reused across every view so cross-page screenshots stay coherent and 100% free of real private data.

## 2 · Written direction before pixels

<!-- not paths: per-piece scratch files created during a design run -->

Write `brief/direction.md` before drawing:
1. Verbatim owner requirements (newest wins) and explicit gaps.
2. Current state (measured from code and clean screenshot, if redesigning).
3. Binding constraints: logged decisions, design tokens, contract, and primary-source references (`catalogue` → `gather`).
4. Information hierarchy, numbered defaults (every default disclosed to the owner), up to 6 key questions with options and recommendations, and ~8 target scenes (`1440px`, `1024px`, `390px`, light/dark, empty, dense).

## 3 · Competing attempts → independent judge → synthesis

<!-- not paths: per-piece scratch outputs -->

- **Reusable visual kit:** copy styles, icons and synthetic world data into an isolated scratch kit with a Playwright screenshot script.
- **Three parallel attempts:** three independent agents draw from the same direction and synthetic world with distinct stances (literal interpretation, restrained/sober layout, structural dissent). Each names its own weakest point.
- **Independent judge:** opens every rendered PNG (never built any attempt) and scores adherence to requirements, design-system fit, and buildability.
- **`synthesis.md`:** picks the winning base plus numbered grafts from runners-up, recording what was dropped and why.

## 4 · Final drawing + cold critic

<!-- not paths: per-piece scratch critique outputs -->

- One builder renders `final/` across all target scenes.
- One **cold critic** who drew nothing opens every screenshot, recounts every figure against the synthetic world data, and writes `critique.md` (`must`, `should`, `note`).
- `calls.md` logs disposition (`taken`, `partial`, `left` + reason) for every finding; fixes apply to the shared base rather than single-scene patches.

## 5 · Interactive approval page (`skills/full-design/page/`)

<!-- not paths: per-page inputs created in the working folder -->

Build a self-contained HTML review page from `content.py` + `privacy.txt` using the bundled kit:
```bash
python3 skills/full-design/page/build.py <page_dir>
FINAL=1 node skills/full-design/page/check.js <page_dir>
```
- Shows what changed, zone-by-zone screenshots with light/dark & viewport toggles, `Yes / No / Discuss` marks, explicit **"Not checked / known weak points"**, and final approval choice.
- `check.js` enforces zero broken images, zero horizontal scroll at `1440px` and `390px`, zero console errors, working persistence, and zero leaks from `privacy.txt`.

## 6 · Round reading and 1:1 coverage handoff

<!-- not paths: per-plan handoff filenames -->

1. Record every mark and note verbatim; read free-text notes before marks.
2. Discuss every `Discuss` item explicitly; fold revisions into one concise second round showing before/after comparisons.
3. **1:1 Coverage Table:** map every single owner mark and note to its destination (decision entry, build spec, inbox, or dropped with reason) and verify row counts match programmatically.
4. Write the logged decision (`decisions.md`) and `approved.md` (exact approved drawings + explicitly un-drawn states like hover/focus/keyboard) before handing execution to `planning` / `autonomous-run`.

## What it does not do

It edits no application source files, creates no git branches, and publishes nothing externally.
