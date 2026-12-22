import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier, Event
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from application.commands.create_contract import CreateContractCommand
from application.use_cases.recommend_club_follow_up import recommend_club_follow_up_via_gateway
from application.use_cases.recommend_contract_follow_up import assess_contract_follow_up_via_gateway
from bootstrap.container import Container
from core.ai_gateway import (
    A1EvaluationCase,
    AIGateway,
    AIGatewayPolicy,
    AIModelSuggestion,
    AIRequest,
    default_a1_synthetic_cases,
    evaluate_a1_gateway,
    sanitize_ai_context,
)
from domains.contracts.entities.contract import Contract
from domains.customer_club.activity import Activity
from domains.customer_club.membership import Member
from domains.insurance.policy import Policy
from presentation.http_api import create_app


class _FakeProvider:
    def __init__(self, handler):
        self.handler = handler
        self.calls = []

    def suggest(self, task, context, *, timeout_seconds):
        self.calls.append((task, dict(context), timeout_seconds))
        return self.handler(task, context, timeout_seconds)


def test_policy_rejects_invalid_bounds():
    with pytest.raises(ValueError, match="max_calls_per_window"):
        AIGatewayPolicy(max_calls_per_window=-1)
    with pytest.raises(ValueError, match="window_seconds"):
        AIGatewayPolicy(window_seconds=0)
    with pytest.raises(ValueError, match="max_context_chars"):
        AIGatewayPolicy(max_context_chars=0)
    with pytest.raises(ValueError, match="max_output_chars"):
        AIGatewayPolicy(max_output_chars=0)
    with pytest.raises(ValueError, match="timeout_seconds"):
        AIGatewayPolicy(timeout_seconds=0)
    with pytest.raises(ValueError, match="timeout_seconds"):
        AIGatewayPolicy(timeout_seconds=float("nan"))
    with pytest.raises(ValueError, match="timeout_seconds"):
        AIGatewayPolicy(timeout_seconds=float("inf"))
    with pytest.raises(ValueError, match="timeout_seconds"):
        AIGatewayPolicy(timeout_seconds=True)
    with pytest.raises(ValueError, match="max_calls_per_window"):
        AIGatewayPolicy(max_calls_per_window=True)
    with pytest.raises(ValueError, match="allowed_tasks"):
        AIGatewayPolicy(allowed_tasks=frozenset({""}))


def test_sanitizer_redacts_pii_and_secrets_and_enforces_size():
    payload = {
        "mobile": "09123456789",
        "member_mobile": "opaque-value",
        "customer_phone": "opaque-phone",
        "user_email": "masked-email",
        "member_national_id": "1234567890",
        "authorization_header": "opaque-auth",
        "api_key": "sk-secret1234567890",
        "09123456780": "key-with-mobile",
        "bad\x00key": "nul-key",
        "telemetry": "safe-metric",
        "nested": {
            "note": "Contact +۹۸۹۱۲۳۴۵۶۷۸۹ or 00989120001122 or 0912-345-6789 or user@example.com with Bearer tok_abc123",
            "null_text": "hello\x00world",
        },
        "returning_members": 3,
    }
    sanitized, redacted = sanitize_ai_context(payload, max_chars=2000)
    assert redacted >= 12
    serialized = json.dumps(sanitized, ensure_ascii=False)
    for forbidden in (
        "09123456789",
        "09123456780",
        "9123456789",
        "9120001122",
        "0912-345-6789",
        "opaque-value",
        "opaque-phone",
        "masked-email",
        "1234567890",
        "opaque-auth",
        "sk-secret",
        "user@example.com",
        "tok_abc123",
        "\x00",
    ):
        assert forbidden not in serialized
    assert sanitized["returning_members"] == 3
    assert sanitized["telemetry"] == "safe-metric"
    assert sanitized["nested"]["null_text"] == "helloworld"

    with pytest.raises(ValueError, match="maximum allowed size"):
        sanitize_ai_context({"note": "x" * 100}, max_chars=50)


