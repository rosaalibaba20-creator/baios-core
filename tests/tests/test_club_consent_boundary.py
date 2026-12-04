"""Consent must be explicit before any repository or outbox operation."""
import unittest
from unittest.mock import Mock
from uuid import uuid4

from application.use_cases.customer_club import CustomerClub, MembershipConsentRequired


class ClubConsentBoundaryTests(unittest.TestCase):
    def test_non_boolean_truthy_and_missing_consent_have_no_side_effects(self):
        for consent in (None, False, 0, 1, "true", "yes", [], {}):
            with self.subTest(consent=consent):
                repository, uow, outbox = Mock(), Mock(), Mock()
                club = CustomerClub(repository, uow, outbox)
                with self.assertRaises(MembershipConsentRequired):
                    club.enroll("09000000001", None, consent=consent, request_id=uuid4())
                self.assertEqual(repository.mock_calls, [])
                self.assertEqual(uow.mock_calls, [])
                self.assertEqual(outbox.mock_calls, [])
