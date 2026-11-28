import json
import sys

import pytest

from bootstrap.insurance_baseline_cli import main


@pytest.mark.parametrize(
    ("baseline", "pilot", "rates"),
    [
        ((4, 1, 0), (2, 1), (25, 50, 25)),
        ((4, 3, 0), (2, 0), (75, 0, -75)),
        ((4, 1, 1), (2, 1), (None, 50, None)),
        ((0, 0, 0), (2, 1), (None, 50, None)),
        ((4, 1, 0), (0, 0), (25, None, None)),
    ],
)
def test_compares_aggregate_counts_when_both_rates_are_known(
    baseline, pilot, rates, monkeypatch, capsys,
):
    run_comparison(baseline, pilot, monkeypatch)
    result = json.loads(capsys.readouterr().out)
    assert result == dict(zip((
        "baseline_expired_count", "baseline_followed_up_on_time_count",
        "baseline_unknown_count", "pilot_expired_count", "pilot_followed_up_on_time_count",
        "baseline_followed_up_percentage", "pilot_followed_up_percentage",
        "difference_percentage_points",
    ), (*baseline, *pilot, *rates)))


@pytest.mark.parametrize(
    ("baseline", "pilot"),
    [((-1, 0, 0), (2, 1)), ((4, 5, 0), (2, 1)), ((4, 3, 2), (2, 1)),
     ((4, 3, -1), (2, 1)), ((4, 1, 0), (2, 3))],
)
def test_rejects_inconsistent_counts(baseline, pilot, monkeypatch, capsys):
    with pytest.raises(SystemExit) as invalid:
        run_comparison(baseline, pilot, monkeypatch)
    assert invalid.value.code == 2
    assert capsys.readouterr().out == ""


def run_comparison(baseline, pilot, monkeypatch):
    expired, on_time, unknown = baseline
    pilot_expired, pilot_on_time = pilot
    monkeypatch.setattr(sys, "argv", [
        "insurance_baseline_cli",
        "--baseline-expired", str(expired), "--baseline-on-time", str(on_time),
        "--baseline-unknown", str(unknown),
        "--pilot-expired", str(pilot_expired), "--pilot-on-time", str(pilot_on_time),
    ])
    main()


def test_rejects_abbreviated_option(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", [
        "insurance_baseline_cli", "--baseline-exp", "4",
        "--baseline-on-time", "1", "--baseline-unknown", "0",
        "--pilot-expired", "2", "--pilot-on-time", "1",
    ])
    with pytest.raises(SystemExit) as invalid:
        main()
    assert invalid.value.code == 2
    assert capsys.readouterr().out == ""
