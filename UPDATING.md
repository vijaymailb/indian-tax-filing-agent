# Yearly update checklist

Do this after each Union Budget / Finance Act (or ask Claude: "update figures for 2027-28" to use the `update-figures` skill).

1. Check official sources: incometax.gov.in, incometaxindia.gov.in, the Finance Act, CBDT circulars and notifications.
2. Add a new FY block to `data/key_figures.json`. Do not overwrite earlier years.
3. Status values: `verified` (Act/CBDT text), `reported` (published guides), `unverified` (not checked).
4. Mirror changes in `knowledge/key-figures.md` (rates and deadlines) and `knowledge/itr-forms.md`.
5. Under the Income-tax Act 2025, update section references used in the docs.
6. Run `python -m unittest discover -s tests -t .`; add tests for any rule that changed shape.
7. Open a PR with source links in the description.
