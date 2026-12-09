"""Deterministic Indian income tax calculations (individuals below 60, income up to the surcharge threshold).

No LLM involved. Every result lists the figures used that are not fully verified.
Out of scope (raises ValueError): income above the surcharge threshold, negative inputs.
"""
from .figures import Figures

DEDUCTION_KEYS = ("80c", "80ccd1b", "80d_self", "80d_parents", "80tta", "home_loan_interest", "other_old", "employer_nps")


def _non_negative(**kw):
    for name, v in kw.items():
        if v is None or v < 0:
            raise ValueError(f"{name} must be >= 0 (got {v})")


def _round10(x):
    """Tax payable is rounded to the nearest multiple of ten rupees."""
    return int(round(x / 10.0)) * 10


def slab_tax(income, slabs):
    tax, lower = 0.0, 0
    for upper, rate in slabs:
        if upper is None or income <= upper:
            return tax + max(0, income - lower) * rate
        tax += (upper - lower) * rate
        lower = upper
    return tax


def _old_deductions(f, d, notes):
    caps = {
        "80c": f.get("cap_80c"),
        "80ccd1b": f.get("cap_80ccd1b"),
        "80d_self": f.get("cap_80d_self"),
        "80d_parents": f.get("cap_80d_parents_senior") if d.get("parents_senior") else f.get("cap_80d_parents"),
        "80tta": f.get("cap_80tta"),
        "home_loan_interest": f.get("cap_home_loan_interest_self_occupied"),
    }
    total = 0.0
    for k, cap in caps.items():
        v = float(d.get(k, 0) or 0)
        _non_negative(**{k: v})
        if v > cap:
            notes.append(f"{k}: {v:,.0f} capped at {cap:,.0f}")
        total += min(v, cap)
    other = float(d.get("other_old", 0) or 0)
    _non_negative(other_old=other)
    if other:
        notes.append(f"other old-regime deductions taken as given: {other:,.0f} (check limits)")
    return total + other


