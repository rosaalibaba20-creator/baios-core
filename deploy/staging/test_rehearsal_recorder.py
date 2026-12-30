import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from rehearsal_recorder import (
    STEP_IDS,
    load_session,
    main,
    record_signoff,
    record_step,
    render_fa,
    save_session,
    start_session,
    summarize,
)

NOW = "2026-12-22T09:00:00+03:30"


def make_session():
    return start_session(
        "فروشندهٔ ساختگی", "مالک ساختگی", "مشاهده‌گر ساختگی",
        session_id="HMD-TEST-001", environment="sandbox ساختگی", commit="abc1234", moment=NOW,
    )


def record_all(session, result="pass", skip=()):
    for step_id in STEP_IDS:
        if step_id in skip:
            continue
        record_step(session, step_id, result, f"مشاهدهٔ ساختگی {step_id}",
                    evidence_id=f"req-synthetic-{step_id}", moment=NOW)
    return session


class RehearsalRecorderTest(unittest.TestCase):
    def test_duplicate_signoff_requires_explicit_correction_and_keeps_history(self):
        session = record_all(make_session())
        for role in ("seller", "owner"):
            record_signoff(session, role, "initial-" + role, moment=NOW)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "session.json"
            save_session(session, path)
            original = path.read_bytes()
            original_seller = session["signoffs"]["seller"].copy()
            args = ["signoff", str(path), "owner", "--statement", "corrected"]
            self.assertEqual(main(args), 2)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(main(args + ["--replace"]), 0)
            session = load_session(path)
        self.assertEqual(session["signoffs"]["seller"], original_seller)
        self.assertEqual(session["signoffs"]["owner"]["statement"], "corrected")
        self.assertNotIn("initial-owner", render_fa(session))
        record_signoff(session, "owner", "latest", replace=True)
        record_step(session, "HMD-18", "blocked", "repeat drill", replace=True)
        report = summarize(session)
        self.assertEqual(report["signoffs"], {})
        self.assertEqual([item["signoffs"]["owner"]["statement"]
                          for item in report["signoff_history"]],
                         ["initial-owner", "corrected", "latest"])
        self.assertIn("مالک", render_fa(session))

    def test_invalid_signoff_correction_preserves_session(self):
        session = make_session()
        record_signoff(session, "seller", "original", moment=NOW)
        before = json.dumps(session)
        with self.assertRaises(ValueError):
            record_signoff(session, "seller", "  ", replace=True)
        self.assertEqual(json.dumps(session), before)
        record_signoff(session, "seller", "corrected", replace=True)
        session["signoff_history"][0]["changed_role"] = "owner"
        with self.assertRaises(ValueError):
            summarize(session)

    def test_correcting_evidence_archives_both_statements_before_resigning(self):
        session = record_all(make_session())
        for role in ("owner", "seller"):
            record_signoff(session, role, "old-" + role, moment=NOW)
        record_step(session, "HMD-17", "fail", "different report", replace=True, moment=NOW)
        summary = summarize(session)
        self.assertEqual(summary["signoffs_present"], [])
        self.assertEqual(summary["failed_steps"], ["HMD-17"])
        self.assertNotIn("old-owner", render_fa(session))
        self.assertIn("HMD-17", render_fa(session).split("## تأیید انسانی")[1])
        record_signoff(session, "owner", "new statement", moment=NOW)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "session.json"
            save_session(session, path)
            summary = summarize(load_session(path))
        self.assertEqual(summary["signoffs_present"], ["owner"])
        self.assertEqual(summary["signoffs_missing"], ["seller"])
        prior, = summary["signoff_history"]
        self.assertEqual(prior["signoffs"]["owner"]["statement"], "old-owner")
        self.assertEqual(prior["steps"]["HMD-17"]["evidence_id"], "req-synthetic-HMD-17")
        self.assertEqual(summary["verdict"], "not_issued")

    def test_invalid_edit_preserves_statements_but_new_step_needs_review(self):
        session = record_all(make_session(), skip=("HMD-18",))
        record_signoff(session, "owner", "previous", moment=NOW)
        before = json.dumps(session)
        with self.assertRaises(ValueError):
            record_step(session, "HMD-18", "pass", "missing evidence")
        self.assertEqual(json.dumps(session), before)
        record_step(session, "HMD-18", "pass", "observed", "req-18", moment=NOW)
        self.assertEqual(summarize(session)["signoffs_present"], [])

    def test_malformed_statement_never_counts_as_present(self):
        for entry in (None, {}, {"name": "other", "statement": "ok", "recorded_at": NOW},
                      {"name": "مالک ساختگی", "statement": " ", "recorded_at": NOW}):
            session = make_session()
            session["signoffs"]["owner"] = entry
            with self.assertRaises(ValueError):
                summarize(session)

    def test_report_cannot_replace_session_through_alias(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "session.json"
            save_session(make_session(), path)
            alias = path.with_suffix(".md")
            alias.symlink_to(path)
            original = path.read_bytes()
            for dest in (path, alias):
                self.assertEqual(main(["report", str(path), "--out", str(dest)]), 2)
                self.assertEqual(path.read_bytes(), original)

    def test_eighteen_steps_in_order(self):
        self.assertEqual(len(STEP_IDS), 18)
        self.assertEqual(STEP_IDS[0], "HMD-01")
        self.assertEqual(STEP_IDS[-1], "HMD-18")

    def test_incomplete_session_is_not_complete_and_names_open_steps(self):
        session = record_all(make_session(), skip=("HMD-17", "HMD-18"))
        summary = summarize(session)
        self.assertFalse(summary["session_complete"])
        self.assertEqual(summary["open_steps"], ["HMD-17", "HMD-18"])
        report = render_fa(session)
        self.assertIn("تمرین کامل نشده است", report)
        self.assertIn("HMD-17", report)

    def test_blocked_step_keeps_session_incomplete(self):
        session = record_all(make_session(), skip=("HMD-15",))
        record_step(session, "HMD-15", "blocked", "دفتر بودجه در دسترس نبود", moment=NOW)
        summary = summarize(session)
        self.assertFalse(summary["session_complete"])
        self.assertEqual(summary["blocked_steps"], ["HMD-15"])
        self.assertEqual(summary["open_steps"], [])
        self.assertIn("مراحل مسدود: HMD-15", render_fa(session))

    def test_all_recorded_with_a_failure_is_complete_but_not_a_pass(self):
        session = record_all(make_session(), skip=("HMD-09",))
        record_step(session, "HMD-09", "fail", "تاریخچه پس از لغو دیده شد",
                    evidence_id="req-synthetic-HMD-09", moment=NOW)
        summary = summarize(session)
        self.assertTrue(summary["session_complete"])
        self.assertEqual(summary["failed_steps"], ["HMD-09"])
        self.assertEqual(summary["verdict"], "not_issued")
        self.assertNotIn('"verdict": "pass"', json.dumps(summary))

    def test_even_all_pass_never_issues_a_verdict(self):
        summary = summarize(record_all(make_session()))
        self.assertTrue(summary["session_complete"])
        self.assertEqual(len(summary["passed_steps"]), 18)
        self.assertEqual(summary["verdict"], "not_issued")
        self.assertIn("حکم PASS صادر نمی‌کند", render_fa(record_all(make_session())))

    def test_invalid_result_and_unknown_step_are_rejected(self):
        session = make_session()
        with self.assertRaises(ValueError):
            record_step(session, "HMD-01", "ok", "مشاهده", evidence_id="x", moment=NOW)
        with self.assertRaises(ValueError):
            record_step(session, "HMD-99", "pass", "مشاهده", evidence_id="x", moment=NOW)
        self.assertEqual(session["steps"], {})

    def test_pass_without_evidence_is_rejected(self):
        with self.assertRaises(ValueError):
            record_step(make_session(), "HMD-01", "pass", "مشاهدهٔ بدون شاهد", moment=NOW)

    def test_duplicate_step_needs_explicit_replace(self):
        session = make_session()
        record_step(session, "HMD-01", "fail", "بار اول", evidence_id="req-1", moment=NOW)
        with self.assertRaises(ValueError):
            record_step(session, "HMD-01", "pass", "بار دوم", evidence_id="req-2", moment=NOW)
        record_step(session, "HMD-01", "pass", "اصلاح مشاهده‌گر", evidence_id="req-2",
                    replace=True, moment=NOW)
        self.assertEqual(session["steps"]["HMD-01"]["result"], "pass")

    def test_json_report_is_valid_and_round_trips_through_file(self):
        session = record_all(make_session(), skip=("HMD-18",))
        record_signoff(session, "seller", "متن رضایت و ثبت مراجعه را تأیید می‌کنم", moment=NOW)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "session.json"
            save_session(session, path)
            loaded = load_session(path)
        summary = json.loads(json.dumps(summarize(loaded), ensure_ascii=False))
        self.assertEqual(summary["session_id"], "HMD-TEST-001")
        self.assertEqual(summary["roles"]["observer"], "مشاهده‌گر ساختگی")
        self.assertEqual(summary["signoffs_present"], ["seller"])
        self.assertEqual(summary["signoffs_missing"], ["owner"])
        self.assertEqual(summary["verdict"], "not_issued")

    def test_tampered_session_file_is_rejected(self):
        session = record_all(make_session(), skip=STEP_IDS[1:])
        session["steps"]["HMD-01"]["result"] = "approved"
        with TemporaryDirectory() as directory:
            path = Path(directory) / "session.json"
            path.write_text(json.dumps(session, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_session(path)

    def test_cli_end_to_end_with_synthetic_data(self):
        with TemporaryDirectory() as directory:
            path = str(Path(directory) / "session.json")
            self.assertEqual(main(["start", path, "--seller", "فروشندهٔ ساختگی",
                                   "--owner", "مالک ساختگی", "--observer", "مشاهده‌گر ساختگی"]), 0)
            self.assertEqual(main(["record", path, "HMD-01", "pass",
                                   "--observation", "فروشگاه مصنوعی ساخته شد",
                                   "--evidence-id", "tenant-synthetic-1"]), 0)
            # Invalid result is refused at the CLI too, and nothing is recorded.
            self.assertEqual(main(["record", path, "HMD-02", "approved",
                                   "--observation", "x", "--evidence-id", "y"]), 2)
            self.assertNotIn("HMD-02", load_session(path)["steps"])
            out = Path(directory) / "report.json"
            self.assertEqual(main(["report", path, "--format", "json", "--out", str(out)]), 0)
            summary = json.loads(out.read_text(encoding="utf-8"))
            self.assertFalse(summary["session_complete"])
            self.assertEqual(len(summary["open_steps"]), 17)


if __name__ == "__main__":
    unittest.main()
