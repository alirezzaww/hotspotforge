import datetime as dt
import importlib.util
import os
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path("/opt/hotspotforge")
sys.path.insert(0, str(ROOT / "services"))

os.environ.update({
    "HF_DB_HOST": "127.0.0.1",
    "HF_DB_PORT": "5432",
    "HF_DB_NAME": "hotspotforge",
    "HF_DB_USER": "hotspotforge_evidence",
    "HF_ROUTER_VPN_IP": "192.0.2.6",
    "HF_VPN_SYSTEMD_UNIT": "xl2tpd.service",
})

spec = importlib.util.spec_from_file_location(
    "vpn_evidence",
    ROOT / "services/hotspotforge-vpn-evidence.py"
)

service = importlib.util.module_from_spec(spec)
spec.loader.exec_module(service)

nas, unit = service.load_config()

now = dt.datetime.now(dt.timezone.utc)

connected = now - dt.timedelta(seconds=2)

event = {
    "_SYSTEMD_UNIT": unit,
    "_COMM": "pppd",
    "_EXE": "/usr/sbin/pppd",
    "MESSAGE": f"remote IP address {nas}",
    "__REALTIME_TIMESTAMP": str(
        int(connected.timestamp() * 1000000)
    ),
    "__CURSOR": "HF-EVIDENCE-INTEGRATION-001",
}

evidence = service.parse_event(event, nas, unit, now)

assert evidence is not None
assert evidence["nas"] == nas

print("PASS: Valid VPN reconnect recognized")

invalid_cases = {
    "wrong-systemd-unit": {
        "_SYSTEMD_UNIT": "unrelated.service"
    },
    "wrong-process": {
        "_COMM": "unrelated"
    },
    "wrong-executable": {
        "_EXE": "/tmp/pppd"
    },
    "wrong-NAS": {
        "MESSAGE": "remote IP address 192.0.2.99"
    },
    "unrelated-message": {
        "MESSAGE": "VPN disconnected"
    },
    "invalid-timestamp": {
        "__REALTIME_TIMESTAMP": "invalid"
    },
    "future-timestamp": {
        "__REALTIME_TIMESTAMP": str(
            int((now.timestamp() + 3600) * 1000000)
        )
    },
    "stale-timestamp": {
        "__REALTIME_TIMESTAMP": str(
            int((now.timestamp() - 27 * 3600) * 1000000)
        )
    },
    "empty-cursor": {
        "__CURSOR": ""
    },
}

for name, changes in invalid_cases.items():
    invalid = dict(event, **changes)

    assert service.parse_event(
        invalid, nas, unit, now
    ) is None, name

    print(f"PASS: Rejected {name}")

command = service.journal_command(nas, unit)

assert unit in command
assert "--follow" in command
assert "--output=json" in command
assert "--grep=^remote IP address 192\\.0\\.2\\.6$" in command

print("PASS: Journal filter matches configured NAS")

password = sys.stdin.readline().strip()

assert len(password) == 64
assert os.geteuid() != 0

with tempfile.TemporaryDirectory() as directory:
    path = pathlib.Path(directory) / "pgpass"

    path.write_text(
        "127.0.0.1:5432:hotspotforge:"
        f"hotspotforge_evidence:{password}\n"
    )

    path.chmod(0o600)

    os.environ["HF_DB_PASSFILE"] = str(path)

    service.record_evidence(evidence)

    print("PASS: Real PostgreSQL evidence insertion")

    service.record_evidence(evidence)

    print("PASS: Repeated evidence insertion completed")

    path.write_text(
        "127.0.0.1:5432:hotspotforge:"
        "hotspotforge_evidence:invalid-password\n"
    )

    try:
        service.record_evidence(evidence)
    except subprocess.CalledProcessError:
        print("PASS: Invalid database password rejected")
    else:
        raise AssertionError("Invalid password accepted")

print("ALL VPN EVIDENCE SERVICE TESTS PASSED")