def compute_tax(fy, regime="new", resident=True, salary=0.0, exempt_allowances=0.0, professional_tax=0.0,
                other_income=0.0, stcg_111a=0.0, ltcg_112a=0.0, deductions=None):
    """Tax for one person and one year.

    salary: gross salary (Form 16 Part B, before exemptions)
    exempt_allowances: HRA/LTA etc. exempt under the old regime (ignored in the new regime)
    other_income: interest, net house property income, other sources (taxed at slab rates)
    stcg_111a / ltcg_112a: listed equity / equity fund gains (special rates)
    deductions: dict with keys in DEDUCTION_KEYS (+ 'parents_senior': bool). Old regime uses all except
                employer_nps is allowed in both regimes.
    """
    if regime not in ("new", "old"):
        raise ValueError("regime must be 'new' or 'old'")
    d = dict(deductions or {})
    _non_negative(salary=salary, exempt_allowances=exempt_allowances, professional_tax=professional_tax,
                  other_income=other_income, stcg_111a=stcg_111a, ltcg_112a=ltcg_112a)
    f = Figures(fy)
    notes = []
    p = regime + "_"

    # Salary
    std = min(f.get(p + "standard_deduction"), salary) if salary > 0 else 0
    if regime == "old":
        salary_income = max(0.0, salary - exempt_allowances - std - professional_tax)
    else:
        salary_income = max(0.0, salary - std)
        if exempt_allowances or professional_tax:
            notes.append("HRA/LTA exemptions and professional tax are not allowed in the new regime; ignored.")

    gross_normal = salary_income + other_income

    # Deductions (cannot reduce special-rate capital gains)
    employer_nps = float(d.get("employer_nps", 0) or 0)
    _non_negative(employer_nps=employer_nps)
    if regime == "old":
        ded = _old_deductions(f, d, notes) + employer_nps
    else:
        ded = employer_nps
        if any(float(d.get(k, 0) or 0) for k in DEDUCTION_KEYS if k != "employer_nps"):
            notes.append("80C/80D/80CCD(1B)/80TTA/home-loan interest are not allowed in the new regime; ignored.")
    if not resident and float(d.get("80tta", 0) or 0) and regime == "old":
        notes.append("80TTA for NRIs applies to NRO savings interest only, not FD interest.")
    ded = min(ded, gross_normal)
    normal_taxable = gross_normal - ded

    total_income = normal_taxable + stcg_111a + ltcg_112a
    if total_income > f.get("surcharge_threshold"):
        raise ValueError("Income above the surcharge threshold is out of scope. Use the official calculator or a CA.")

    # Normal (slab) tax
    s_tax = slab_tax(normal_taxable, f.get(p + "slabs"))

    # Special-rate gains. Residents may use any unused basic exemption against them; NRIs may not.
    ltcg_after_exemption = max(0.0, ltcg_112a - f.get("ltcg_112a_exemption"))
    stcg_t, ltcg_t = stcg_111a, ltcg_after_exemption
    if resident:
        basic = f.get(p + "slabs")[0][0]
        shortfall = max(0.0, basic - normal_taxable)
        used = min(shortfall, stcg_t)  # use against the higher-rate gain first
        stcg_t -= used
        ltcg_t = max(0.0, ltcg_t - (shortfall - used))
    special_tax = stcg_t * f.get("stcg_111a_rate") + ltcg_t * f.get("ltcg_112a_rate")

    # Rebate (residents only, never against special-rate tax)
    rebate, relief = 0.0, 0.0
    if resident:
        limit = f.get(p + "rebate_income_limit")
        if total_income <= limit:
            rebate = min(s_tax, f.get(p + "rebate_max"))
        elif regime == "new" and stcg_111a == 0 and ltcg_112a == 0 and normal_taxable > limit:
            # Marginal relief: tax on normal income may not exceed the income above the limit.
            relief = max(0.0, s_tax - (normal_taxable - limit))
            if relief:
                notes.append("Marginal relief near the rebate limit applied (verify; rule from memory).")
        if (stcg_111a or ltcg_112a) and total_income > limit and normal_taxable <= limit:
            notes.append("Rebate eligibility with capital gains is computed on total income including gains; "
                         "sources differ, so check this case manually.")
    else:
        notes.append("Non-residents get no rebate and cannot set the basic exemption off against capital gains.")

    tax_before_cess = max(0.0, s_tax - rebate - relief) + special_tax
    cess = tax_before_cess * f.get("cess_rate")
    total = _round10(tax_before_cess + cess)
    return {
        "fy": f.fy, "regime": regime, "resident": resident,
        "salary_income": round(salary_income, 2), "other_income": round(other_income, 2),
        "deductions_allowed": round(ded, 2), "normal_taxable_income": round(normal_taxable, 2),
        "stcg_111a": stcg_111a, "ltcg_112a": ltcg_112a, "total_income": round(total_income, 2),
        "slab_tax": round(s_tax, 2), "rebate": round(rebate, 2), "marginal_relief": round(relief, 2),
        "special_rate_tax": round(special_tax, 2), "cess": round(cess, 2), "total_tax": total,
        "notes": notes, "warnings": f.warnings(),
    }


def compare_regimes(fy, tds_paid=0.0, **kw):
    """Run both regimes; recommend the lower. Includes refund/payable against TDS if given."""
    _non_negative(tds_paid=tds_paid)
    new = compute_tax(fy, regime="new", **kw)
    old = compute_tax(fy, regime="old", **kw)
    better = "new" if new["total_tax"] <= old["total_tax"] else "old"
    out = {
        "new_regime_tax": new["total_tax"], "old_regime_tax": old["total_tax"], "lower": better,
        "difference": abs(new["total_tax"] - old["total_tax"]),
        "new": new, "old": old,
        "note": "Salaried individuals without business income can choose the regime each year in the return. "
                "The new regime is the default; the old regime must be opted for by the due date.",
    }
    if tds_paid:
        best = min(new["total_tax"], old["total_tax"])
        out["tds_paid"] = tds_paid
        out["refund_or_payable"] = round(tds_paid - best, 2)  # positive = refund
    return out


