"""Rehearse backup, restore, upgrade and independent timeout CLI replay on demo data."""

import argparse
import hashlib
import json
import os
import platform
import secrets
import sqlite3
import subprocess
import sys
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.backup_db import backup  # noqa: E402
from studyseat import create_app  # noqa: E402
from studyseat.db import SCHEMA_VERSION, get_db  # noqa: E402
from studyseat.seed import DEFAULT_RULES, seed_demo  # noqa: E402


def source_revision():
    project = ROOT.parent
    try:

        def git(*args):
            return subprocess.check_output(
                ["git", *args], cwd=project, text=True, stderr=subprocess.DEVNULL
            ).strip()

        if Path(git("rev-parse", "--show-toplevel")).resolve() == project:
            return git("rev-parse", "HEAD"), bool(git("status", "--porcelain"))
    except (OSError, subprocess.CalledProcessError):
        pass
    return None, None


def rehearse(output):
    output = Path(output).resolve()
    revision, dirty = source_revision()
    source_sha256 = {
        path.relative_to(ROOT.parent).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (
            Path(__file__),
            ROOT / "scripts/backup_db.py",
            *sorted(
                path for path in (ROOT / "studyseat").rglob("*") if path.suffix in {".py", ".sql"}
            ),
        )
    }
    output.mkdir(parents=True, exist_ok=False)
    original, saved, restored = [output / n for n in ("original.db", "backup.db", "restored.db")]
    secret = secrets.token_hex(32)
    now = datetime.now(timezone.utc)

    def text(value):
        return value.isoformat(timespec="microseconds").replace("+00:00", "Z")

    start, end, created_at = (
        text(now - timedelta(minutes=20)),
        text(now + timedelta(hours=1)),
        text(now),
    )
    app = create_app({"DATABASE": str(original), "SECRET_KEY": secret})
    with app.app_context():
        db = get_db()
        db.executescript((ROOT / "studyseat/schema.sql").read_text(encoding="utf-8"))
        db.execute("PRAGMA user_version=1")
        db.execute("INSERT INTO schema_versions VALUES(1,?)", (created_at,))
        seed_demo()
        db.execute(
            "INSERT INTO reservations(id,student_id,seat_id,start_at,end_at,status,"
            "rule_version_id,rule_snapshot_json,idempotency_key,created_at) "
            "VALUES('recovery-fixture','student01','activity-24:A01',?,?,'PENDING_CHECKIN',1,?,'recovery',?)",
            (
                start,
                end,
                json.dumps(DEFAULT_RULES),
                created_at,
            ),
        )
        db.execute(
            "INSERT INTO audit_events(actor_id,reservation_id,action,target_id,occurred_at) "
            "VALUES('student01','recovery-fixture','RESERVATION_CREATED','recovery-fixture',?)",
            (created_at,),
        )
    digest = hashlib.sha256(original.read_bytes()).hexdigest()
    backup(original, saved)
    backup(saved, restored)
    env = dict(
        os.environ,
        STUDYSEAT_DATABASE=str(restored),
        STUDYSEAT_SECRET_KEY=secret,
        PYTHONUTF8="1",
        PYTHONIOENCODING="utf-8",
    )
    runs = []
    for name, args in [
        ("upgrade", ["init-db"]),
        ("upgrade-replay", ["init-db"]),
        ("worker-first", ["expire-reservations"]),
        ("worker-restart", ["expire-reservations"]),
    ]:
        result = subprocess.run(
            [sys.executable, "-m", "flask", "--app", "studyseat", *args],
            cwd=ROOT,
            env=env,
            capture_output=True,
            encoding="utf-8",
            timeout=30,
        )
        (output / f"{name}.log").write_text(result.stdout + result.stderr, encoding="utf-8")
        result.check_returncode()
        runs.append({"step": name, "exit_code": result.returncode})
    with closing(sqlite3.connect(restored)) as db:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        versions = [
            row[0] for row in db.execute("SELECT version FROM schema_versions ORDER BY version")
        ]
        record = db.execute(
            "SELECT student_id, seat_id, start_at, end_at, created_at, status "
            "FROM reservations WHERE id='recovery-fixture'"
        ).fetchone()
        history = db.execute(
            "SELECT actor_id, target_id, occurred_at FROM audit_events "
            "WHERE reservation_id='recovery-fixture' AND action='RESERVATION_CREATED'"
        ).fetchone()
        events = dict(db.execute("SELECT action,COUNT(*) FROM audit_events GROUP BY action"))
        integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
    after = hashlib.sha256(original.read_bytes()).hexdigest()
    if after != digest:
        raise RuntimeError("Source database changed during backup or replay")
    if (
        version != SCHEMA_VERSION
        or versions != list(range(1, SCHEMA_VERSION + 1))
        or integrity != "ok"
    ):
        raise RuntimeError(
            f"Restore failed schema or integrity validation: {version}, {versions}, {integrity}"
        )
    if record != ("student01", "activity-24:A01", start, end, created_at, "EXPIRED"):
        raise RuntimeError(f"Restored reservation failed history or expiry validation: {record}")
    if history != ("student01", "recovery-fixture", created_at) or events != {
        "RESERVATION_CREATED": 1,
        "CHECKIN_EXPIRED": 1,
    }:
        raise RuntimeError(
            f"Restored audit failed history or replay validation: {history}, {events}"
        )
    report = {
        "result": "passed",
        "revision": revision,
        "dirty": dirty,
        "source_sha256": source_sha256,
        "source_digest_before_backup": digest,
        "source_digest_after_replay": after,
        "python": sys.version,
        "platform": platform.platform(),
        "sqlite": sqlite3.sqlite_version,
        "executed_at": text(now),
        "schema_before": 1,
        "schema_after": version,
        "state": record[-1],
        "audit_counts": events,
        "integrity_check": integrity,
        "source_unchanged": True,
        "runs": runs,
        "http_service_started": False,
        "non_author_acceptance": "pending",
    }
    (output / "recovery.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    print(json.dumps(rehearse(parser.parse_args().output), indent=2))
