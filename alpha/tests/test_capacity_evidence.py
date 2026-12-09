"""Capacity claims require the agreed concurrency, latency and saved outcomes."""

from copy import deepcopy

import pytest

from scripts.verify_capacity import evaluate


def successful_workload():
    return [
        {
            "name": name,
            "workers": 100,
            "requests": 100,
            "p95_ms": 500,
            "http_status": {"201": 1, "409": 99}
            if name == "same-seat-competition"
            else {"201" if name == "create" else "200": 100},
        }
        for name in ["seat-query", "own-list", "create", "cancel", "same-seat-competition"]
    ]


def test_workload_satisfies_declared_local_targets():
    assert evaluate(successful_workload(), {"CANCELLED": 100, "PENDING_CHECKIN": 1}, "ok") == []


@pytest.mark.parametrize(
    "fault", ["missing", "only20", "slow", "http500", "double_booking", "corrupt"]
)
def test_failed_or_smaller_workload_cannot_be_reported_as_passed(fault):
    reports = deepcopy(successful_workload())
    counts = {"CANCELLED": 100, "PENDING_CHECKIN": 1}
    integrity = "ok"
    if fault == "missing":
        reports.pop()
    elif fault == "only20":
        reports[0]["workers"] = 20
    elif fault == "slow":
        reports[0]["p95_ms"] = 2000.01
    elif fault == "http500":
        reports[1]["http_status"] = {"200": 99, "500": 1}
    elif fault == "double_booking":
        reports[-1]["http_status"] = {"201": 2, "409": 98}
        counts["PENDING_CHECKIN"] = 2
    else:
        integrity = "corrupted"
    assert evaluate(reports, counts, integrity)
