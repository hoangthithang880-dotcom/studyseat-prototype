"""Recovery must preserve history and avoid duplicate timeout effects."""

import hashlib
import json
import sqlite3
import subprocess
from pathlib import Path

import pytest

from scripts import verify_beta_recovery
from scripts.verify_beta_recovery import rehearse


def test_recovery_preserves_data_and_worker_is_idempotent(tmp_path):
    report = rehearse(tmp_path / "fresh")
    assert report["source_unchanged"]
    assert report["audit_counts"] == {"RESERVATION_CREATED": 1, "CHECKIN_EXPIRED": 1}
    assert report["schema_before"] == 1
    assert report["schema_after"] == 5
    snapshots = report["snapshots"]
    assert snapshots["upgrade"]["reservation"]["status"] == "PENDING_CHECKIN"
    assert snapshots["upgrade-replay"] == snapshots["upgrade"]
    assert snapshots["worker-first"]["reservation"]["status"] == "EXPIRED"
    assert snapshots["worker-restart"] == snapshots["worker-first"]


def test_recovery_does_not_overwrite_evidence(tmp_path):
    marker = tmp_path / "recovery.json"
    marker.write_text("previous", encoding="utf-8")
    with pytest.raises(FileExistsError):
        rehearse(tmp_path)
    assert marker.read_text(encoding="utf-8") == "previous"


def test_recovery_records_checked_source_hashes(tmp_path):
    report = rehearse(tmp_path / "fresh")
    script = Path(verify_beta_recovery.__file__)
    assert "source_basis" not in report
    assert report["source_sha256"]["alpha/scripts/verify_beta_recovery.py"] == (
        hashlib.sha256(script.read_bytes()).hexdigest()
    )
    assert "alpha/studyseat/migrations/005_timed_closures.sql" in report["source_sha256"]
    assert report["source_digest_before_backup"] == report["source_digest_after_replay"]


def test_recovery_detects_source_mutation_during_initial_backup(tmp_path, monkeypatch):
    backup = verify_beta_recovery.backup

    def mutate_source(source, destination):
        result = backup(source, destination)
        if source.name == "original.db":
            with source.open("ab") as file:
                file.write(b"unexpected change")
        return result

    monkeypatch.setattr(verify_beta_recovery, "backup", mutate_source)
    output = tmp_path / "fresh"
    with pytest.raises(RuntimeError, match="Source database changed"):
        rehearse(output)
    assert not (output / "recovery.json").exists()


def test_failed_recovery_child_preserves_log_and_never_reports_pass(tmp_path, monkeypatch):
    def fail(command, **kwargs):
        return subprocess.CompletedProcess(command, 17, stdout="", stderr="迁移失败\n")

    monkeypatch.setattr(verify_beta_recovery.subprocess, "run", fail)
    output = tmp_path / "fresh"
    with pytest.raises(subprocess.CalledProcessError) as failure:
        rehearse(output)
    assert failure.value.returncode == 17
    assert (output / "upgrade.log").read_text(encoding="utf-8") == "迁移失败\n"
    assert not (output / "recovery.json").exists()


@pytest.mark.parametrize(
    "command,stage", [("init-db", "upgrade"), ("expire-reservations", "worker-first")]
)
def test_successful_noop_cannot_be_repaired_by_replay(tmp_path, monkeypatch, command, stage):
    run = subprocess.run
    intercepted = []

    def noop_first(args, **kwargs):
        if args[-1] == command:
            intercepted.append(args)
            return subprocess.CompletedProcess(args, 0, stdout="No work performed\n", stderr="")
        return run(args, **kwargs)

    monkeypatch.setattr(verify_beta_recovery.subprocess, "run", noop_first)
    output = tmp_path / "fresh"
    with pytest.raises(RuntimeError, match=stage):
        rehearse(output)
    assert len(intercepted) == 1
    assert (output / f"{stage}.json").exists()
    assert not (output / "recovery.json").exists()


@pytest.mark.parametrize(
    "command,stage", [("init-db", "upgrade-replay"), ("expire-reservations", "worker-restart")]
)
def test_replay_cannot_rewrite_existing_audit_with_same_count(
    tmp_path, monkeypatch, command, stage
):
    run = subprocess.run
    seen = 0

    def corrupt_replay(args, **kwargs):
        nonlocal seen
        result = run(args, **kwargs)
        if args[-1] == command:
            seen += 1
            if seen == 2:
                with sqlite3.connect(kwargs["env"]["STUDYSEAT_DATABASE"]) as db:
                    db.execute("UPDATE audit_events SET target_id='rewritten' WHERE id=1")
        return result

    monkeypatch.setattr(verify_beta_recovery.subprocess, "run", corrupt_replay)
    output = tmp_path / "fresh"
    with pytest.raises(RuntimeError, match=stage):
        rehearse(output)
    snapshot = json.loads((output / f"{stage}.json").read_text(encoding="utf-8"))
    assert len(snapshot["audits"]) == (1 if command == "init-db" else 2)
    assert not (output / "recovery.json").exists()
