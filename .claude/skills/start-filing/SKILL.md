---
name: start-filing
description: Start an Indian income tax return for a financial year. Shows deadline status, screens scope, and starts intake. Use when the user says "start my ITR", "file my Indian taxes" or names a financial year.
---
1. Show the disclaimer from CLAUDE.md.
2. Ask which financial year (e.g. 2025-26). Show deadline status from `knowledge/key-figures.md`: original due date, belated return deadline, revised return deadline, updated return (ITR-U). Today's date matters: if the original due date has passed, explain the belated return and the late fee.
3. Delegate to the `tax-intake` subagent.
4. Summarise residency result, scope result, missing info, next step (`check-documents`).
