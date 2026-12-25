import os
import sys
import subprocess
from pathlib import Path

assert Path("/.dockerenv").is_file()
assert os.environ.get("HF_E2E_TEST") == "1"
assert os.geteuid() == 0

sys.path.insert(0, "/project")

from services.vpn_guard_policy import (
    render_restore,
    canonical_chain,
    classify_guard,
)

ROUTER = "192.0.2.6"
SERVER = "192.0.2.1"


def run(*args, payload=None, check=True):
    return subprocess.run(
        list(args),
        input=payload,
        text=True,
        capture_output=True,
        check=check,
        timeout=30
    )


def snapshot():
    return run("iptables", "-S").stdout


def restore(payload):
    return run(
        "iptables-restore",
        "--wait", "5",
        "--noflush",
        payload=payload,
        check=False
    )


def runtime(check=True):
    return run(
        sys.executable,
        "/project/services/hotspotforge-vpn-guard.py",
        check=check
    )


expected = canonical_chain(ROUTER, SERVER)

run(
    "iptables", "-A", "INPUT",
    "-p", "tcp", "--dport", "22",
    "-j", "ACCEPT"
)

original = snapshot()

assert classify_guard(original, expected) == "absent"

payload = render_restore(ROUTER, SERVER)

invalid = payload.replace(
    "COMMIT",
    "-A HF-VPN-GUARD -j NONEXISTENT_TARGET\nCOMMIT"
)

assert restore(invalid).returncode != 0
assert snapshot() == original

print("PASS: Atomic failure leaves firewall unchanged")

result = runtime()

assert "installed" in result.stdout
assert classify_guard(snapshot(), expected) == "ready"

print("PASS: Real VPN Guard installation")

installed = snapshot()

assert "-A INPUT -p tcp -m tcp --dport 22 -j ACCEPT" in installed

print("PASS: Existing SSH rule preserved")

result = runtime()

assert "unchanged" in result.stdout
assert snapshot() == installed

print("PASS: Runtime idempotency")

assert restore(payload).returncode != 0
assert snapshot() == installed

print("PASS: Existing chain protected")

run(
    "iptables", "-A", "INPUT",
    "-j", "HF-VPN-GUARD"
)

conflicting = snapshot()

assert runtime(check=False).returncode != 0
assert snapshot() == conflicting

print("PASS: Conflict rejected without mutation")

print("ALL VPN GUARD RUNTIME TESTS PASSED")
