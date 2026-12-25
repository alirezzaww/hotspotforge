import os
import subprocess
from pathlib import Path

from vpn_guard_policy import ensure_guard


def run(*args, payload=None):
    return subprocess.run(
        list(args),
        input=payload,
        capture_output=True,
        text=True,
        check=True,
        timeout=30
    ).stdout


def snapshot():
    return run("/usr/sbin/iptables", "-w", "5", "-S")


def restore(payload):
    run(
        "/usr/sbin/iptables-restore",
        "--wait", "5",
        "--noflush", "--test",
        payload=payload
    )

    run(
        "/usr/sbin/iptables-restore",
        "--wait", "5",
        "--noflush",
        payload=payload
    )


def main():
    if os.geteuid() != 0:
        raise RuntimeError("Root required")

    if not Path("/.dockerenv").is_file():
        raise RuntimeError("Production execution disabled")

    if os.environ.get("HF_E2E_TEST") != "1":
        raise RuntimeError("Test mode required")

    result = ensure_guard(
        snapshot,
        restore,
        os.environ["HF_ROUTER_VPN_IP"],
        os.environ["HF_RADIUS_SERVER_IP"]
    )

    print("VPN Guard:", result)


if __name__ == "__main__":
    main()
