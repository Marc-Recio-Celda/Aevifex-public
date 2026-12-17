---
name: create-note
description: Single entry point for creating or updating curated knowledge notes in the vault's knowledge domains, enforcing provenance citations, clean frontmatter, wikilink verification and catalogue rebuilds. Use when adding a new reference note, updating an existing note with new sources, or distilling project lessons into reusable theory.
---

# create-note

**The single door into the knowledge domains.** No ad-hoc script or unreviewed sweep writes directly into `NEXUS/10-19_*/`: every note enters through this procedure so the vault stays dense, linked, and traceable to primary sources.

## Occasion

- The owner asks for a new knowledge note or an update to an existing one.
- `librarian` has approval to integrate or extend a note from verified source cards or project lessons.
- Practical lessons learned on a project are ready to be distilled into domain reference theory.

## 1 · Search before writing

1. Search `NEXUS/00-09_System/00_Index/Compiled/catalogue/` for the concept and its synonyms.
2. If a note already covers the topic, **extend** it rather than creating a duplicate home. One canonical home per concept; every other reference links to it by its alias wikilink.
3. Inspect the target domain folder to follow its existing numbering and naming conventions (`TREE.md`).

## 2 · Structure and provenance

Every knowledge note is a **Standing** reference document (`KINDS.md`): concise, structured for fast retrieval, and backed by sources at the bottom.

```markdown
---
tags:
  - type/<concept|method|algorithm|engineering|tool>
  - domain/<domain>
  - <subtopic>
aliases:
  - <Canonical Name>
  - <Short Synonym>
status: active
---

# <Canonical Name>

> **Summary:** 1–3 sentences stating what this is, when to use it, and its key trade-off.

## Core mechanics

Dense prose, comparison tables, or short runnable examples (no filler headings).

## Failure modes and edge cases

Concrete traps and what invalidates the approach.

## Relationships

- [[Related-Note]] — exact dependency or contrast.

## Sources

- **<Primary source title / card ID>** (`00-09_System/04_Sources/cards/<card>.md` or URL/DOI): exact section/page used.
- **Project lesson** (`40-49_Projects/.../nexus/lessons.md`, `<date>`): empirical observation, if applicable.
```

### Rules

- **English throughout:** filenames, tags, headings and aliases stay in consistent English so wikilinks never split across languages.
- **Traceable claims:** every factual claim cites a primary source card, official documentation, or a measured project record. Unverified inferences are flagged explicitly rather than stated as fact.
- **Gate before writing:** on multi-note additions or domain restructuring, present the proposed file list, aliases and links for the owner's yes before creating files.

## 3 · Rebuild and verify

After writing or editing the note:
1. Rebuild the compiled catalogue:
   ```bash
   python3 tools/catalogue.py --nexus NEXUS --settings 00-09_System/00_Index/catalogue.toml --write
   ```
2. Verify all wikilinks and catalogue sync:
   ```bash
   python3 tools/library_check.py --nexus NEXUS --settings 00-09_System/00_Index/catalogue.toml --catalogue
   ```
3. Confirm exit code `0` (report `could not run` as not run, never as passed).

## What it does not do

It does not write unverified web noise directly into the vault (route raw research through `gather` first), never commits on the owner's behalf, and never creates duplicate notes for a concept that already has a home.