def test_sanitizer_redacts_database_uris():
    from core.ai_gateway.sanitizer import contains_sensitive_content

    pg_uri = "postgresql://user:s3cr3t@db.internal:5432/baios_prod"
    short_uri = "postgres://app:pw@localhost/testdb"
    sanitized, redacted = sanitize_ai_context(
        {"note": f"retry {pg_uri} and {short_uri}", "ok": "safe"},
        max_chars=2000,
    )
    assert redacted == 2
    assert pg_uri not in sanitized["note"]
    assert short_uri not in sanitized["note"]
    assert "s3cr3t" not in sanitized["note"]
    assert "db.internal" not in sanitized["note"]
    assert sanitized["ok"] == "safe"
    assert contains_sensitive_content(pg_uri) is True
    assert contains_sensitive_content(short_uri.upper()) is True
    assert contains_sensitive_content("ordinary summary text") is False


def test_gateway_defaults_fail_closed_and_requires_task_and_actor():
    provider = _FakeProvider(lambda *_args: AIModelSuggestion("unused", "fake-model", "synthetic"))
    gateway = AIGateway(provider=provider)

    with pytest.raises(PermissionError, match="not permitted"):
        gateway.execute(
            AIRequest(
                task="arbitrary_shell",
                request_id=uuid4(),
                actor_id="owner-1",
                context={},
                fallback=lambda: "never",
            )
        )

    with pytest.raises(PermissionError, match="authenticated actor"):
        gateway.execute(
            AIRequest(
                task="club_follow_up",
                request_id=uuid4(),
                actor_id="   ",
                context={},
                fallback=lambda: "never",
            )
        )

    result = gateway.execute(
        AIRequest(
            task="club_follow_up",
            request_id=uuid4(),
            actor_id="owner-1",
            context={"returning_members": 2},
            fallback=lambda: {"reason": "fewer_returning_members"},
            deterministic_explanation="fewer_returning_members",
        )
    )
    assert provider.calls == []
    assert result.source == "rule_based"
    assert result.fallback_reason == "live_model_disabled"
    assert result.model_id is None
    assert result.value == {"reason": "fewer_returning_members"}
    assert result.explanation == "fewer_returning_members"
    assert len(gateway.recent_audit_events()) == 1


def test_gateway_provider_sanitization_budget_window_and_fallbacks():
    now = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
    recorded_sinks = []
    provider = _FakeProvider(
        lambda _task, _ctx, _timeout: AIModelSuggestion(
            summary="  Returning members declined compared with the prior window.  ",
            model_id="synthetic-a1",
            provider="local-stub",
        )
    )
    policy = AIGatewayPolicy(
        live_model_enabled=True,
        max_calls_per_window=2,
        window_seconds=60,
        max_context_chars=300,
        max_output_chars=120,
        timeout_seconds=1.5,
    )
    gateway = AIGateway(
        policy,
        provider,
        clock=lambda: now,
        audit_sink=recorded_sinks.append,
        max_audit_records=3,
    )

    first = gateway.execute(
        AIRequest(
            task="club_follow_up",
            request_id=uuid4(),
            actor_id="owner-1",
            context={"mobile": "+989120001122", "returning_members": 1},
            fallback=lambda: {"reason": "fewer_returning_members"},
        )
    )
    assert first.source == "model_assisted"
    assert first.fallback_reason is None
    assert first.model_id == "synthetic-a1"
    assert first.audit_event.redacted_count == 1
    assert provider.calls[0][1]["mobile"] == "[REDACTED]"

    second = gateway.execute(
        AIRequest(
            task="contract_follow_up",
            request_id=uuid4(),
            actor_id="reader-1",
            context={"days_until_end": 10},
            fallback=lambda: {"reason": "within_renewal_window"},
        )
    )
    assert second.source == "model_assisted"

    # Third call inside 60s window hits budget and falls back cleanly.
    third = gateway.execute(
        AIRequest(
            task="contract_follow_up",
            request_id=uuid4(),
            actor_id="reader-1",
            context={"days_until_end": 10},
            fallback=lambda: {"reason": "within_renewal_window"},
        )
    )
    assert third.source == "rule_based"
    assert third.fallback_reason == "budget_exhausted"
    assert third.value == {"reason": "within_renewal_window"}

    # Advance clock past window_seconds -> budget resets.
    now = now + timedelta(seconds=61)
    fourth = gateway.execute(
        AIRequest(
            task="contract_follow_up",
            request_id=uuid4(),
            actor_id="reader-1",
            context={"days_until_end": 10},
            fallback=lambda: {"reason": "within_renewal_window"},
        )
    )
    assert fourth.source == "model_assisted"
    assert len(gateway.recent_audit_events()) == 3
    assert len(recorded_sinks) == 4


