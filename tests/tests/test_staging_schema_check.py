"""Guardrail test ensuring staging startup checks match tenant club schema."""

from pathlib import Path

_START_PY = Path(__file__).resolve().parents[2] / "deploy" / "staging" / "start.py"
_PROBE_PY = Path(__file__).resolve().parents[2] / "deploy" / "staging" / "probe.py"

_REQUIRED_TENANT_TABLES = (
    "baios_tenant_club_consent",
    "baios_tenant_club_deletion_requests",
    "baios_tenant_club_members",
    "baios_tenant_club_activities",
    "baios_tenant_outbox",
    "baios_tenant_audit",
    "baios_tenant_resources",
)


def test_staging_start_checks_all_scoped_club_tables():
    source = _START_PY.read_text(encoding="utf-8")
    assert "upgrade_tenant_club_schema" in source
    for table in _REQUIRED_TENANT_TABLES:
        assert f"to_regclass('public.{table}')" in source, f"Missing check for {table}"


def test_staging_probe_checks_ai_provenance_and_seller_boundary():
    source = _PROBE_PY.read_text(encoding="utf-8")
    assert "/recommendation?from_date=" in source
    assert "x-ai-source" in source
    assert "rule_based" in source
    assert "x-ai-fallback-reason" in source
    assert "live_model_disabled" in source
    assert "request(seller, recommendation)[0] == 403" in source
