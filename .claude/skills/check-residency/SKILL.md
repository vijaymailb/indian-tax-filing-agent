---
name: check-residency
description: Determine resident / RNOR / non-resident status for a financial year. Use when the user lives abroad, moved during the year, or asks "am I an NRI for tax".
---
1. Read `knowledge/residency.md`.
2. Ask for days in India this FY, days in the previous 4 FYs, citizenship/PIO, Indian income above 15 lakh, and whether they are taxed in another country.
3. Run `python -m itrhelper calc residency --days D --days-prev-4 P [--indian-income X] [--not-taxed-elsewhere] [--not-visiting]`.
4. Explain the result and its consequences (ITR form, rebate, what income is taxable, NRE interest). If RNOR is possible, list the history needed to confirm.