@pytest.mark.parametrize(
    ("handler", "expected_reason"),
    [
        (lambda *_a: (_ for _ in ()).throw(TimeoutError("slow")), "provider_timeout"),
        (lambda *_a: (_ for _ in ()).throw(RuntimeError("boom")), "provider_error"),
        (lambda *_a: "not-a-suggestion", "invalid_model_output"),
        (lambda *_a: AIModelSuggestion("   ", "m1", "p1"), "invalid_model_output"),
        (lambda *_a: AIModelSuggestion("x" * 200, "m1", "p1"), "model_output_too_long"),
        (lambda *_a: AIModelSuggestion("Call 09123456789 now", "m1", "p1"), "unsafe_model_output"),
    ],
)
def test_gateway_fails_closed_on_provider_failures_and_unsafe_outputs(handler, expected_reason):
    gateway = AIGateway(
        AIGatewayPolicy(live_model_enabled=True, max_output_chars=80),
        _FakeProvider(handler),
    )
    result = gateway.execute(
        AIRequest(
            task="club_follow_up",
            request_id=uuid4(),
            actor_id="owner-1",
            context={"returning_members": 0},
            fallback=lambda: {"reason": "insufficient_activity"},
        )
    )
    assert result.source == "rule_based"
    assert result.fallback_reason == expected_reason
    assert result.value == {"reason": "insufficient_activity"}


def test_a1_evaluation_harness_reports_golden_and_failed_cases():
    gateway = AIGateway()
    report = evaluate_a1_gateway(gateway, default_a1_synthetic_cases())
    assert report.total == 4
    assert report.passed == 4
    assert report.failed == 0
    assert report.pass_rate == 100.0

    failing_case = A1EvaluationCase(
        name="mismatch",
        task="club_follow_up",
        context={},
        fallback=lambda: {"reason": "insufficient_activity"},
        expected_reason="fewer_returning_members",
    )
    partial = evaluate_a1_gateway(gateway, [default_a1_synthetic_cases()[0], failing_case])
    assert (partial.total, partial.passed, partial.failed, partial.pass_rate) == (2, 1, 1, 50.0)


def test_use_cases_and_http_api_route_through_ai_gateway_preserving_json(monkeypatch):
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps([
        {"id": "reader-1", "kind": "user", "role": "reader", "token": "read-tok"},
        {"id": "writer-1", "kind": "user", "role": "writer", "token": "write-tok"},
        {"id": "owner-1", "kind": "user", "role": "owner", "token": "owner-tok"},
    ]))
    provider = _FakeProvider(
        lambda *_a: AIModelSuggestion("Synthetic A1 explanation.", "stub-a1", "stub")
    )
    gateway = AIGateway(AIGatewayPolicy(live_model_enabled=True), provider)
    container = Container(backend="memory", ai_gateway=gateway)
    today = datetime.now(UTC).date()
    container.create_contract_handler.handle(
        CreateContractCommand(
            contract_id="C-GW-1",
            customer_id="CU-1",
            title="Gateway Contract",
            start_date=(today - timedelta(days=2)).isoformat(),
            end_date=(today + timedelta(days=5)).isoformat(),
            request_id=uuid4(),
        )
    )
    member = Member(uuid4(), "+989000000777", None, datetime.fromisoformat("2026-11-18T08:00:00+00:00"))

    def seed_club():
        container.customer_club.repository.insert_member(member)
        container.customer_club.repository.insert_activity(
            Activity(uuid4(), member.member_id, "visit", datetime.fromisoformat("2026-11-20T10:00:00+00:00"))
        )

    container.unit_of_work.run(seed_club)

    with TestClient(create_app(container)) as client:
        contract_resp = client.get(
            "/v1/contracts/recommendations",
            params={"contract_id": "C-GW-1"},
            headers={"Authorization": "Bearer read-tok"},
        )
        club_resp = client.get(
            "/v1/customer-club/recommendation",
            params={"from_date": "2026-11-20", "to_date": "2026-11-20"},
            headers={"Authorization": "Bearer owner-tok"},
        )

    assert contract_resp.status_code == 200
    assert set(contract_resp.json()) == {"as_of", "recommendation", "reason", "days_until_end"}
    assert contract_resp.headers["X-AI-Source"] == "model_assisted"
    assert "X-AI-Fallback-Reason" not in contract_resp.headers

    assert club_resp.status_code == 200
    assert club_resp.json()["reason"] == "insufficient_activity"
    assert club_resp.headers["X-AI-Source"] == "model_assisted"

    events = gateway.recent_audit_events()
    assert len(events) == 2
    assert events[0].request_id == UUID(contract_resp.headers["X-Request-ID"])
    assert events[1].request_id == UUID(club_resp.headers["X-Request-ID"])
    # Ensure no member mobile number ever enters the provider context.
    for _task, ctx, _timeout in provider.calls:
        assert "+989000000777" not in json.dumps(ctx)


