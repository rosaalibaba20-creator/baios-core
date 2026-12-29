"""Stub-based tests for backup.sh / restore_drill.sh.

No Docker daemon or PostgreSQL is needed: a fake `docker` executable
records its arguments and emulates pg_dump / psql / pg_restore output.
The real end-to-end drill still has to run on the approved host; see
docs/BACKUP_RESTORE_DRILL_FA.md.
"""

import hashlib
import os
import shutil
import stat
import subprocess
from pathlib import Path

HERE = Path(__file__).parent
BACKUP = HERE / "backup.sh"
RESTORE = HERE / "restore_drill.sh"

STUB = """#!/usr/bin/env bash
echo "$@" >> "$STUB_LOG"
args=" $* "
case "$args" in
  *" up "*)
    if [ -n "${STUB_ROTATE_ON_UP:-}" ]; then
      bash "$STUB_ROTATE_ON_UP" || exit 1
    fi
    ;;
  *" pg_dump "*)
    if [ "${STUB_FAIL_DUMP:-0}" = "1" ]; then echo "stub dump error" >&2; exit 1; fi
    if [ -n "${STUB_COLLISION:-}" ]; then
      for tmp in "$BAIOS_BACKUP_DIR"/.backup.*/*.dump; do
        dest="$BAIOS_BACKUP_DIR/${tmp##*/}"
        printf 'other dump' > "$dest"
        if [ "$STUB_COLLISION" = pair ]; then printf 'other checksum' > "$dest.sha256"; fi
      done
    fi
    printf 'FAKE-CUSTOM-DUMP'
    ;;
  *" ps "*)
    echo "stub-container-id"
    ;;
  *" psql "*)
    case "$args" in
      *pg_database*) : ;;                       # target does not exist yet
      *"count(*)"*) echo 3 ;;
      *"max(version)"*) echo 10 ;;
      *) : ;;
    esac
    ;;
  *" pg_restore "*)
    cat > "${STUB_RESTORED:-/dev/null}"
    ;;
esac
exit 0
"""


def make_env(tmp_path, **extra):
    stub = tmp_path / "docker"
    stub.write_text(STUB)
    stub.chmod(0o755)
    env_file = tmp_path / ".staging.env"
    env_file.write_text("")
    compose = tmp_path / "compose.yml"
    compose.write_text("services: {}\n")
    env = {
        **os.environ,
        "DOCKER_BIN": str(stub),
        "STUB_LOG": str(tmp_path / "stub.log"),
        "BAIOS_ENV_FILE": str(env_file),
        "BAIOS_COMPOSE_FILE": str(compose),
        "BAIOS_BACKUP_DIR": str(tmp_path / "backups"),
    }
    env.pop("BAIOS_STAGING_DB_PASSWORD", None)
    env.pop("BAIOS_RESTORE_CONFIRM", None)
    env.update(extra)
    return env


def run(script, env, *args, cwd=None):
    return subprocess.run(
        ["bash", str(script), *args],
        env=env, cwd=cwd, capture_output=True, text=True, timeout=60,
    )


def stub_log(env):
    path = Path(env["STUB_LOG"])
    return path.read_text() if path.exists() else ""


def _stamp_days_ago(days):
    from datetime import UTC, datetime, timedelta

    return (datetime.now(UTC) - timedelta(days=days)).strftime("%Y%m%dT%H%M%SZ")


def test_backup_writes_timestamped_dump_and_rotates(tmp_path):
    env = make_env(tmp_path, BAIOS_BACKUP_KEEP="2")
    backup_dir = Path(env["BAIOS_BACKUP_DIR"])
    backup_dir.mkdir()
    oldest_stamp = _stamp_days_ago(2)
    newer_stamp = _stamp_days_ago(1)
    for stamp in (oldest_stamp, newer_stamp):
        old = backup_dir / f"baios_staging-{stamp}.dump"
        old.write_bytes(b"old")
        Path(str(old) + ".sha256").write_text("x")

    result = run(BACKUP, env)

    assert result.returncode == 0, result.stderr
    assert "SUCCESS" in result.stdout
    dumps = sorted(p.name for p in backup_dir.glob("*.dump"))
    assert len(dumps) == 2                       # newest 2 retained
    assert f"baios_staging-{oldest_stamp}.dump" not in dumps
    assert f"baios_staging-{newer_stamp}.dump" in dumps
    newest = backup_dir / dumps[-1]
    assert newest.read_bytes() == b"FAKE-CUSTOM-DUMP"
    assert stat.S_IMODE(newest.stat().st_mode) == 0o600
    assert Path(str(newest) + ".sha256").exists()
    assert "pg_dump" in stub_log(env)
    assert "--format=custom" in stub_log(env)


