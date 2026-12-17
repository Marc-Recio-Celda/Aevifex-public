---
name: gather
description: Conducts context-isolated research over primary sources (codebases, documentation, papers, prior art) and returns a cited report with exact quotes and explicit gaps. Saves external readings into `01_Inbox/gathered/` for `librarian` review without writing directly into the knowledge base. Use when a decision is blocked on unverified facts.
---

# gather

**Its core value is burning a fresh agent's context instead of the working session's.** Broad reading used once belongs in a clean research pass that returns cited conclusions and keeps raw reading overhead out of the main thread.

## Occasion

A decision, design or method is blocked on facts not yet verified, and looking them up requires reading substantially more material than the working conversation should carry.

## Look in the vault first

Before searching outside, search the compiled catalogue branches (`NEXUS/00-09_System/00_Index/Compiled/catalogue/`). Because git-aware tools skip git-ignored folders from the repository root, target that path explicitly. Read existing notes, source cards, and prior unreviewed `gathered/` reports first; search externally only for what the vault lacks or for tool cards marked stale.

## Where reports land

- **External sources (papers, official docs, specifications, repositories):** write an unfiltered report from `00-09_System/03_Templates/gathered.md` to `NEXUS/00-09_System/01_Inbox/gathered/<YYYY-MM-DD>-<slug>.md`, add one queue line on `NEXUS/00-09_System/01_Inbox/agents.md` with its UTC timestamp ID, and rebuild the catalogue (`python3 tools/catalogue.py --nexus NEXUS --settings 00-09_System/00_Index/catalogue.toml --write`). Every source keeps its URL/DOI, version or access date, and verbatim quotes with section/line anchors.
- **Untrusted websites:** read in a vault-free session returning a plain memo, then file the memo here.
- **Internal codebase or vault-only lookup:** return the cited report directly in conversation without creating an inbox file.

`gather` never writes cards or knowledge notes directly: `librarian` + the owner's yes act as the quality filter into the library.

## Report format

**A report, not advocacy.** The moment a researcher argues for one answer, it ceases to be neutral evidence.

| Section | Contents |
|---|---|
| **Question restated** | Exact scope understood before searching |
| **Findings** | Organized by the question's structure, not search chronology |
| **Cited evidence** | Every claim backed by `file:line`, command output, or verbatim source quote + link |
| **Could not establish** | Explicit gaps — a named gap is a result; a hidden gap becomes a hallucination |
| **Not examined** | Explicit boundary drawn so the owner can widen it if needed |

## Research discipline

1. Cite every claim; mark anything unverified explicitly as unsourced.
2. Separate what a source *explicitly states* from what the reporter *infers*.
3. Surface contradictions between sources rather than smoothing them over.
4. Report empty searches explicitly (*"checked A, B, C — not found"*).
5. Never fix unrelated defects encountered along the way: log one line on `agents.md`.

## Verification

State the brief before launching: *the exact question, what counts as verified evidence, and the stop boundary.*

## What it does not do

It makes no decisions, recommendations, notes, source cards, or commits.
