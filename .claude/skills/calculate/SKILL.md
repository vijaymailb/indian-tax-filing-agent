---
name: calculate
description: Run a deterministic tax calculation (tax, compare, residency, nri-interest) instead of doing arithmetic yourself. Use whenever a tax amount, refund or status is needed.
---
Run `python -m itrhelper calc <tax|compare|residency|nri-interest> ...` (see `python -m itrhelper calc <cmd> -h`). Report the result plus every `note` and `warning`. Never replace the calculator with your own arithmetic. If it says the year is unknown or the case is out of scope, tell the user and use `update-figures` or recommend a CA.
