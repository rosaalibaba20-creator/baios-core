"""Synthetic Customer Club cases verified by the BAIOS scheduled engine."""
import unittest

from domains.customer_club.membership import normalize_mobile


CASES = (
    ('0900000000١', None),
    ('+98900000000１', None),
    ('09\u200b000000001', None),
    ('+۹۸۹۰\u200c۰۰۰۰۰۰۰۱', None),
    ('+98900٠٠٠٠٠٠٠٠', None),
    ('+98900\u200b00000', None),
    ('+98900\u200c000000', None),
    ('+98900０００００', None),
    ('+٩٨٩٠٠ ٠٠٠ ٠٠٠', None),
    ('+٩٨٩٠٠٠٠٠٠٠٠', None),
    ('+٩٨٩٠٠٠٠٠٠٠٠٠', None),
    ('+٩٨٩٠٠\u200c۰۰۰۰۰۰۰', None),
    ('+٩٨٩٠٠０۰٠０۰٠۰٠', None),
    ('+۹۸۹۰۰\u200c۰۰۰۰۰۰', None),
    ('+９８９００ ０００ ０００', None),
    ('+９８９００００００００', None),
    ('+９８９０００００００００', None),
    ('0900٠٠٠٠٠٠', None),
    ('0900\u200b000000', None),
    ('0900\u200c00000', None),
    ('٠٩٠٠ ٠٠٠ ٠٠٠', None),
    ('٠٩٠٠٠٠٠٠٠٠', None),
    ('٠٩٠٠٠٠٠٠٠٠٠', None),
    ('٠٩٠٠\u200b٠٠٠٠٠٠', None),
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
