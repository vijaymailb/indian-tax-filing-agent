---
name: run-pipeline
description: Explain and guide the one-command pipeline (extract, aggregate, agent review, report). Use when the user wants everything automated.
---
The user runs `python -m itrhelper run --fy FY` in their terminal (needs `ANTHROPIC_API_KEY`). It asks before uploading documents, writes `private/extracted-summary.md`, runs the regime-advisor and return-reviewer subagents, and writes `private/report.md`. Afterwards read the report with the user and go through open items.
