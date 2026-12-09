---
name: update-figures
description: Update data/key_figures.json and knowledge/key-figures.md for a new financial year from official sources. Use after each Union Budget / Finance Act or when a figure looks outdated.
---
Follow `UPDATING.md`. Research official sources first (incometax.gov.in, incometaxindia.gov.in, Finance Act, CBDT circulars), then reputable guides to cross-check. Add a new FY block; never overwrite old years. Status: `verified` only for Act/CBDT text, `reported` for published guides, `unverified` otherwise. Under the Income-tax Act 2025, note new section numbers. Run `python -m unittest discover -s tests -t .` and show the diff to the user for approval.
