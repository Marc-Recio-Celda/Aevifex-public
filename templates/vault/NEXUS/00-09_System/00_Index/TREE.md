# TREE — vault layout and naming rules

<!-- why: defines Johnny.Decimal area/category naming checked by `tools/lint.py`. -->

## Naming rules

1. Top-level areas follow `NN-NN_Name` (e.g. `00-09_System`, `10-19_Knowledge`, `40-49_Projects`).
2. Categories inside an area follow `NN_Name` (e.g. `01_Inbox`, `11_Methods`, `41_Example`).
3. Folder and file names use ASCII letters, digits, hyphens, underscores and dots — no spaces in system paths.

## The rename map

<!-- old names: this table maps historical folder names to current ones on purpose -->

| Old | New |
|---|---|
| `90_Office/` | `00-09_System/02_Office/` |
| `93_Notebook/` | `00-09_System/01_Inbox/` |
| `98_PROJECTS/` | `40-49_Projects/` |
| `99_SYSTEM/` | `00-09_System/` |