def test_backup_purges_dumps_older_than_max_age_days(tmp_path):
    env = make_env(tmp_path, BAIOS_BACKUP_KEEP="14")
    backup_dir = Path(env["BAIOS_BACKUP_DIR"])
    backup_dir.mkdir()
    expired_stamp = _stamp_days_ago(31)
    kept_stamp = _stamp_days_ago(5)
    for stamp in (expired_stamp, kept_stamp):
        old = backup_dir / f"baios_staging-{stamp}.dump"
        old.write_bytes(b"old")
        Path(str(old) + ".sha256").write_text("x")

    result = run(BACKUP, env)

    assert result.returncode == 0, result.stderr
    assert f"Expired (>30d): baios_staging-{expired_stamp}.dump" in result.stdout
    dumps = sorted(p.name for p in backup_dir.glob("*.dump"))
    assert f"baios_staging-{expired_stamp}.dump" not in dumps
    assert not Path(backup_dir / f"baios_staging-{expired_stamp}.dump.sha256").exists()
    assert f"baios_staging-{kept_stamp}.dump" in dumps
    assert len(dumps) == 2


def test_backup_rejects_invalid_retention_limits(tmp_path):
    for key in ("BAIOS_BACKUP_MAX_AGE_DAYS", "BAIOS_BACKUP_KEEP"):
        for bad in ("0", "00", "abc", "-5", "9" * 4351):
            env = make_env(tmp_path, **{key: bad})
            result = run(BACKUP, env)
            assert result.returncode == 2
            assert key in result.stderr
            assert stub_log(env) == ""


