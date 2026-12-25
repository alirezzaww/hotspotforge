import contextlib
import datetime as dt
import importlib.util
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT = pathlib.Path("/opt/hotspotforge")
SERVICES = ROOT / "services"

sys.path.insert(0, str(SERVICES))

os.environ.update({
    "HF_DB_HOST": "127.0.0.1",
    "HF_DB_PORT": "5432",
    "HF_DB_NAME": "hotspotforge",
    "HF_DB_USER": "hotspotforge_recovery",
    "HF_ROUTER_HOST": "192.0.2.6",
    "HF_ROUTER_SSH_USER": "hotspotforge",
    "HF_ROUTER_TIMEZONE": "UTC",
    "HF_RECOVERY_APPLY": "true",
})

spec = importlib.util.spec_from_file_location(
    "recovery",
    SERVICES / "hotspotforge-recovery.py"
)

recovery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recovery)

password = sys.stdin.readline().strip()

assert len(password) == 64
assert os.geteuid() != 0

with tempfile.TemporaryDirectory() as directory:
    path = pathlib.Path(directory) / "pgpass"

    path.write_text(
        "127.0.0.1:5432:hotspotforge:"
        f"hotspotforge_recovery:{password}\n"
    )

    path.chmod(0o600)
    os.environ["HF_DB_PASSFILE"] = str(path)

    query = (
        "SELECT * FROM "
        "cafe_recovery.logout_candidates(false);"
    )

    row = json.loads(recovery.sql(query))

    started = recovery.stamp(row["started_at"])
    updated = recovery.stamp(row["updated_at"])
    reconnect = recovery.stamp(row["reconnected_at"])

    logout = updated + (reconnect - updated) / 3
    failure = updated + (reconnect - updated) * 2 / 3

    user = row["username"]
    ip = row["client_ip"]

    def event(message, timestamp):
        return {
            "user": user,
            "ip": ip,
            "event": message,
            "time": timestamp,
            "raw": f"{user} ({ip}): {message}",
        }

    events = [
        event("logged in", started),
        event("logged out: test", logout),
        event(
            "RADIUS accounting stop request not sent: no response",
            failure
        ),
    ]

    def snapshot(active):
        return (
            active,
            events,
            recovery.now(),
            started - dt.timedelta(hours=1),
        )

    def run_engine(args, active):
        output = io.StringIO()

        with patch.object(
            recovery,
            "collect",
            side_effect=lambda: snapshot(active)
        ):
            with patch.object(
                sys,
                "argv",
                ["hotspotforge-recovery.py"] + args
            ):
                with contextlib.redirect_stdout(output):
                    recovery.main()

        result = output.getvalue()
        print(result)
        return result

    # Active customer must never be recovered.
    result = run_engine(["--apply"], {user})

    assert "NO VERIFIED LOGOUT" in result
    assert "RECOVERED:" not in result
    assert recovery.sql(query)

    print("PASS: Active customer protected")

    # Preview must not modify the database.
    result = run_engine([], set())

    assert "PREVIEW ONLY" in result
    assert "RECOVERED:" not in result
    assert recovery.sql(query)

    print("PASS: Preview made no database changes")

    # Real recovery using the Python service.
    result = run_engine(["--apply"], set())

    assert "RECOVERED:" in result
    assert "380000000" in result
    assert recovery.sql(query) == ""

    print("PASS: Python engine recovered 380 MB")

    # A second execution must not recover again.
    result = run_engine(["--apply"], set())

    assert "CANDIDATES: 0" in result
    assert "RECOVERED:" not in result

    print("PASS: Repeated engine execution is safe")

print("ALL RECOVERY ENGINE TESTS PASSED")
