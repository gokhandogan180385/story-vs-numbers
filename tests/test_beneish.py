import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from analysis_numbers import beneish


def panel(**overrides):
    data = dict(
        ticker="X",
        year=[2020, 2021],
        revenue=[100.0, 100.0],
        cogs=[60.0, 60.0],
        ar=[10.0, 10.0],
        ca=[50.0, 50.0],
        ppe=[40.0, 40.0],
        ta=[100.0, 100.0],
        dep=[5.0, 5.0],
        sga=[10.0, 10.0],
        cl=[20.0, 20.0],
        ltd=[10.0, 10.0],
        ni=[8.0, 8.0],
        cfo=[10.0, 10.0],
    )
    data.update(overrides)
    return pd.DataFrame(data)


class TestBeneish(unittest.TestCase):
    def test_identical_years_give_neutral_ratios(self):
        row = beneish(panel()).iloc[0]
        for name in ("DSRI", "GMI", "AQI", "SGI", "DEPI", "SGAI", "LVGI"):
            self.assertEqual(row[name], 1.0, name)
        self.assertAlmostEqual(row["TATA"], -0.02)
        # -4.84 + 0.92 + 0.528 + 0.404 + 0.892 + 0.115 - 0.172 + 4.679 * -0.02 - 0.327
        self.assertAlmostEqual(row["M"], -2.57358, places=4)
        self.assertFalse(row["flag"])
        self.assertEqual(row["missing"], "")

    def test_receivables_growth_raises_mscore_and_flags(self):
        row = beneish(panel(ar=[10.0, 20.0])).iloc[0]
        self.assertEqual(row["DSRI"], 2.0)
        self.assertAlmostEqual(row["M"], -1.65358, places=4)
        self.assertTrue(row["flag"])

    def test_missing_input_is_neutral_and_counted(self):
        row = beneish(panel(cogs=[60.0, np.nan])).iloc[0]
        self.assertEqual(row["GMI"], 1.0)
        self.assertIn("GMI", row["missing"].split(","))


if __name__ == "__main__":
    unittest.main()
