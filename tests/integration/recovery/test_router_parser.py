import datetime as dt
import importlib.util
import os
import pathlib
import subprocess
import sys
from unittest.mock import patch

ROOT = pathlib.Path("/opt/hotspotforge")
sys.path.insert(0, str(ROOT / "services"))

os.environ.update({
    "HF_ROUTER_HOST": "192.0.2.6",
    "HF_ROUTER_SSH_USER": "hotspotforge",
    "HF_ROUTER_TIMEZONE": "UTC",
})

spec = importlib.util.spec_from_file_location(
    "recovery",
    ROOT / "services/hotspotforge-recovery.py"
)

recovery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recovery)

observed = dt.datetime(
    2026, 12, 24, 12, 0, 0,
    tzinfo=dt.timezone.utc
)

raw = """BEGIN-P62
CLOCK|dec/24/2026|12:00:00
UPTIME|01:00:00
N1|0
LOG|11:55:00|CF98000001 (192.168.90.10): logged in
LOG|11:58:00|CF98000001 (192.168.90.10): logged out: test
LOG|11:58:01|CF98000001 (192.168.90.10): RADIUS accounting stop request not sent: no response
N2|0
CLOCK_END|dec/24/2026|12:00:00
END-P62
"""

def collect(response):
    with patch.object(
        recovery, "now", return_value=observed
    ):
        with patch.object(
            recovery.subprocess,
            "run",
            return_value=subprocess.CompletedProcess(
                args=["ssh"],
                returncode=0,
                stdout=response
            )
        ) as mocked:
            result = recovery.collect()

            assert mocked.call_count == 1
            assert mocked.call_args.args[0][0] == "ssh"

            return result

active, events, timestamp, boot = collect(raw)

assert active == set()
assert len(events) == 3
assert timestamp == observed
assert boot == observed - dt.timedelta(hours=1)

assert events[0]["event"] == "logged in"
assert events[0]["user"] == "CF98000001"
assert events[0]["ip"] == "192.168.90.10"

print("PASS: Raw RouterOS response parsed")
print("PASS: Router clock and uptime parsed")
print("PASS: Login and logout events extracted")

row = {
    "username": "CF98000001",
    "client_ip": "192.168.90.10",
    "started_at": "2026-12-24T11:55:00+00:00",
    "updated_at": "2026-12-24T11:57:00+00:00",
    "reconnected_at": "2026-12-24T11:59:00+00:00",
}

assert recovery.proof(row, collect(raw)) is not None

print("PASS: Parsed evidence accepted by proof engine")

active_raw = raw.replace(
    "N2|0",
    "N2|1\nA2|CF98000001"
)

snapshot = collect(active_raw)

assert "CF98000001" in snapshot[0]
assert recovery.proof(row, snapshot) is None

print("PASS: Active customer detected in second snapshot")

invalid_cases = {
    "missing-end-marker":
        raw.replace("END-P62\n", ""),
    "inconsistent-active-count":
        raw.replace("N1|0", "N1|1"),
    "incorrect-router-clock":
        raw.replace("12:00:00", "12:10:00"),
    "invalid-uptime":
        raw.replace("UPTIME|01:00:00", "UPTIME|invalid"),
    "duplicate-clock":
        raw.replace(
            "UPTIME|01:00:00",
            "CLOCK|dec/24/2026|12:00:00\nUPTIME|01:00:00"
        ),
}

for name, response in invalid_cases.items():
    try:
        collect(response)
    except (RuntimeError, ValueError):
        print(f"PASS: Rejected {name}")
    else:
        raise AssertionError(
            f"Unsafe response accepted: {name}"
        )

missing_failure = "\n".join(
    line for line in raw.splitlines()
    if "accounting stop request not sent" not in line
) + "\n"

assert recovery.proof(
    row, collect(missing_failure)
) is None

print("PASS: Missing accounting failure evidence rejected")

print("ALL ROUTEROS PARSER TESTS PASSED")
