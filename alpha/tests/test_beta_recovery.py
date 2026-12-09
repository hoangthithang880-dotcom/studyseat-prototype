"""Recovery must preserve history and avoid duplicate timeout effects."""

import hashlib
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
