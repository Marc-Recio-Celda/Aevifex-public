---
name: full-audit
description: Audits an entire project piece by piece by inspecting it working live rather than reading code alone, presenting agent findings and proposals on an interactive HTML review page where the owner marks Yes/No/Discuss; both rounds directly seed the next iteration plan. Use for deep project audits, not recent-diff defect checks (`audit`).
---

# full-audit

Judges a whole project section by section **as a user actually experiences it** — not only by reading source files — puts the agent's assessment alongside the owner's marks on a single interactive HTML review page, and converts both rounds into the next iteration plan. It diagnoses and proposes; it modifies no project code and makes no unapproved decisions.

## 0 · Before starting

- **Confirm planning intent:** the audit serves as the survey and interview for the next iteration plan (`planning`).
- **Use the strongest judgment model** (`dispatch`).
- **Gather the rubric first:** approved designs, project `definition.md`, logged decisions, design tokens, and the owner's prior inbox notes (`01_Inbox/<project>/`). Judge against stated objectives and approved specs, never taste alone.
- **Build a complete inventory from source** (routes, modules, skills, CLI tools) — never from memory. Each unit becomes one review section, plus one section for the shared frame/skeleton.

## 1 · Inspect it working live

- **For an application:** capture rendered screenshots across viewports and themes (e.g., desktop `1440px`, tablet `1024px`, mobile `390px`, light and dark) and walk real user flows in a headless browser.
- **For a method or CLI repository:** run a cold session from scratch, trigger skills from natural prompts, run checks against planted faults, and read entry files as a newcomer.
- **Never mutate real data:** run write-path walkthroughs against a synthetic copy started and stopped by the audit session.
- **Privacy check:** every screenshot uses synthetic data (or cropped/redacted views) and is inspected visually before inclusion. List anything that could not be observed rather than guessing.

## 2 · Structured per-section verdict

For each section, present concrete observed evidence:
- **Verdict:** 1–2 sentences plus a clear grade (`Solid`, `Partial`, or `Needs rework`).
- **Visuals:** side-by-side comparison of approved spec vs. current state where helpful.
- **What works** and **Clear defects** (evidence-backed bugs fixed without needing design debate).
- **Approved but unbuilt** items.
- **Proposals (`<section>N`):** one discrete judgment call per line, marked `Yes / No / Discuss`.
- Up to two open questions only the owner can answer.

Above the sections, include **The Whole** (at most 6 thesis points, section grade map, and cross-cutting proposals `c1…`). Below them, list **Not observed** and **Planning questions** (the concrete target scene, top 3 priorities, explicit non-goals).

## 3 · Interactive review page

Generate one self-contained HTML review page (reusing the builder in `skills/full-design/page/`):
- Progress counter (`Reviewed N of M`), optional toggle *"Hide agent opinion until I write mine"*, per-section free-text feedback box, and persistent state export (`opinions` JSON).
- Validate the rendered page with Playwright (`check.js`) before handing over: zero console errors, zero broken images, zero horizontal overflow, zero privacy violations.

## 4 · Read the owner's round and converge

1. Copy all marks and free-text notes verbatim into the plan record before acting.
2. Free-text notes carry equal or higher authority than quick button marks; check for conflicts explicitly.
3. Never resolve `Discuss` items unilaterally: bring them into a concise second-round decision page (*"From review to plan"*) presenting options, recommendation, and what would change your mind.
4. Hand settled decisions directly to `planning` to build the phased roadmap.

## What it does not do

It changes no production code, decides nothing unmarked, and publishes nothing externally.