def test_backup_fails_before_dump_when_directory_is_busy(tmp_path):
    import fcntl

    env = make_env(tmp_path)
    root = Path(env["BAIOS_BACKUP_DIR"])
    root.mkdir()
    fd = os.open(root, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        busy = run(BACKUP, env)
        assert busy.returncode == 1
        assert "cannot lock" in busy.stderr
        assert stub_log(env) == ""
    finally:
        os.close(fd)
    assert run(BACKUP, env).returncode == 0


def test_rotation_only_counts_older_dumps_for_this_database(tmp_path):
    env = make_env(tmp_path, BAIOS_BACKUP_KEEP="1")
    root = Path(env["BAIOS_BACKUP_DIR"])
    root.mkdir()
    keep = [
        root / "baios_staging-other-20200101T010000Z.dump",
        root / "baios_staging-manual.dump",
        root / "baios_staging-20250230T000000Z.dump",
        root / "baios_staging-20990101T000000Z.dump",
    ]
    for path in keep:
        path.write_bytes(b"untouched")
        Path(f"{path}.sha256").write_text("unchanged")
    previous = root / f"baios_staging-{_stamp_days_ago(1)}.dump"
    previous.write_bytes(b"previous")
    result = run(BACKUP, env)
    assert result.returncode == 0, result.stderr
    assert not previous.exists()
    for path in keep:
        assert path.read_bytes() == b"untouched"
        assert Path(f"{path}.sha256").read_text() == "unchanged"
    fresh, = set(root.glob("*.dump")) - set(keep)
    assert fresh.read_bytes() == b"FAKE-CUSTOM-DUMP"
    assert Path(f"{fresh}.sha256").is_file()


def test_backup_failure_keeps_no_partial_dump(tmp_path):
    env = make_env(tmp_path, STUB_FAIL_DUMP="1")
    result = run(BACKUP, env)
    assert result.returncode != 0
    assert "FAIL" in result.stderr
    backup_dir = Path(env["BAIOS_BACKUP_DIR"])
    assert list(backup_dir.glob("*.dump")) == []
    assert list(backup_dir.glob("*.partial")) == []


def test_checksum_failure_does_not_publish_or_rotate(tmp_path):
    checker = tmp_path / "sha256sum"
    checker.write_text("#!/usr/bin/env bash\nexit 1\n")
    checker.chmod(0o755)
    env = make_env(tmp_path, BAIOS_BACKUP_KEEP="1", PATH=f"{tmp_path}:{os.environ['PATH']}")
    root = Path(env["BAIOS_BACKUP_DIR"])
    root.mkdir()
    previous = root / f"baios_staging-{_stamp_days_ago(1)}.dump"
    previous.write_bytes(b"previous")
    result = run(BACKUP, env)
    assert result.returncode != 0
    assert list(root.iterdir()) == [previous]
    assert previous.read_bytes() == b"previous"


def test_backup_does_not_replace_an_existing_snapshot_in_the_same_second(tmp_path):
    clock = tmp_path / "date"
    clock.write_text(
        "#!/usr/bin/env bash\n"
        'if [ "$*" = "-u +%Y%m%dT%H%M%SZ" ]; then echo 20261201T120000Z; exit 0; fi\n'
        'exec "$REAL_DATE" "$@"\n'
    )
    clock.chmod(0o755)
    env = make_env(tmp_path, PATH=f"{tmp_path}:{os.environ['PATH']}", REAL_DATE=shutil.which("date"))
    root = Path(env["BAIOS_BACKUP_DIR"])
    root.mkdir()
    existing = root / "baios_staging-20261201T120000Z.dump"
    existing.write_bytes(b"earlier")
    sidecar = Path(f"{existing}.sha256")
    sidecar.write_text("unchanged")
    result = run(BACKUP, env)
    assert result.returncode == 1
    assert existing.read_bytes() == b"earlier"
    assert sidecar.read_text() == "unchanged"
    assert "pg_dump" not in stub_log(env)


def test_backup_dry_run_calls_no_docker(tmp_path):
    env = make_env(tmp_path)
    result = run(BACKUP, env, "--dry-run")
    assert result.returncode == 0
    assert "DRY-RUN" in result.stdout
    assert "30 day(s)" in result.stdout
    assert stub_log(env) == ""


def test_publication_does_not_replace_files_created_during_dump(tmp_path):
    for collision in ("dump", "pair"):
        root = tmp_path / collision
        root.mkdir()
        older = root / f"baios_staging-{_stamp_days_ago(1)}.dump"
        older.write_bytes(b"older")
        env = make_env(tmp_path, BAIOS_BACKUP_DIR=str(root), BAIOS_BACKUP_KEEP="1",
                       STUB_COLLISION=collision)
        result = run(BACKUP, env)
        assert result.returncode != 0
        assert "SUCCESS" not in result.stdout
        assert older.read_bytes() == b"older"
        other, = set(root.glob("*.dump")) - {older}
        assert other.read_bytes() == b"other dump"
        sidecar = Path(f"{other}.sha256")
        if collision == "pair":
            assert sidecar.read_bytes() == b"other checksum"
        else:
            assert not sidecar.exists()
        assert not list(root.glob(".backup.*"))


def test_relative_backup_round_trip_ignores_cdpath(tmp_path):
    env = make_env(tmp_path, CDPATH=".", BAIOS_BACKUP_DIR="daily",
                   STUB_RESTORED=str(tmp_path / "restored"))
    result = run(BACKUP, env, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    dump, = (tmp_path / "daily").glob("*.dump")
    assert len(Path(f"{dump}.sha256").read_bytes().splitlines()) == 1
    result = run(RESTORE, env, "--require-checksum", str(dump.relative_to(tmp_path)), cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "restored").read_bytes() == dump.read_bytes()


def test_checksum_uses_open_dump_when_directory_traverses_symlink(tmp_path):
    disk = tmp_path / "disk"
    (disk / "daily").mkdir(parents=True)
    (tmp_path / "current").symlink_to(disk / "daily", target_is_directory=True)
    for folder in (tmp_path, disk):
        dump = make_dump(folder)
        digest = hashlib.sha256(dump.read_bytes()).hexdigest()
        Path(f"{dump}.sha256").write_text(f"{digest}  {dump.name}\n")
    (disk / dump.name).write_bytes(b"changed")
    selected = tmp_path / "current" / ".." / dump.name
    env = make_env(tmp_path)
    result = run(RESTORE, env, "--require-checksum", str(selected))
    assert result.returncode == 1
    assert "checksum verification failed" in result.stderr
    assert stub_log(env) == ""


def test_checksum_preserves_exact_filename_including_trailing_newline(tmp_path):
    ordinary = make_dump(tmp_path)
    selected = tmp_path / (ordinary.name + "\n")
    selected.write_bytes(b"different dump")
    env = make_env(tmp_path, STUB_RESTORED=str(tmp_path / "restored"))
    for path in (ordinary, selected):
        record = subprocess.check_output(["sha256sum", "--", path.name], cwd=tmp_path)
        Path(f"{path}.sha256").write_bytes(record)
    result = run(RESTORE, env, "--require-checksum", str(selected))
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "restored").read_bytes() == selected.read_bytes()
    selected.write_bytes(b"changed")
    result = run(RESTORE, env, "--dry-run", "--require-checksum", str(selected))
    assert result.returncode == 1
    assert "checksum verification failed" in result.stderr


def make_dump(tmp_path):
    dump = tmp_path / "baios_staging-20260101T000000Z.dump"
    dump.write_bytes(b"FAKE-CUSTOM-DUMP")
    return dump


def test_restore_defaults_to_separate_drill_database(tmp_path):
    env = make_env(tmp_path)
    result = run(RESTORE, env, str(make_dump(tmp_path)))
    assert result.returncode == 0, result.stderr
    assert "SUCCESS" in result.stdout
    assert "baios_club_members = 3" in result.stdout
    assert "baios_club_consent_evidence = 3" in result.stdout
    assert "Observed restore time" in result.stdout
    log = stub_log(env)
    assert "pg_restore" in log
    assert "baios_staging_restore_drill_" in log
    # pg_restore must not target the live database name exactly.
    for line in log.splitlines():
        if "pg_restore" in line:
            assert "--dbname baios_staging " not in line + " "


def test_restore_uses_checked_snapshot_even_if_rotation_runs_during_startup(tmp_path):
    # Publish a newer backup between the preflight and pg_restore.
    env = make_env(
        tmp_path, BAIOS_BACKUP_KEEP="1", STUB_ROTATE_ON_UP=str(BACKUP),
        STUB_RESTORED=str(tmp_path / "restored"),
    )
    root = Path(env["BAIOS_BACKUP_DIR"])
    root.mkdir()
    dump = root / f"baios_staging-{_stamp_days_ago(1)}.dump"
    dump.write_bytes(b"selected snapshot")
    digest = hashlib.sha256(dump.read_bytes()).hexdigest()
    Path(f"{dump}.sha256").write_text(f"{digest}  {dump.name}\n")

    result = run(RESTORE, env, "--require-checksum", str(dump))
    assert result.returncode == 0, result.stderr
    assert not dump.exists()
    assert (tmp_path / "restored").read_bytes() == b"selected snapshot"
    latest, = root.glob("*.dump")
    assert latest.read_bytes() == b"FAKE-CUSTOM-DUMP"


def test_restore_over_live_database_is_refused_without_both_gates(tmp_path):
    dump = make_dump(tmp_path)
    env = make_env(tmp_path)
    refused = run(RESTORE, env, "--target-db", "baios_staging", str(dump))
    assert refused.returncode != 0
    assert "refusing to restore over live database" in refused.stderr
    assert "pg_restore" not in stub_log(env)

    env_flag_only = make_env(tmp_path)
    refused2 = run(
        RESTORE, env_flag_only,
        "--target-db", "baios_staging",
        "--i-understand-this-overwrites-live-db", str(dump),
    )
    assert refused2.returncode != 0
    assert "pg_restore" not in stub_log(env_flag_only)


def test_restore_rejects_unsafe_target_name(tmp_path):
    env = make_env(tmp_path)
    result = run(RESTORE, env, "--target-db", 'x"; DROP DATABASE y; --',
                 str(make_dump(tmp_path)))
    assert result.returncode != 0
    assert stub_log(env) == ""
