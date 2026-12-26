"""Local preflight of the benchmark contract, including failure detection."""
import unittest
import pandas as pd
from fpa_probe import server, TYPES
from verify_probe import audit, COLUMNS


class ProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = server(pd.DataFrame({"FMT":list(reversed(TYPES))}))
        cls.rows = list(cls.data.itertuples(index=False, name=None))

    def test_contract(self):
        self.assertEqual(list(self.data.columns), COLUMNS)
        self.assertEqual(len(self.rows), 1376)
        worst, metrics = audit(reversed(self.rows))
        self.assertEqual(set(metrics),set(TYPES))
        self.assertLessEqual(max(worst.values()),0.5)

    def test_selection(self):
        with self.assertRaises(ValueError):
            server(pd.DataFrame({"FMT":["binary16"]*8}))

    def test_missing(self):
        with self.assertRaises(ValueError):
            audit(self.rows[:-1])

    def test_duplicate(self):
        with self.assertRaises(KeyError):
            audit([self.rows[0],*self.rows])

    def test_damage(self):
        for column, wrong in [(2,"-100"), (3,"0x0000"), (4,"-1")]:
            altered = list(self.rows[0])
            altered[column] = wrong
            with self.assertRaises((ValueError,ArithmeticError)):
                audit([altered,*self.rows[1:]])


if __name__ == "__main__":
    unittest.main()
