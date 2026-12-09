---
name: nri-dtaa
description: NRI-specific help - NRO vs NRE interest, TDS refunds, DTAA treaty rates (e.g. Germany), TRC and Form 10F, which ITR form. Use when the user is a non-resident with Indian income.
---
1. Read `knowledge/nri-dtaa.md`.
2. Confirm NRI status (`check-residency`).
3. Identify Indian income: NRO interest, rent, dividends, capital gains. NRE/FCNR interest is exempt for NRIs.
4. Run `python -m itrhelper calc nri-interest --fy FY --interest X --tds Y [--dtaa-rate R]` and `calc compare --nri ...` if there is other income.
5. Explain TRC (from the foreign tax office) and Form 10F (filed online on the portal) for the treaty rate, and that excess TDS is refunded through the return. NRIs use ITR-2 (not ITR-1).
6. Mention that foreign income is generally not taxable in India for NRIs, and point to the country of residence for its own reporting (e.g. Indian income in a German return).
