---
name: extract-documents
description: Read Form 16, AIS, 26AS, interest certificates, broker capital gains statements and proofs from private/inbox into JSON via the Claude API, then summarise. Use when the user has documents to process.
---
1. Tell the user: files in `private/inbox/` will be sent to the Anthropic API; PAN, Aadhaar, IBAN and account numbers are redacted before saving. Password-protected PDFs (common for AIS/26AS/Form 16) must be unlocked or printed to PDF first.
2. Ask for confirmation, then have the user run `python -m itrhelper extract` and `python -m itrhelper aggregate --fy FY` themselves.
3. Read `private/extracted-summary.md`. Go through every item under "Needs manual review", especially 26AS/AIS mismatches.
