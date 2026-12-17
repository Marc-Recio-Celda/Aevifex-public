---
tags:
  - type/method
  - domain/verification
  - controls
aliases:
  - Planted Faults and Controls
  - Experimental Controls for Checks
status: active
---

# Planted Faults and Controls

> **Summary:** A deterministic check is trusted only after it fails on a realistic planted fault (positive control), stays silent on clean inputs (negative control), and exits `2` rather than `0` when prerequisites are missing.

## Core mechanics

| Control | Purpose | Failure if omitted |
|---|---|---|
| **Planted fault (positive control)** | Proves the regex, parser or hook actually triggers on realistic broken input | A broken regex silently returns clean output forever |
| **Clean input (negative control)** | Proves ordinary prose and valid files do not produce false alarms | Alert fatigue trains humans and agents to ignore the check |
| **Missing-input sentinel (`exit 2`)** | Distinguishes *"could not run"* from *"passed"* | Skipping a check on zero files looks identical to passing |

## Failure modes

- Testing a check only against synthetic one-line strings instead of realistic file formatting.
- Treating a missing denylist, missing fixture, or zero matched files as exit `0`.

## Sources

- **Aevifex verification rule** (`00-09_System/00_Index/RULES.md`, `AX-7` and `AX-22`).
- **Source card** (`00-09_System/04_Sources/cards/2026-01-01-bastani-generative-ai-without.md`): empirical discipline in human-AI workflows.
