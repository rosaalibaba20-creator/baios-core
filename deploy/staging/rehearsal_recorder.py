"""Record human-entered evidence for one continuous HMD rehearsal session.

This tool never runs the rehearsal and never issues a PASS verdict. A human
observer records, for each of the 18 HMD steps, a result they observed
(pass/fail/blocked), what they saw, and the request/evidence identifier.
The report only states whether every step was recorded and which steps are
still open, blocked, or failed. Synthetic data only: never enter a real
customer name, phone number, or any credential as evidence.
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo

SCHEMA = "baios.hmd-rehearsal-session/v1"
RESULTS = ("pass", "fail", "blocked")
ROLES = ("seller", "owner", "observer")
SIGNOFF_ROLES = ("seller", "owner")
TEHRAN = ZoneInfo("Asia/Tehran")

# Step titles and expected outcomes follow docs/L4_CUSTOMER_CLUB_REHEARSAL_FA.md
# as corrected by the current criteria in docs/L4_ACCEPTANCE_EVIDENCE_MATRIX.csv
# (notably HMD-08, HMD-09 and HMD-13). "evidence" says what identifier to record.
STEPS = (
    ("HMD-01", "ایجاد فروشگاه همدان", "Tenant مصنوعی با هویت فروشگاه مشخص ساخته شود", "شناسهٔ tenant/فروشگاه مصنوعی"),
    ("HMD-02", "ورود فروشنده", "ورود آزمایشی با کلید فروشنده پذیرفته شود", "زمان ورود و صفحهٔ مقصد؛ خود کلید هرگز ثبت نشود"),
    ("HMD-03", "ثبت مشتری جدید", "یک شناسهٔ عضو برگردد", "شناسهٔ عضو مصنوعی و X-Request-ID"),
    ("HMD-04", "ثبت رضایت", "بدون رضایت رد شود و با رضایت صریح پذیرفته شود", "شناسهٔ درخواست هر دو مسیر و نسخهٔ متن رضایت"),
    ("HMD-05", "جلوگیری از ثبت تکراری", "شمارهٔ نرمال‌شده همان عضو قبلی باشد", "شناسهٔ عضو در هر دو درخواست (باید برابر باشد)"),
    ("HMD-06", "جست‌وجوی مشتری", "هر قالب شماره به همان عضو برسد", "قالب‌های آزموده‌شده (فارسی، ASCII، ‎+98‎) و شناسهٔ عضو"),
    ("HMD-07", "ثبت مراجعه", "یک مراجعه ثبت شود و فقط یک بار اثر کند", "شناسهٔ فعالیت/درخواست و نتیجهٔ بازپخش همان درخواست"),
    ("HMD-08", "مشتری بازگشتی", "فقط عضو دارای فعالیت در روز پیشین تهران در همان فروشگاه بازگشتی شمرده شود؛ اولین خرید و مراجعه در یک روز بازگشتی نیست", "شمارندهٔ بازگشتی مشاهده‌شده در هر دو حالت"),
    ("HMD-09", "لغو رضایت", "فعالیت بعدی رد شود و مشخصات و تاریخچه پس از لغو نمایش داده نشوند", "پاسخ رد فعالیت و مشاهدهٔ عدم نمایش مشخصات و تاریخچه"),
    ("HMD-10", "کنترل نقش و جداسازی", "فروشنده به گزارش مالک نرسد و tenantها جدا بمانند", "کد وضعیت پاسخ فروشنده و شمارندهٔ tenant دوم"),
    ("HMD-11", "ورود مالک", "کلید آزمایشی مالک پذیرفته شود", "زمان ورود و صفحهٔ مقصد؛ خود کلید هرگز ثبت نشود"),
    ("HMD-12", "گزارش روزانه", "گزارش بر مبنای روز تهران باشد", "بازهٔ تاریخ گزارش مشاهده‌شده"),
    ("HMD-13", "صحت شاخص", "عضو جدید بدون سابقه با خرید و مراجعهٔ همان روز: عضو تازه ۱، خرید ۱، مراجعه ۱، بازگشتی ۰", "چهار مقدار مشاهده‌شده در گزارش"),
    ("HMD-14", "پیشنهاد دستیار", "پیشنهاد با دلیل و بدون مدل واقعی (fallback) داده شود", "دلیل پیشنهاد و منبع fallback مشاهده‌شده"),
    ("HMD-15", "محدودیت بودجه", "تلاش مازاد رد شود و توقف امن رخ دهد", "پاسخ رد و وضعیت دفتر بودجه؛ بدون کلید یا مبلغ واقعی"),
    ("HMD-16", "راه‌اندازی مجدد", "گزارش پس از بازشدن دوبارهٔ API همان دادهٔ ثابت باشد", "گزارش قبل و بعد و زمان راه‌اندازی مجدد"),
    ("HMD-17", "نسخه پشتیبان و بازیابی", "بازیابی در مقصد جدا انجام شود و گزارش با مبدأ برابر باشد", "زمان شروع بازیابی و آماده‌شدن API و برابری گزارش"),
    ("HMD-18", "رویداد و سوابق", "سه پیام عضویت، خرید و مراجعه با درخواست و ممیزی همان فروشگاه پیش و پس از بازیابی یکسان باشند", "سه X-Request-ID و شناسهٔ پیام متناظر در خروجی معتبر hmd18_trace.sql در مبدأ و مقصد، شاهد تحویل صف عمومی جداگانه است"),
)
STEP_IDS = tuple(step[0] for step in STEPS)
_STEP_BY_ID = {step[0]: step for step in STEPS}
_SESSION_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,63}$")


def _now(moment=None):
    if moment is not None:
        return moment
    return datetime.now(TEHRAN).isoformat(timespec="seconds")


def _require_text(value, label):
    text = str(value or "").strip()
    if not text:
        raise ValueError(f"{label} must not be empty.")
    return text


def start_session(seller, owner, observer, session_id=None, environment="", commit="", moment=None):
    """Create a new, empty session record. No step is pre-filled."""
    started = _now(moment)
    if session_id is None:
        stamp = datetime.fromisoformat(started).strftime("%Y%m%d")
        session_id = f"HMD-{stamp}-{uuid4().hex[:8]}"
    session_id = _require_text(session_id, "session_id")
    if not _SESSION_ID.match(session_id):
        raise ValueError("session_id may contain only letters, digits, dot, dash and underscore (3-64 chars).")
    return {
        "schema": SCHEMA,
        "session_id": session_id,
        "started_at": started,
        "environment": str(environment or "").strip(),
        "commit": str(commit or "").strip(),
        "roles": {
            "seller": _require_text(seller, "seller"),
            "owner": _require_text(owner, "owner"),
            "observer": _require_text(observer, "observer"),
        },
        "steps": {},
        "signoffs": {},
    }


def record_step(session, step_id, result, observation, evidence_id="", replace=False, moment=None):
    """Record one human-observed step result. The tool does not judge it."""
    step_id = _require_text(step_id, "step_id").upper()
    if step_id not in _STEP_BY_ID:
        raise ValueError(f"Unknown step {step_id!r}; expected one of {', '.join(STEP_IDS)}.")
    result = str(result or "").strip().lower()
    if result not in RESULTS:
        raise ValueError(f"Invalid result {result!r}; expected one of {', '.join(RESULTS)}.")
    observation = _require_text(observation, "observation")
    evidence_id = str(evidence_id or "").strip()
    if result == "pass" and not evidence_id:
        raise ValueError("A pass result needs an evidence/request identifier; record what proves it.")
    if step_id in session["steps"] and not replace:
        raise ValueError(f"{step_id} is already recorded; pass replace=True (--replace) to correct it.")
    recorded_at = _now(moment)
    if session.get("signoffs"):
        # Entries are replaced, never edited in place. Keep the signed view.
        session.setdefault("signoff_history", []).append({
            "changed_step": step_id,
            "changed_at": recorded_at,
            "steps": session["steps"].copy(),
            "signoffs": session["signoffs"],
        })
        session["signoffs"] = {}
    session["steps"][step_id] = {
        "result": result,
        "observation": observation,
        "evidence_id": evidence_id,
        "recorded_at": recorded_at,
    }
    return session


def record_signoff(session, role, statement, moment=None, *, replace=False):
    """Record a human acceptance statement. This is not a tool verdict."""
    role = str(role or "").strip().lower()
    if role not in SIGNOFF_ROLES:
        raise ValueError(f"Signoff role must be one of {', '.join(SIGNOFF_ROLES)}.")
    statement = _require_text(statement, "statement")
    signoffs = session.setdefault("signoffs", {})
    recorded_at = _now(moment)
    if role in signoffs:
        if not replace:
            raise ValueError(f"Signoff already recorded for {role}. Use --replace to correct it.")
        session.setdefault("signoff_history", []).append({
            "changed_role": role,
            "changed_at": recorded_at,
            "steps": session["steps"].copy(),
            "signoffs": {role: signoffs[role]},
        })
    signoffs[role] = {
        "name": session["roles"][role],
        "statement": statement,
        "recorded_at": recorded_at,
    }
    return session


def _validate_signoffs(signoffs, roles):
    if not isinstance(signoffs, dict) or set(signoffs) - set(SIGNOFF_ROLES):
        raise ValueError("Invalid signoffs in session file.")
    for role, entry in signoffs.items():
        if not isinstance(entry, dict) or entry.get("name") != roles[role]:
            raise ValueError(f"Invalid signoff for {role}.")
        for key in ("statement", "recorded_at"):
            if not isinstance(entry.get(key), str) or not entry[key].strip():
                raise ValueError(f"Invalid {role} signoff {key}.")


def validate_session(session):
    if not isinstance(session, dict) or session.get("schema") != SCHEMA:
        raise ValueError("Not a rehearsal session file (schema mismatch).")
    _require_text(session.get("session_id"), "session_id")
    _require_text(session.get("started_at"), "started_at")
    roles = session.get("roles") or {}
    for role in ROLES:
        _require_text(roles.get(role), role)
    steps = session.get("steps")
    _validate_steps(steps)
    _validate_signoffs(session.get("signoffs", {}), roles)
    history = session.get("signoff_history", [])
    if not isinstance(history, list):
        raise ValueError("Invalid signoff history.")
    for prior in history:
        if not isinstance(prior, dict) or ("changed_step" in prior) == ("changed_role" in prior):
            raise ValueError("Expected one change in signoff history.")
        if "changed_step" in prior and prior["changed_step"] not in STEP_IDS:
            raise ValueError("Invalid signoff history entry.")
        _require_text(prior.get("changed_at"), "changed_at")
        _validate_steps(prior.get("steps"))
        _validate_signoffs(prior.get("signoffs"), roles)
        if "changed_role" in prior and list(prior["signoffs"]) != [prior["changed_role"]]:
            raise ValueError("Archived statement must match the corrected role.")
    return session


def _validate_steps(steps):
    if not isinstance(steps, dict):
        raise ValueError("Session steps must be an object.")
    for step_id, entry in steps.items():
        if step_id not in _STEP_BY_ID:
            raise ValueError(f"Unknown step {step_id!r} in session file.")
        if not isinstance(entry, dict) or entry.get("result") not in RESULTS:
            raise ValueError(f"Invalid recorded result for {step_id}.")
        _require_text(entry.get("observation"), f"{step_id} observation")
        if entry["result"] == "pass":
            _require_text(entry.get("evidence_id"), f"{step_id} evidence_id")


def summarize(session):
    """Completeness only. There is deliberately no overall PASS verdict."""
    validate_session(session)
    recorded = session["steps"]
    by_result = {result: [s for s in STEP_IDS if recorded.get(s, {}).get("result") == result] for result in RESULTS}
    open_steps = [s for s in STEP_IDS if s not in recorded]
    # Complete means every step was observed and none is left blocked.
    # A session with failures is complete as a session, not successful.
    complete = not open_steps and not by_result["blocked"]
    return {
        "session_id": session["session_id"],
        "started_at": session["started_at"],
        "environment": session.get("environment", ""),
        "commit": session.get("commit", ""),
        "roles": session["roles"],
        "total_steps": len(STEP_IDS),
        "recorded_steps": len(recorded),
        "session_complete": complete,
        "open_steps": open_steps,
        "blocked_steps": by_result["blocked"],
        "failed_steps": by_result["fail"],
        "passed_steps": by_result["pass"],
        "signoffs_present": [r for r in SIGNOFF_ROLES if r in (session.get("signoffs") or {})],
        "signoffs_missing": [r for r in SIGNOFF_ROLES if r not in (session.get("signoffs") or {})],
        "verdict": "not_issued",
        "verdict_fa": "این ابزار حکم PASS صادر نمی‌کند؛ نتیجهٔ هر مرحله را انسان ثبت کرده و پذیرش نهایی با فروشنده و مالک است.",
        "steps": [
            {
                "step_id": step_id,
                "title_fa": _STEP_BY_ID[step_id][1],
                "expected_fa": _STEP_BY_ID[step_id][2],
                "evidence_hint_fa": _STEP_BY_ID[step_id][3],
                "result": recorded.get(step_id, {}).get("result"),
                "observation": recorded.get(step_id, {}).get("observation", ""),
                "evidence_id": recorded.get(step_id, {}).get("evidence_id", ""),
                "recorded_at": recorded.get(step_id, {}).get("recorded_at", ""),
            }
            for step_id in STEP_IDS
        ],
        "signoffs": session.get("signoffs") or {},
        "signoff_history": session.get("signoff_history", []),
    }


def render_fa(session):
    summary = summarize(session)
    lines = [
        "# گزارش جلسهٔ تمرین پیوستهٔ باشگاه مشتریان (HMD)",
        "",
        f"- شناسهٔ جلسه: {summary['session_id']}",
        f"- زمان شروع: {summary['started_at']}",
        f"- محیط: {summary['environment'] or 'ثبت نشده'}",
        f"- نسخه (commit): {summary['commit'] or 'ثبت نشده'}",
        f"- فروشنده: {summary['roles']['seller']} | مالک: {summary['roles']['owner']} | مشاهده‌گر: {summary['roles']['observer']}",
        "- داده‌ها ساختگی‌اند؛ دادهٔ مشتری واقعی در این جلسه وارد نشده است.",
        "",
    ]
    if summary["session_complete"]:
        lines.append(
            f"تمرین کامل ثبت شده است: هر {summary['total_steps']} مرحله مشاهده و ثبت شده‌اند و مرحلهٔ مسدودی نیست."
        )
    else:
        lines.append(
            f"تمرین کامل نشده است: {summary['recorded_steps']} از {summary['total_steps']} مرحله ثبت شده‌اند."
        )
    if summary["open_steps"]:
        lines.append(f"- مراحل باز (ثبت‌نشده): {'، '.join(summary['open_steps'])}")
    if summary["blocked_steps"]:
        lines.append(f"- مراحل مسدود: {'، '.join(summary['blocked_steps'])}")
    if summary["failed_steps"]:
        lines.append(f"- مراحل ناموفق: {'، '.join(summary['failed_steps'])}")
    lines.append(f"- مراحل موفقِ ثبت‌شده توسط انسان: {len(summary['passed_steps'])} از {summary['total_steps']}")
    lines += ["", f"**حکم نهایی:** {summary['verdict_fa']}", "", "| مرحله | نتیجهٔ ثبت‌شده | مشاهده | شناسهٔ شاهد | زمان ثبت |", "|---|---|---|---|---|"]
    labels = {"pass": "موفق", "fail": "ناموفق", "blocked": "مسدود", None: "باز"}
    for step in summary["steps"]:
        observation = step["observation"].replace("|", "／") or "—"
        lines.append(
            f"| {step['step_id']} {step['title_fa']} | {labels[step['result']]} | {observation} | {step['evidence_id'] or '—'} | {step['recorded_at'] or '—'} |"
        )
    lines += ["", "## تأیید انسانی"]
    role_fa = {"seller": "فروشنده", "owner": "مالک"}
    for prior in summary["signoff_history"]:
        if "changed_role" in prior:
            label = role_fa[prior["changed_role"]]
            lines.append(f"- متن قبلی تأیید {label} در {prior['changed_at']} بایگانی شد.")
        else:
            lines.append(f"- پس از تغییر {prior['changed_step']} در {prior['changed_at']} تأییدهای نسخهٔ قبلی بایگانی شدند.")
    for role in SIGNOFF_ROLES:
        signoff = summary["signoffs"].get(role)
        if signoff:
            lines.append(f"- {role_fa[role]} ({signoff['name']}) در {signoff['recorded_at']}: {signoff['statement']}")
        else:
            lines.append(f"- {role_fa[role]}: هنوز تأییدی ثبت نشده است.")
    return "\n".join(lines) + "\n"


def save_session(session, path):
    validate_session(session)
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(session, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def load_session(path):
    try:
        session = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Cannot read session file {path}: {error}") from None
    return validate_session(session)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Record human evidence for the 18-step HMD rehearsal. Never issues PASS.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("steps", help="List the 18 steps, expected outcomes and evidence to record")
    p.add_argument("--json", action="store_true")

    p = sub.add_parser("start", help="Start a new session file")
    p.add_argument("file")
    p.add_argument("--seller", required=True)
    p.add_argument("--owner", required=True)
    p.add_argument("--observer", required=True)
    p.add_argument("--session-id")
    p.add_argument("--environment", default="")
    p.add_argument("--commit", default="")

    p = sub.add_parser("record", help="Record one observed step result")
    p.add_argument("file")
    p.add_argument("step_id")
    p.add_argument("result", help="pass, fail or blocked (as observed by a human)")
    p.add_argument("--observation", required=True)
    p.add_argument("--evidence-id", default="")
    p.add_argument("--replace", action="store_true", help="Correct an already recorded step")

    p = sub.add_parser("signoff", help="Record a seller/owner acceptance statement")
    p.add_argument("file")
    p.add_argument("role", choices=SIGNOFF_ROLES)
    p.add_argument("--statement", required=True)
    p.add_argument("--replace", action="store_true", help="Archive and correct this role's statement")

    p = sub.add_parser("report", help="Print the Persian or JSON report")
    p.add_argument("file")
    p.add_argument("--format", choices=("fa", "json"), default="fa")
    p.add_argument("--out", help="Also write the report to this file")

    args = parser.parse_args(argv)
    try:
        if args.command == "steps":
            if args.json:
                print(json.dumps(
                    [{"step_id": s, "title_fa": t, "expected_fa": e, "evidence_hint_fa": h} for s, t, e, h in STEPS],
                    ensure_ascii=False, indent=2))
            else:
                for step_id, title, expected, hint in STEPS:
                    print(f"{step_id} {title}\n  مورد انتظار: {expected}\n  شاهد لازم: {hint}")
            return 0
        if args.command == "start":
            if Path(args.file).exists():
                raise ValueError(f"{args.file} already exists; choose a new session file.")
            session = start_session(args.seller, args.owner, args.observer,
                                    session_id=args.session_id, environment=args.environment, commit=args.commit)
            save_session(session, args.file)
            print(f"Session {session['session_id']} started at {session['started_at']}: {args.file}")
            return 0
        session = load_session(args.file)
        if args.command == "record":
            had_signoffs = bool(session.get("signoffs"))
            record_step(session, args.step_id, args.result, args.observation,
                        evidence_id=args.evidence_id, replace=args.replace)
            save_session(session, args.file)
            if had_signoffs:
                print("Prior signoffs archived. The changed session needs fresh human review.")
            summary = summarize(session)
            print(f"{args.step_id.upper()} recorded. {summary['recorded_steps']}/{summary['total_steps']} steps recorded; "
                  f"open: {', '.join(summary['open_steps']) or 'none'}")
            return 0
        if args.command == "signoff":
            record_signoff(session, args.role, args.statement, replace=args.replace)
            save_session(session, args.file)
            print(f"Signoff recorded for {args.role}. This tool issues no PASS verdict.")
            return 0
        text = (json.dumps(summarize(session), ensure_ascii=False, indent=2) + "\n"
                if args.format == "json" else render_fa(session))
        if args.out:
            if Path(args.out).exists() and Path(args.out).samefile(args.file):
                raise ValueError("Report output must be separate from the session file.")
            Path(args.out).write_text(text, encoding="utf-8")
        print(text, end="")
        return 0
    except ValueError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