def test_direct_via_gateway_wrappers_work_with_default_container():
    container = Container(backend="memory")
    contract = Contract("Title", "2026-11-01", "2026-11-20", "CU-1")
    contract_res = assess_contract_follow_up_via_gateway(
        contract,
        as_of=datetime(2026, 11, 10, tzinfo=UTC).date(),
        gateway=container.get_ai_gateway(),
        request_id=uuid4(),
        actor_id="reader-1",
    )
    assert contract_res.source == "rule_based"
    assert contract_res.fallback_reason == "live_model_disabled"
    assert contract_res.value.recommendation == "review_renewal"

    club_res = recommend_club_follow_up_via_gateway(
        container.customer_club,
        datetime(2026, 11, 20, tzinfo=UTC).date(),
        datetime(2026, 11, 20, tzinfo=UTC).date(),
        gateway=container.get_ai_gateway(),
        request_id=uuid4(),
        actor_id="owner-1",
    )
    assert club_res.source == "rule_based"
    assert club_res.value.reason == "insufficient_activity"


def test_circuit_breaker_opens_on_repeated_failures_and_recovers_after_cooldown():
    now = datetime(2026, 12, 7, 1, 0, tzinfo=UTC)
    should_fail = True

    def handler(*_args):
        if should_fail:
            raise TimeoutError("provider unreachable")
        return AIModelSuggestion("Recovered explanation.", "stub-a1", "stub")

    provider = _FakeProvider(handler)
    gateway = AIGateway(
        AIGatewayPolicy(
            live_model_enabled=True,
            circuit_failure_threshold=2,
            circuit_cooldown_seconds=30,
            max_calls_per_window=10,
        ),
        provider,
        clock=lambda: now,
    )

    def call():
        return gateway.execute(
            AIRequest(
                task="club_follow_up",
                request_id=uuid4(),
                actor_id="owner-1",
                context={"returning_members": 1},
                fallback=lambda: {"reason": "fewer_returning_members"},
            )
        )

    assert call().fallback_reason == "provider_timeout"
    assert gateway.metrics().circuit_state == "closed"
    assert call().fallback_reason == "provider_timeout"
    assert gateway.metrics().circuit_state == "open"

    # While circuit is open, provider must not be called.
    calls_before = len(provider.calls)
    opened = call()
    assert opened.fallback_reason == "circuit_open"
    assert len(provider.calls) == calls_before

    # Advance past cooldown -> half_open probe succeeds and closes circuit.
    now = now + timedelta(seconds=31)
    assert gateway.metrics().circuit_state == "half_open"
    should_fail = False
    recovered = call()
    assert recovered.source == "model_assisted"
    assert recovered.fallback_reason is None
    metrics = gateway.metrics()
    assert metrics.circuit_state == "closed"
    assert metrics.consecutive_failures == 0
    assert metrics.total_requests == 4
    assert metrics.model_assisted_count == 1
    assert metrics.rule_based_count == 3
    assert metrics.fallback_reasons == {"circuit_open": 1, "provider_timeout": 2}


