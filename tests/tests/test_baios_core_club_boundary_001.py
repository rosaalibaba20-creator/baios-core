"""Synthetic Customer Club cases verified by the BAIOS scheduled engine."""
import unittest

from domains.customer_club.membership import normalize_mobile


CASES = (
    ('\t۰۹۰۰۰۰۰۰۰۰۱\n', '+989000000001'),
    ('\xa0+989000000001 ', '+989000000001'),
    ('0900\t0000001', None),
    ('\t+98900\n00000000\xa0', None),
    ('\t+989000000000\n', '+989000000000'),
    ('\t09000000000 ', '+989000000000'),
    ('\n+989000000000\t', '+989000000000'),
    (' 0900 000 ', None),
    (' 09000000000 ', '+989000000000'),
    ('+98900\xa0000\xa00000', None),
    ('+98900\xa0123\xa04567', None),
    ('+98\xa0900\xa0000\xa00000', None),
    ('0900\t000\n0000', None),
    ('0900\t1234567', None),
    ('0900 000 0000', None),
    ('0900 123 4567', None),
    ('\xa0+989000000000\xa0', '+989000000000'),
    ('\xa0+98\xa0900\xa0000\xa00000\xa0', None),
)


class TestMobileNormalizationBoundary(unittest.TestCase):
    def test_mobile_contract(self):
        for raw, result in CASES:
            with self.subTest(raw=raw):
                if result is None:
                    with self.assertRaises(ValueError):
                        normalize_mobile(raw)
                else:
                    self.assertEqual(normalize_mobile(raw), result)
