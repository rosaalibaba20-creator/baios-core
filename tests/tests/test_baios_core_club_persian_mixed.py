"""Synthetic Customer Club cases verified by the BAIOS scheduled engine."""
import unittest

from domains.customer_club.membership import normalize_mobile


CASES = (
    ('۰9000000001', '+989000000001'),
    ('+۹۸9000000001', '+989000000001'),
    ('090۰۰۰۰۰۰۰۱', '+989000000001'),
    ('++98900۰۰۰۰۰06', None),
    ('+9890000000۰05', None),
    ('+9890000000۰۲', '+989000000002'),
    ('+9890000000۰۴', '+989000000004'),
    ('+98900۰۰۰۰۰', None),
    ('+98900۰۰۰۰۰02', '+989000000002'),
    ('+98900۰۰۰۰۰04', '+989000000004'),
    ('+98900۰۰۰۰۰123', None),
    ('+98900۰۰۰۰۰۰۰06', None),
    ('090000000۰', None),
    ('090000000۰۱', '+989000000001'),
    ('090000000۰۳', '+989000000003'),
    ('0900۰۰۰۰۰01', '+989000000001'),
    ('0900۰۰۰۰۰03', '+989000000003'),
    ('0900۰۰۰۰۰90', '+989000000090'),
    ('0900۰۰۰۰۰۰۰05', None),
    ('98900۰۰۰۰۰07', None),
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