def test_http_ai_gateway_metrics_and_insurance_renewals_routing(monkeypatch):
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps([
        {"id": "reader-1", "kind": "user", "role": "reader", "token": "read-tok"},
        {"id": "writer-1", "kind": "user", "role": "writer", "token": "write-tok"},
        {"id": "owner-1", "kind": "user", "role": "owner", "token": "owner-tok"},
    ]))
    container = Container(backend="memory")
    with TestClient(create_app(container)) as client:
        assert client.get("/v1/ai-gateway/metrics").status_code == 401
        assert client.get("/v1/ai-gateway/metrics", headers={"Authorization": "Bearer read-tok"}).status_code == 403
        assert client.get("/v1/ai-gateway/metrics", headers={"Authorization": "Bearer write-tok"}).status_code == 403

        renewals = client.get("/v1/insurance/renewals", headers={"Authorization": "Bearer read-tok"})
        assert renewals.status_code == 200
        assert renewals.headers["X-AI-Source"] == "rule_based"
        assert renewals.headers["X-AI-Fallback-Reason"] == "live_model_disabled"

        metrics_resp = client.get("/v1/ai-gateway/metrics", headers={"Authorization": "Bearer owner-tok"})
        assert metrics_resp.status_code == 200
        assert metrics_resp.headers["Cache-Control"] == "no-store"
        body = metrics_resp.json()
        assert body == {
            "live_model_enabled": False,
            "total_requests": 1,
            "model_assisted_count": 0,
            "rule_based_count": 1,
            "total_redactions": 0,
            "circuit_state": "closed",
            "consecutive_failures": 0,
            "fallback_reasons": {"live_model_disabled": 1},
        }
        audit = container.repository_provider.access_audit_repository.get_by_request_id(
            UUID(metrics_resp.headers["X-Request-ID"])
        )
        assert (audit.action, audit.decision, audit.http_status) == ("ai_gateway_metrics", "allowed", 200)


def test_ai_gateway_cli_evaluate_and_status(capsys):
    from bootstrap.ai_gateway_cli import main as ai_gateway_cli

    assert ai_gateway_cli(["evaluate"]) == 0
    eval_out = json.loads(capsys.readouterr().out)
    assert eval_out["total"] == 4
    assert eval_out["passed"] == 4
    assert eval_out["failed"] == 0
    assert eval_out["pass_rate"] == 100.0

    assert ai_gateway_cli(["status"]) == 0
    status_out = json.loads(capsys.readouterr().out)
    assert status_out["live_model_enabled"] is False
    assert status_out["circuit_state"] == "closed"


def test_gateway_handles_unconfigured_oversized_cyclic_zero_budget_and_failing_sink():
    unconfigured = AIGateway(AIGatewayPolicy(live_model_enabled=True), provider=None)
    res_unconf = unconfigured.execute(
        AIRequest("club_follow_up", uuid4(), "owner-1", {"returning_members": 0}, lambda: "ok")
    )
    assert res_unconf.fallback_reason == "provider_unconfigured"

    provider = _FakeProvider(lambda *_a: AIModelSuggestion("ok", "m1", "p1"))
    zero_budget = AIGateway(
        AIGatewayPolicy(live_model_enabled=True, max_calls_per_window=0, max_context_chars=40),
        provider,
        audit_sink=lambda _ev: (_ for _ in ()).throw(RuntimeError("sink down")),
    )
    res_zero = zero_budget.execute(
        AIRequest("club_follow_up", uuid4(), "owner-1", {"a": 1}, lambda: "zero")
    )
    assert res_zero.value == "zero"
    assert res_zero.fallback_reason == "budget_exhausted"

    res_large = zero_budget.execute(
        AIRequest("club_follow_up", uuid4(), "owner-1", {"note": "x" * 100}, lambda: "large")
    )
    assert res_large.value == "large"
    assert res_large.fallback_reason == "context_too_large"

    cyclic = {}
    cyclic["self"] = cyclic
    res_cyclic = zero_budget.execute(
        AIRequest("club_follow_up", uuid4(), "owner-1", cyclic, lambda: "cyclic")
    )
    assert res_cyclic.value == "cyclic"
    assert res_cyclic.fallback_reason == "invalid_context"
    assert provider.calls == []


