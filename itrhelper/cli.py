import argparse
import json
import sys

from . import calc
from .aggregate import write_summary
from .extract import extract_inbox, format_report
from .pipeline import PRIVATE, require_api_key, run


def _income_args(a):
    a.add_argument("--fy", required=True, help="financial year, e.g. 2025-26")
    a.add_argument("--nri", action="store_true", help="non-resident (no rebate, no basic exemption against gains)")
    a.add_argument("--salary", type=float, default=0, help="gross salary (Form 16)")
    a.add_argument("--exempt-allowances", type=float, default=0, help="HRA/LTA etc. exempt (old regime only)")
    a.add_argument("--professional-tax", type=float, default=0)
    a.add_argument("--other-income", type=float, default=0, help="interest, net house property, other sources")
    a.add_argument("--stcg", type=float, default=0, help="STCG on listed equity/equity funds (111A)")
    a.add_argument("--ltcg", type=float, default=0, help="LTCG on listed equity/equity funds (112A), before exemption")
    for k in ("80c", "80ccd1b", "80d-self", "80d-parents", "80tta", "home-loan-interest", "other-old", "employer-nps"):
        a.add_argument(f"--{k}", type=float, default=0)
    a.add_argument("--parents-senior", action="store_true")


def _income_kwargs(args):
    d = {k.replace("-", "_"): getattr(args, k.replace("-", "_")) for k in
         ("80c", "80ccd1b", "80d-self", "80d-parents", "80tta", "home-loan-interest", "other-old", "employer-nps")}
    d["parents_senior"] = args.parents_senior
    return dict(resident=not args.nri, salary=args.salary, exempt_allowances=args.exempt_allowances,
                professional_tax=args.professional_tax, other_income=args.other_income,
                stcg_111a=args.stcg, ltcg_112a=args.ltcg, deductions=d)


def main(argv=None):
    p = argparse.ArgumentParser(prog="itrhelper", description="Indian income tax helper (individuals). Not tax advice.")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("calc", help="deterministic calculators")
    cs = c.add_subparsers(dest="what", required=True)
    a = cs.add_parser("tax", help="tax under one regime"); _income_args(a)
    a.add_argument("--regime", choices=["new", "old"], default="new")
    a = cs.add_parser("compare", help="old vs new regime"); _income_args(a)
    a.add_argument("--tds", type=float, default=0, help="total TDS/advance tax paid, to estimate refund")
    a = cs.add_parser("residency", help="residential status")
    a.add_argument("--days", type=int, required=True, help="days in India this financial year")
    a.add_argument("--days-prev-4", type=int, required=True, help="days in India in the 4 previous years")
    a.add_argument("--not-visiting", action="store_true", help="not an Indian citizen/PIO visiting India")
    a.add_argument("--indian-income", type=float, default=0)
    a.add_argument("--not-taxed-elsewhere", action="store_true")
    a = cs.add_parser("nri-interest", help="NRI: NRO interest slab vs DTAA rate, refund estimate")
    a.add_argument("--fy", required=True); a.add_argument("--interest", type=float, required=True)
    a.add_argument("--tds", type=float, required=True); a.add_argument("--other-income", type=float, default=0)
    a.add_argument("--dtaa-rate", type=float, help="e.g. 0.10 for Germany (needs TRC + Form 10F)")
    a.add_argument("--regime", choices=["new", "old"], default="new")

    e = sub.add_parser("extract", help="extract documents in private/inbox with the Claude API")
    e.add_argument("--inbox", default=str(PRIVATE / "inbox")); e.add_argument("--yes", action="store_true")
    e.add_argument("--force", action="store_true", help="re-extract files that were already processed")
    g = sub.add_parser("aggregate", help="roll up private/extracted into private/summary.json")
    g.add_argument("--fy")
    r = sub.add_parser("run", help="extract + aggregate + agent review")
    r.add_argument("--fy", required=True); r.add_argument("--yes", action="store_true")
    r.add_argument("--skip-extract", action="store_true"); r.add_argument("--skip-agent", action="store_true")
    r.add_argument("--force", action="store_true")

    args = p.parse_args(argv)
    try:
        if args.cmd == "calc":
            if args.what == "tax":
                out = calc.compute_tax(args.fy, regime=args.regime, **_income_kwargs(args))
            elif args.what == "compare":
                out = calc.compare_regimes(args.fy, tds_paid=args.tds, **_income_kwargs(args))
            elif args.what == "residency":
                out = calc.residency(args.days, args.days_prev_4, citizen_or_pio_visiting=not args.not_visiting,
                                     indian_income=args.indian_income, taxed_elsewhere=not args.not_taxed_elsewhere)
            else:
                out = calc.nri_interest(args.fy, args.interest, args.tds, other_indian_income=args.other_income,
                                        dtaa_rate=args.dtaa_rate, regime=args.regime)
            print(json.dumps(out, indent=2))
        elif args.cmd == "extract":
            require_api_key()
            if not args.yes and input("Send documents to the Anthropic API? [y/N] ").strip().lower() != "y":
                print("Aborted. Nothing was sent."); return 1
            print(format_report(extract_inbox(args.inbox, PRIVATE / "extracted", force=args.force)))
        elif args.cmd == "aggregate":
            write_summary(PRIVATE / "extracted", PRIVATE, args.fy); print("Wrote private/summary.json")
        elif args.cmd == "run":
            run(args.fy, confirm_upload=not args.yes, skip_extract=args.skip_extract,
                skip_agent=args.skip_agent, force=args.force)
    except (KeyError, ValueError) as err:
        print(f"Error: {err}", file=sys.stderr); return 2
    except ImportError as err:
        print(f"Error: {err}. Run: pip install -r requirements.txt", file=sys.stderr); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
