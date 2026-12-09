"""Deterministic roll-up of extracted documents. No LLM involved."""
import json
from pathlib import Path

from .figures import normalise_fy


def _n(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0.0


def aggregate(extracted_dir, fy=None):
    recs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(extracted_dir).glob("*.json"))]
    if fy is not None:
        key = normalise_fy(fy)

        def keep(r):
            v = r.get("financial_year")
            try:
                return v is None or normalise_fy(v) == key
            except ValueError:
                return True
        recs = [r for r in recs if keep(r)]

    s = {"salary": {"gross": 0.0, "exempt_allowances": 0.0, "professional_tax": 0.0, "employer_nps": 0.0,
                    "tds": 0.0, "employers": 0, "regimes_opted": []},
         "interest": {"savings": 0.0, "fd": 0.0, "nro": 0.0, "nre_fcnr_exempt": 0.0, "tds": 0.0},
         "dividend": 0.0,
         "capital_gains": {"stcg_111a": 0.0, "ltcg_112a": 0.0, "other": 0.0},
         "deductions": {"80c": 0.0, "80ccd1b": 0.0, "80d_self": 0.0, "80d_parents": 0.0,
                        "home_loan_interest": 0.0, "other": 0.0},
         "rent_paid": 0.0, "tds_per_26as": None, "ais": None, "needs_review": []}

    def review(r, msg):
        s["needs_review"].append({"file": r.get("source_file"), "warnings": [msg] if isinstance(msg, str) else msg})

    for r in recs:
        f, t = r.get("fields") or {}, r.get("doc_type")
        if r.get("warnings"):
            review(r, r["warnings"])
        if t == "form16":
            sal = s["salary"]
            sal["gross"] += _n(f.get("gross_salary")); sal["exempt_allowances"] += _n(f.get("exempt_allowances"))
            sal["professional_tax"] += _n(f.get("professional_tax")); sal["employer_nps"] += _n(f.get("employer_nps"))
            sal["tds"] += _n(f.get("tds")); sal["employers"] += 1
            if f.get("regime_opted"):
                sal["regimes_opted"].append(f["regime_opted"])
            for sec, amt in (f.get("deductions_chapter_via") or {}).items():
                key = str(sec).lower().replace("(", "").replace(")", "").replace(" ", "")
                bucket = key if key in s["deductions"] else "other"
                s["deductions"][bucket] += _n(amt)
        elif t == "interest_certificate":
            acct = f.get("account_type")
            bucket = {"savings": "savings", "fd": "fd", "nro": "nro"}.get(acct, "nre_fcnr_exempt" if acct in ("nre", "fcnr") else "fd")
            if acct not in ("savings", "fd", "nro", "nre", "fcnr"):
                review(r, "Account type unclear; counted as FD interest.")
            s["interest"][bucket] += _n(f.get("interest"))
            s["interest"]["tds"] += _n(f.get("tds"))
        elif t == "capital_gains_statement":
            cg = s["capital_gains"]
            cg["stcg_111a"] += _n(f.get("stcg_111a")); cg["ltcg_112a"] += _n(f.get("ltcg_112a"))
            cg["other"] += _n(f.get("other_capital_gains"))
            if _n(f.get("other_capital_gains")):
                review(r, "Other capital gains (property, debt funds, foreign shares) need manual treatment.")
        elif t == "investment_proof":
            sec = f.get("section") if f.get("section") in s["deductions"] else "other"
            s["deductions"][sec] += _n(f.get("amount"))
        elif t == "rent_receipt":
            s["rent_paid"] += _n(f.get("rent_paid"))
        elif t == "form26as":
            s["tds_per_26as"] = (s["tds_per_26as"] or 0.0) + _n(f.get("tds_total"))
        elif t == "ais_tis":
            s["ais"] = {k: f.get(k) for k in ("savings_interest", "fd_interest", "dividend", "tds_total")}
            s["dividend"] = max(s["dividend"], _n(f.get("dividend")))

    if len(set(s["salary"]["regimes_opted"])) > 1:
        s["needs_review"].append({"file": "form16", "warnings": ["Employers used different regimes; you choose one in the return."]})
    if s["salary"]["employers"] > 1:
        s["needs_review"].append({"file": "form16", "warnings": ["More than one employer: standard deduction and basic exemption apply only once; TDS may be too low."]})
    tds_docs = s["salary"]["tds"] + s["interest"]["tds"]
    if s["tds_per_26as"] is not None and abs(s["tds_per_26as"] - tds_docs) > 1:
        s["needs_review"].append({"file": "form26as", "warnings": [
            f"TDS in 26AS ({s['tds_per_26as']:,.0f}) differs from Form 16 + certificates ({tds_docs:,.0f}). "
            "Only TDS shown in 26AS/AIS is credited; resolve with the deductor."]})
    if s["ais"]:
        for k, ours in (("savings_interest", s["interest"]["savings"] + s["interest"]["nro"]), ("fd_interest", s["interest"]["fd"])):
            theirs = s["ais"].get(k)
            if isinstance(theirs, (int, float)) and abs(theirs - ours) > 1:
                s["needs_review"].append({"file": "ais", "warnings": [
                    f"AIS {k} ({theirs:,.0f}) differs from certificates ({ours:,.0f}). Report at least the AIS figure or give feedback in AIS."]})
    return s


def to_markdown(s):
    sal, i, cg, d = s["salary"], s["interest"], s["capital_gains"], s["deductions"]
    lines = ["# Extracted summary (generated, verify against originals)", "",
             f"- Salary: gross {sal['gross']:,.0f}, exempt allowances {sal['exempt_allowances']:,.0f}, "
             f"professional tax {sal['professional_tax']:,.0f}, TDS {sal['tds']:,.0f} ({sal['employers']} employer(s))",
             f"- Interest: savings {i['savings']:,.0f}, FD {i['fd']:,.0f}, NRO {i['nro']:,.0f}, "
             f"NRE/FCNR (exempt for NRIs) {i['nre_fcnr_exempt']:,.0f}, TDS {i['tds']:,.0f}",
             f"- Dividend: {s['dividend']:,.0f}",
             f"- Capital gains: STCG 111A {cg['stcg_111a']:,.0f}, LTCG 112A {cg['ltcg_112a']:,.0f}, other {cg['other']:,.0f}",
             "- Deductions (old regime): " + ", ".join(f"{k} {v:,.0f}" for k, v in d.items()),
             f"- Rent paid: {s['rent_paid']:,.0f}",
             f"- TDS per 26AS: {'not provided' if s['tds_per_26as'] is None else format(s['tds_per_26as'], ',.0f')}", ""]
    if s["needs_review"]:
        lines.append("## Needs manual review")
        for n in s["needs_review"]:
            lines.append(f"- {n['file']}: " + "; ".join(n["warnings"]))
    return "\n".join(lines) + "\n"


def write_summary(extracted_dir, out_dir, fy=None):
    s = aggregate(extracted_dir, fy)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(s, indent=2), encoding="utf-8")
    (out / "extracted-summary.md").write_text(to_markdown(s), encoding="utf-8")
    return s