def test_gateway_rejects_unsafe_model_metadata_and_half_open_probe_failure_and_storm():
    unsafe_meta = AIGateway(
        AIGatewayPolicy(live_model_enabled=True),
        _FakeProvider(lambda *_a: AIModelSuggestion("Safe summary", "m\x001", "p1")),
    )
    res_meta = unsafe_meta.execute(
        AIRequest("club_follow_up", uuid4(), "owner-1", {"k": 1}, lambda: "safe")
    )
    assert res_meta.source == "rule_based"
    assert res_meta.fallback_reason == "unsafe_model_output"

    now = datetime(2026, 12, 7, 2, 0, tzinfo=UTC)
    probe_entered = Event()
    release_probe = Event()
    fail_probe = True

    def concurrent_handler(*_args):
        probe_entered.set()
        release_probe.wait(timeout=5)
        if fail_probe:
            raise RuntimeError("still down")
        return AIModelSuggestion("Recovered", "m1", "p1")

    provider = _FakeProvider(concurrent_handler)
    gateway = AIGateway(
        AIGatewayPolicy(
            live_model_enabled=True,
            circuit_failure_threshold=1,
            circuit_cooldown_seconds=30,
            max_calls_per_window=10,
        ),
        provider,
        clock=lambda: now,
    )
    release_probe.set()
    assert (
        gateway.execute(AIRequest("club_follow_up", uuid4(), "o1", {}, lambda: "v")).fallback_reason
        == "provider_error"
    )
    assert gateway.metrics().circuit_state == "open"

    # Move past cooldown -> half_open; test concurrent storm allows only one probe.
    now = now + timedelta(seconds=31)
    probe_entered.clear()
    release_probe.clear()
    ready = Barrier(2)

    def run_first():
        ready.wait(timeout=5)
        return gateway.execute(AIRequest("club_follow_up", uuid4(), "o1", {}, lambda: "v"))

    def run_second():
        ready.wait(timeout=5)
        probe_entered.wait(timeout=5)
        res = gateway.execute(AIRequest("club_follow_up", uuid4(), "o1", {}, lambda: "v"))
        release_probe.set()
        return res

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(run_first)
        f2 = pool.submit(run_second)
        r1 = f1.result(timeout=5)
        r2 = f2.result(timeout=5)

    assert sorted([r1.fallback_reason, r2.fallback_reason]) == ["circuit_open", "provider_error"]
    assert len(provider.calls) == 2  # initial failure + single half_open probe only
    assert gateway.metrics().circuit_state == "open"  # half_open failure re-opened circuit


def test_insurance_renewals_live_gateway_omits_policy_identifiers(monkeypatch):
    monkeypatch.setenv("BAIOS_SANDBOX_IDENTITIES", json.dumps([
        {"id": "reader-1", "kind": "user", "role": "reader", "token": "read-tok"},
    ]))
    provider = _FakeProvider(lambda *_a: AIModelSuggestion("Aggregate renewal summary.", "m1", "p1"))
    gateway = AIGateway(AIGatewayPolicy(live_model_enabled=True), provider)
    container = Container(backend="memory", ai_gateway=gateway)
    today = datetime.now(UTC).date()
    container.insurance_renewals.register(Policy("POL-SECRET-99", today, today + timedelta(days=5)))

    with TestClient(create_app(container)) as client:
        resp = client.get("/v1/insurance/renewals", headers={"Authorization": "Bearer read-tok"})

    assert resp.status_code == 200
    assert resp.headers["X-AI-Source"] == "model_assisted"
    assert resp.json()["due_count"] == 1
    assert len(provider.calls) == 1
    serialized_ctx = json.dumps(provider.calls[0][1])
    assert "POL-SECRET-99" not in serialized_ctx
    assert "followed_up_by" not in serialized_ctx
