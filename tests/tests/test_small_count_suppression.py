"""Regression tests: small-count suppression at the AI Gateway boundary.

Synthetic in-memory data only. Exact aggregate counts of 1..4 returning
members must never enter the gateway context (the surface that can reach
an external provider), while zero and counts >= 5 stay exact and the
owner-facing recommendation itself keeps exact counts.
"""

from datetime import date
from types import SimpleNamespace
from uuid import uuid4

import pytest

from application.use_cases.customer_club import CustomerClub
from application.use_cases.recommend_club_follow_up import (
    SUPPRESSED_SMALL_COUNT,
    recommend_club_follow_up,
    recommend_club_follow_up_via_gateway,
    suppress_small_count,
)
from domains.customer_club.report import ClubReport

_FROM = date(2026, 12, 1)
_TO = date(2026, 12, 7)


class _ReportRepository:
    def __init__(self, reports):
        self._reports = list(reports)

    def report(self, starts_at, ends_at):
        return self._reports.pop(0)


def _club(current_returning, previous_returning):
    repository = _ReportRepository(
        [
            ClubReport(0, 3, 3, current_returning),
            ClubReport(0, 3, 3, previous_returning),
        ]
    )
    return CustomerClub(
        repository,
        SimpleNamespace(run=lambda operation: operation()),
        SimpleNamespace(save=lambda *args, **kwargs: None),
    )


class _CapturingGateway:
    def __init__(self):
        self.requests = []

    def execute(self, request):
        self.requests.append(request)
        return request


def _gateway_context(current_returning, previous_returning):
    gateway = _CapturingGateway()
    recommend_club_follow_up_via_gateway(
        _club(current_returning, previous_returning),
        _FROM,
        _TO,
        gateway=gateway,
        request_id=uuid4(),
        actor_id="owner-1",
    )
    assert len(gateway.requests) == 1
    return gateway.requests[0].context


def test_suppress_small_count_boundaries():
    assert suppress_small_count(0) == 0
    assert suppress_small_count(1) == SUPPRESSED_SMALL_COUNT
    assert suppress_small_count(4) == SUPPRESSED_SMALL_COUNT
    assert suppress_small_count(5) == 5
    assert suppress_small_count(120) == 120


@pytest.mark.parametrize("invalid", [-1, True, 2.5, "3", None])
def test_suppress_small_count_rejects_invalid(invalid):
    with pytest.raises(ValueError):
        suppress_small_count(invalid)


def test_gateway_context_suppresses_small_counts_only():
    context = _gateway_context(2, 5)
    assert context["returning_members"] == SUPPRESSED_SMALL_COUNT
    assert context["previous_returning_members"] == 5
    assert context["reason"] == "fewer_returning_members"

    context = _gateway_context(0, 7)
    assert context["returning_members"] == 0
    assert context["previous_returning_members"] == 7

    context = _gateway_context(4, 4)
    assert context["returning_members"] == SUPPRESSED_SMALL_COUNT
    assert context["previous_returning_members"] == SUPPRESSED_SMALL_COUNT


def test_owner_facing_recommendation_keeps_exact_counts():
    recommendation = recommend_club_follow_up(_club(2, 5), _FROM, _TO)
    assert recommendation.returning_members == 2
    assert recommendation.previous_returning_members == 5
    assert recommendation.reason == "fewer_returning_members"
