# Indian Tax Helper (indian-tax-filing)

A Claude-powered helper for individuals preparing their Indian income tax return (ITR): salaried residents and NRIs with Indian income. You file and e-verify yourself on [incometax.gov.in](https://www.incometax.gov.in).

Not tax advice. Not a replacement for a Chartered Accountant.

> FY 2025-26 (AY 2026-27): the belated-return deadline is reported as **31 Dec 2026**. NRIs with TDS on NRO interest often get most of it refunded by filing ITR-2.

## Two ways to use it
**1. Chat (no code):** open this folder in Claude Code or Cowork and say "start my ITR for 2025-26".

**2. Automation (Python):**
Needs Python 3.10+ (calculators alone run on 3.9). On Windows use `python` instead of `python3`.
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...            # your own key
# If the agent step says the Claude Code CLI is missing: npm install -g @anthropic-ai/claude-code

mkdir -p private/inbox                  # put unlocked PDFs/photos of Form 16, AIS, 26AS, statements here
cp templates/my-tax-data.template.md private/my-tax-data.md   # fill in
python -m itrhelper run --fy 2025-26    # extract -> aggregate -> agent review -> private/report.md
```
Individual steps:
```bash
python -m itrhelper extract                       # documents -> private/extracted/*.json (asks before upload;
                                                  # already-processed files are skipped, --force to redo)
python -m itrhelper aggregate --fy 2025-26        # totals + 26AS/AIS reconciliation -> private/summary.json

python -m itrhelper calc residency --days 24 --days-prev-4 110
python -m itrhelper calc compare --fy 2025-26 --salary 1500000 --exempt-allowances 200000 --80c 150000 --80d-self 25000 --tds 100000
python -m itrhelper calc tax --fy 2025-26 --regime new --salary 1300000
python -m itrhelper calc nri-interest --fy 2025-26 --interest 300000 --tds 93600 --dtaa-rate 0.10
python -m itrhelper calc compare --fy 2025-26 --nri --other-income 300000 --ltcg 90000 --tds 93600
```
Tests: `python -m unittest discover -s tests -t .`

Supported documents: PDF (up to ~30 MB), JPG/PNG/WEBP/GIF (up to ~5 MB). Remove PDF passwords first (AIS, 26AS and Form 16 are usually protected).

## What the calculators cover
- Old vs new regime for individuals below 60, income up to 50 lakh (surcharge cases are refused, not guessed).
- Standard deduction, 87A rebate with new-regime marginal relief, 4% cess, rounding to 10 rupees.
- STCG 111A / LTCG 112A at special rates, with the 1.25 lakh LTCG exemption and residents' basic-exemption set-off.
- Old-regime deduction caps (80C, 80CCD(1B), 80D, 80TTA, home-loan interest).
- NRIs: no rebate, no basic-exemption set-off against gains, NRO interest slab vs DTAA rate, refund estimate.
- Residency (resident / likely RNOR / non-resident) from days in India.

Every result lists the figures used that are not fully verified.

## How it is built
- **LLM for fuzzy work:** document reading (`extract.py`, Claude API with PDF/image input and forced tool-use), regime advice and review (Agent SDK in `pipeline.py` with the subagents in `.claude/agents/`).
- **Code for numbers:** `calc.py` and `aggregate.py` are deterministic and unit-tested. Figures come from `data/key_figures.json` with a financial year and a status (`verified`, `reported`, `unverified`).
- **Guardrails:** `CLAUDE.md` rules, `.claude/settings.json` permissions, `.claude/hooks/guard.py` (blocks PAN/Aadhaar/IBAN outside `private/`, blocks staging or uploading `private/`), extraction output redacted before saving.

## Privacy
- Everything personal lives in `private/` (git-ignored).
- `extract`/`run` send documents to the Anthropic API after an explicit confirmation. Skip them if you prefer; the chat flow and calculators work without uploads.
- Never paste PAN, Aadhaar, account numbers, portal passwords or OTPs into chat.

## Layout
```
CLAUDE.md                agent rules
.claude/agents|skills    subagents and workflow skills
.claude/hooks/guard.py   privacy hook
itrhelper/               calc, extract, aggregate, pipeline, CLI
data/key_figures.json    FY-tagged figures
knowledge/               residency, ITR forms, deductions, NRI/DTAA, documents, figures and deadlines
tests/                   unit tests
examples/                fictional sample data
UPDATING.md              yearly refresh checklist
```

## Scope
Out of scope: business/professional income, F&O/intraday, property and other non-equity capital gains, residents' foreign assets/income, income above 50 lakh, age 60+, HUFs, crypto, notices.

## Contributing
Open a PR (see the template). Update figures with a source link (see UPDATING.md). Never include personal data.

## License
MIT
