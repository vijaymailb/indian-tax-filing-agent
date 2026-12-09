"""Worked examples checked by hand (FY 2025-26 figures in data/key_figures.json)."""
import unittest

from itrhelper import calc
from itrhelper.figures import normalise_fy


class TaxTests(unittest.TestCase):
    def tax(self, **kw):
        return calc.compute_tax("2025-26", **kw)["total_tax"]

    def test_new_regime_zero_tax_up_to_12_75_lakh_salary(self):
        self.assertEqual(self.tax(regime="new", salary=1275000), 0)

    def test_new_regime_marginal_relief(self):
        r = calc.compute_tax("2025-26", regime="new", salary=1300000)  # taxable 12.25L
        self.assertEqual(r["slab_tax"], 63750)
        self.assertEqual(r["marginal_relief"], 38750)
        self.assertEqual(r["total_tax"], 26000)  # 25,000 + 4% cess

    def test_new_regime_20_lakh(self):
        # taxable 19.25L: 20k + 40k + 60k + 65k = 185,000 + cess
        self.assertEqual(self.tax(regime="new", salary=2000000), 192400)

    def test_old_regime_with_80c(self):
        # 10L - 50k - 1.5L = 8L: 12,500 + 60,000 = 72,500 + cess
        self.assertEqual(self.tax(regime="old", salary=1000000, deductions={"80c": 150000}), 75400)

    def test_old_regime_rebate_at_5_lakh(self):
        self.assertEqual(self.tax(regime="old", salary=550000), 0)

    def test_nri_gets_no_rebate(self):
        self.assertEqual(self.tax(regime="old", resident=False, salary=550000), 13000)

    def test_old_deduction_caps(self):
        r = calc.compute_tax("2025-26", regime="old", salary=2000000, deductions={"80c": 200000, "80d_self": 40000})
        self.assertEqual(r["deductions_allowed"], 175000)
        self.assertTrue(any("capped" in n for n in r["notes"]))

    def test_new_regime_ignores_old_deductions(self):
        a = self.tax(regime="new", salary=1500000)
        b = self.tax(regime="new", salary=1500000, deductions={"80c": 150000}, exempt_allowances=100000)
        self.assertEqual(a, b)

    def test_ltcg_resident_uses_basic_exemption(self):
        # other 2L, LTCG 8L: 6.75L after 1.25L exemption, minus unused basic 2L = 4.75L @12.5% = 59,375 + cess
        self.assertEqual(self.tax(regime="new", other_income=200000, ltcg_112a=800000), 61750)

    def test_ltcg_nri_no_basic_exemption_setoff(self):
        # 6.75L @12.5% = 84,375 + cess = 87,750
        self.assertEqual(self.tax(regime="new", resident=False, other_income=200000, ltcg_112a=800000), 87750)

    def test_small_ltcg_fully_exempt(self):
        self.assertEqual(self.tax(regime="new", other_income=200000, ltcg_112a=300000), 0)

    def test_stcg_resident(self):
        # other 1L, STCG 5L, unused basic 3L -> 2L @20% = 40,000 + cess
        self.assertEqual(self.tax(regime="new", other_income=100000, stcg_111a=500000), 41600)

    def test_surcharge_cases_refused(self):
        with self.assertRaises(ValueError):
            calc.compute_tax("2025-26", salary=6000000)

    def test_negative_input_refused(self):
        with self.assertRaises(ValueError):
            calc.compute_tax("2025-26", salary=-1)

    def test_unknown_year(self):
        with self.assertRaises(KeyError):
            calc.compute_tax("2019-20", salary=100)

    def test_rounding_to_ten(self):
        self.assertEqual(self.tax(regime="new", salary=1600000) % 10, 0)

    def test_compare(self):
        r = calc.compare_regimes("2025-26", tds_paid=100000, salary=1500000, exempt_allowances=200000,
                                 deductions={"80c": 150000, "80d_self": 25000})
        self.assertEqual(r["new_regime_tax"], 97500)
        self.assertEqual(r["old_regime_tax"], 140400)
        self.assertEqual(r["lower"], "new")
        self.assertEqual(r["refund_or_payable"], 2500)

    def test_fy_normalisation(self):
        self.assertEqual(normalise_fy("2025-2026"), "2025-26")
        self.assertEqual(normalise_fy("FY2025-26"), "2025-26")
        self.assertEqual(normalise_fy(2026), "2026-27")


class ResidencyTests(unittest.TestCase):
    def test_182_days(self):
        self.assertEqual(calc.residency(200, 0)["status"], "resident")

    def test_visiting_nri(self):
        self.assertEqual(calc.residency(70, 400)["status"], "non-resident")

    def test_120_day_rule_high_income(self):
        self.assertEqual(calc.residency(130, 400, indian_income=2000000)["status"], "resident (likely RNOR)")

    def test_60_day_rule_not_visiting(self):
        self.assertEqual(calc.residency(70, 400, citizen_or_pio_visiting=False)["status"], "resident")

    def test_deemed_resident(self):
        r = calc.residency(10, 0, indian_income=2000000, taxed_elsewhere=False)
        self.assertEqual(r["status"], "resident (likely RNOR)")


class NriInterestTests(unittest.TestCase):
    def test_low_interest_full_refund(self):
        r = calc.nri_interest("2025-26", 300000, 93600, dtaa_rate=0.10)
        self.assertEqual(r["lower_tax"], 0)
        self.assertEqual(r["estimated_refund"], 93600)

    def test_slab_beats_dtaa(self):
        r = calc.nri_interest("2025-26", 600000, 187200, dtaa_rate=0.10)
        self.assertEqual(r["slab_tax"], 10400)  # 2L @5% = 10,000 + cess
        self.assertEqual(r["lower_tax"], 10400)

    def test_dtaa_beats_slab(self):
        r = calc.nri_interest("2025-26", 2000000, 624000, dtaa_rate=0.10)
        self.assertEqual(r["slab_tax"], 208000)
        self.assertEqual(r["dtaa_tax"], 200000)
        self.assertEqual(r["lower_tax"], 200000)


if __name__ == "__main__":
    unittest.main()
