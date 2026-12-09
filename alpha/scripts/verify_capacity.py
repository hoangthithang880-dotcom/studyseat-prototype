"""Measure 100 independent student sessions against an isolated local WSGI service."""

import argparse
import hashlib
import http.cookiejar
import json
import platform
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import threading
import urllib.request
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.phase4_load import request, run_batch  # noqa: E402
from studyseat import create_app  # noqa: E402
from studyseat.db import get_db, initialize  # noqa: E402
from studyseat.seed import seed_demo  # noqa: E402


def evaluate(reports, counts, integrity):
    failures = []
    if [row["name"] for row in reports] != [
        "seat-query",
        "own-list",
        "create",
        "cancel",
        "same-seat-competition",
    ]:
        failures.append("Required workload phases are incomplete")
    for report in reports:
        if report["workers"] != 100 or report["requests"] < 100:
            failures.append(f"{report['name']}: fewer than 100 concurrent users")
        expected = (
            {"201": 1, "409": 99}
            if report["name"] == "same-seat-competition"
            else {"201" if report["name"] == "create" else "200": report["requests"]}
        )
        if report["http_status"] != expected:
            failures.append(f"{report['name']}: unexpected HTTP outcomes")
        if report["name"] != "same-seat-competition" and report["p95_ms"] > 2000:
            failures.append(f"{report['name']}: P95 exceeds 2000 ms")
    if counts != {"CANCELLED": 100, "PENDING_CHECKIN": 1} or integrity != "ok":
        failures.append("Persisted booking counts or database integrity failed")
    return failures


def rehearse(output):
    from waitress import create_server, wasyncore

    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True))
    report = {
        "result": "running",
        "revision": revision,
        "dirty": dirty,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "executed_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
        "platform": platform.platform(),
        "python": sys.version,
        "sqlite": sqlite3.sqlite_version,
        "users": 100,
        "transport": "Real loopback HTTP; Waitress 3.0.2, 16 threads; isolated SQLite WAL",
        "limits": "Local short-run measurement, login excluded; not Internet or sustained hosting capacity",
        "reports": [],
    }
    target = output / "capacity.json"
    try:
        with tempfile.TemporaryDirectory(prefix="studyseat-capacity-") as directory:
            database = str(Path(directory) / "capacity.db")
            app = create_app({"DATABASE": database, "SECRET_KEY": secrets.token_hex(32)})
            with app.app_context():
                initialize()
                seed_demo()
                db = get_db()
                password_hash = db.execute(
                    "SELECT password_hash FROM users WHERE id='student01'"
                ).fetchone()[0]
                db.executemany(
                    "INSERT INTO users(id,username,display_name,password_hash,role) VALUES(?,?,?,?,?)",
                    [
                        (f"capacity{i}", f"capacity{i}", f"Student {i}", password_hash, "student")
                        for i in range(100)
                    ],
                )
                seats = [
                    row[0]
                    for row in db.execute(
                        "SELECT id FROM seats WHERE room_id='lib-a101' AND enabled=1 ORDER BY id LIMIT 100"
                    )
                ]
            server = create_server(app, host="127.0.0.1", port=0, threads=16, backlog=128)
            stop = threading.Event()

            def serve():
                # Stop the polling loop before closing its sockets from this thread.
                while not stop.is_set():
                    wasyncore.loop(timeout=0.1, count=1, map=server._map)

            thread = threading.Thread(target=serve, daemon=True)
            thread.start()
            try:
                origin = f"http://127.0.0.1:{server.effective_port}"
                clients = []
                for i in range(100):
                    opener = urllib.request.build_opener(
                        urllib.request.ProxyHandler({}),
                        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
                    )
                    csrf = request(opener, origin + "/api/v1/auth/session")[1]["data"]["csrf_token"]
                    status, data, _ = request(
                        opener,
                        origin + "/api/v1/auth/login",
                        {"username": f"capacity{i}", "password": "123456"},
                        csrf,
                    )
                    if status != 200:
                        raise RuntimeError(f"Session {i} could not log in")
                    clients.append((opener, data["data"]["csrf_token"]))
                day = (datetime.now(ZoneInfo("Asia/Shanghai")) + timedelta(days=1)).date()
                payload = {"start_at": f"{day}T09:00:00+08:00", "end_at": f"{day}T10:00:00+08:00"}
                query = urlencode({"room_id": "lib-a101", **payload})

                def batch(name, jobs, operation):
                    summary, results = run_batch(name, 100, jobs, operation)
                    summary["error_codes"] = {}
                    for _, body, _ in results:
                        code = body.get("error", {}).get("code")
                        if code:
                            summary["error_codes"][code] = summary["error_codes"].get(code, 0) + 1
                    report["reports"].append(summary)
                    return results

                batch(
                    "seat-query",
                    1000,
                    lambda i: request(clients[i % 100][0], origin + "/api/v1/seats?" + query),
                )
                batch(
                    "own-list",
                    1000,
                    lambda i: request(clients[i % 100][0], origin + "/api/v1/reservations"),
                )
                created = batch(
                    "create",
                    100,
                    lambda i: request(
                        clients[i][0],
                        origin + "/api/v1/reservations",
                        {**payload, "seat_id": seats[i], "idempotency_key": "capacity-create"},
                        clients[i][1],
                    ),
                )
                ids = [body["data"]["id"] for _, body, _ in created]
                batch(
                    "cancel",
                    100,
                    lambda i: request(
                        clients[i][0],
                        origin + f"/api/v1/reservations/{ids[i]}/cancel",
                        {},
                        clients[i][1],
                    ),
                )
                batch(
                    "same-seat-competition",
                    100,
                    lambda i: request(
                        clients[i][0],
                        origin + "/api/v1/reservations",
                        {**payload, "seat_id": seats[0], "idempotency_key": "capacity-compete"},
                        clients[i][1],
                    ),
                )
                with closing(sqlite3.connect(database)) as db:
                    counts = dict(
                        db.execute("SELECT status, COUNT(*) FROM reservations GROUP BY status")
                    )
                    integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
                    audits = dict(
                        db.execute("SELECT action,COUNT(*) FROM audit_events GROUP BY action")
                    )
                failures = evaluate(report["reports"], counts, integrity)
                if audits != {
                    "LOGIN": 100,
                    "RESERVATION_CREATED": 101,
                    "RESERVATION_CANCELLED": 100,
                }:
                    failures.append("Unexpected persisted audit counts")
                if report["reports"][-1]["error_codes"] != {"RESERVATION_CONFLICT": 99}:
                    failures.append("Competition must reject exactly 99 seat conflicts")
                report.update(
                    result="failed" if failures else "passed",
                    failures=failures,
                    states=counts,
                    audit_counts=audits,
                    integrity_check=integrity,
                )
            finally:
                stop.set()
                thread.join(timeout=5)
                if thread.is_alive():
                    raise RuntimeError("Capacity server did not stop")
                server.task_dispatcher.shutdown()
                wasyncore.close_all(map=server._map)
    except Exception as error:
        report.update(result="failed", failure=f"{type(error).__name__}: {error}")
        raise
    finally:
        target.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    result = rehearse(parser.parse_args().output)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    sys.exit(0 if result["result"] == "passed" else 1)