def residency(days_in_india, days_prev_4_years, citizen_or_pio_visiting=True, indian_income=0.0,
              taxed_elsewhere=True):
    """Residential status for an individual (rules as under the 1961 Act; check for Tax Year 2026-27).

    Returns 'resident', 'non-resident' or 'resident (likely RNOR)' with the reasoning.
    RNOR needs a 7-10 year history, so it is flagged rather than fully decided.
    """
    _non_negative(days_in_india=days_in_india, days_prev_4_years=days_prev_4_years, indian_income=indian_income)
    reasons, status = [], "non-resident"
    if days_in_india >= 182:
        status = "resident"
        reasons.append("In India 182 days or more.")
    elif days_prev_4_years >= 365:
        if not citizen_or_pio_visiting and days_in_india >= 60:
            status = "resident"
            reasons.append("60+ days this year and 365+ days in the previous 4 years.")
        elif citizen_or_pio_visiting and indian_income > 1500000 and days_in_india >= 120:
            status = "resident (likely RNOR)"
            reasons.append("Indian citizen/PIO visiting with Indian income above 15 lakh: 120-day test met.")
        elif not citizen_or_pio_visiting:
            reasons.append("Fewer than 60 days in India this year.")
        else:
            reasons.append("The 60-day test is replaced by 182 days for Indian citizens/PIOs visiting India.")
    else:
        reasons.append("Fewer than 182 days and fewer than 365 days in the previous 4 years.")
    if status == "non-resident" and citizen_or_pio_visiting and indian_income > 1500000 and not taxed_elsewhere:
        status = "resident (likely RNOR)"
        reasons.append("Deemed resident: Indian citizen with Indian income above 15 lakh not taxed in any other country.")
    if status == "resident":
        reasons.append("May still be RNOR if non-resident in 9 of the last 10 years or in India 729 days or less "
                       "in the last 7 years; check your history.")
    return {"status": status, "reasons": reasons,
            "warnings": ["Residency rules from memory and published guides; confirm on incometax.gov.in."]}


def nri_interest(fy, nro_interest, tds_deducted, other_indian_income=0.0, dtaa_rate=None, regime="new"):
    """NRI with mainly NRO interest: compare slab tax vs DTAA rate and estimate the TDS refund.

    dtaa_rate: e.g. 0.10 for Germany (needs TRC and Form 10F). None = slab only.
    """
    _non_negative(nro_interest=nro_interest, tds_deducted=tds_deducted, other_indian_income=other_indian_income)
    slab = compute_tax(fy, regime=regime, resident=False, other_income=nro_interest + other_indian_income)
    res = {"slab_tax": slab["total_tax"], "tds_deducted": tds_deducted, "warnings": slab["warnings"],
           "notes": ["NRE and FCNR interest is exempt for NRIs and is not included here."]}
    best = slab["total_tax"]
    if dtaa_rate is not None:
        _non_negative(dtaa_rate=dtaa_rate)
        dtaa_tax = _round10(nro_interest * dtaa_rate + slab_tax_other(fy, regime, other_indian_income))
        res["dtaa_tax"] = dtaa_tax
        res["notes"].append("DTAA rate needs a Tax Residency Certificate and Form 10F; treaty rate is applied "
                            "without cess here (verify).")
        best = min(best, dtaa_tax)
    res["lower_tax"] = best
    res["estimated_refund"] = round(max(0.0, tds_deducted - best), 2)
    res["estimated_payable"] = round(max(0.0, best - tds_deducted), 2)
    return res


def slab_tax_other(fy, regime, other_income):
    if not other_income:
        return 0.0
    return compute_tax(fy, regime=regime, resident=False, other_income=other_income)["total_tax"]
