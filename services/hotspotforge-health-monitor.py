#!/usr/bin/env python3

"""Passive HotspotForge infrastructure monitoring."""

import datetime as dt
import ipaddress
import json
import os
import shutil
import subprocess
import time

RESULTS = []


def command(args, timeout=5):
    result = subprocess.run(
        args,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=True,
    )
    return result.stdout.strip()


def check(label, operation):
    try:
        passed = bool(operation())
    except Exception:
        passed = False

    RESULTS.append({
        "check": label,
        "passed": passed,
    })

    print(
        f"{'PASS' if passed else 'FAIL'}: {label}",
        flush=True,
    )


def unit_active(unit):
    return command([
        "systemctl", "is-active", unit
    ]) == "active"


def peer_route(nas):
    routes = json.loads(command([
        "ip", "-j", "route", "show",
        f"{nas}/32",
    ]))

    return any(
        route.get("dst") in (nas, f"{nas}/32")
        and route.get("dev", "").startswith("ppp")
        for route in routes
    )


def radius_listeners(address):
    output = command(["ss", "-H", "-lun"])

    endpoints = {
        field
        for line in output.splitlines()
        for field in line.split()
    }

    return all(
        f"{address}:{port}" in endpoints
        for port in (1812, 1813)
    )


def database_ready():
    return command([
        "pg_isready",
        "-h", "127.0.0.1",
        "-p", "5432",
        "-t", "3",
    ]) != ""


def memory_available():
    values = {}

    with open("/proc/meminfo") as stream:
        for line in stream:
            key, value = line.split(":", 1)
            values[key] = int(value.split()[0])

    return (
        values["MemAvailable"]
        / values["MemTotal"]
    )


def disk_available():
    usage = shutil.disk_usage("/")
    return usage.free / usage.total


def recent_job(unit, max_age):
    output = command([
        "systemctl", "show", unit,
        "-p", "ActiveState",
        "-p", "Result",
        "-p", "ExecMainStatus",
        "-p", "ExecMainExitTimestamp",
        "-p", "ExecMainStartTimestamp",
    ])

    values = dict(
        line.split("=", 1)
        for line in output.splitlines()
        if "=" in line
    )

    if values.get("ActiveState") == "activating":
        stamp = values.get("ExecMainStartTimestamp")
    else:
        if values.get("Result") != "success":
            return False

        if values.get("ExecMainStatus") != "0":
            return False

        stamp = values.get("ExecMainExitTimestamp")

    if not stamp:
        return False

    epoch = int(command([
        "date", "-d", stamp, "+%s"
    ]))

    age = time.time() - epoch

    return 0 <= age <= max_age


def main():
    RESULTS.clear()

    nas = str(ipaddress.IPv4Address(
        os.environ["HF_ROUTER_VPN_IP"]
    ))

    radius = str(ipaddress.IPv4Address(
        os.environ["HF_RADIUS_SERVER_IP"]
    ))

    units = [
        os.environ.get(
            "HF_IPSEC_UNIT", "strongswan-starter.service"
        ),
        os.environ.get(
            "HF_VPN_SYSTEMD_UNIT", "xl2tpd.service"
        ),
        "freeradius.service",
        "postgresql.service",
        "nginx.service",
        "php8.1-fpm.service",
        "hotspotforge-vpn-evidence.service",
        "hotspotforge-recovery.timer",
        "hotspotforge-recovery-scan.timer",
    ]

    print("=== HOTSPOTFORGE HEALTH ===")

    print(dt.datetime.now(
        dt.timezone.utc
    ).isoformat())

    for unit in units:
        check(unit, lambda u=unit: unit_active(u))

    check(
        "VPN peer route",
        lambda: peer_route(nas)
    )

    check(
        "RADIUS listeners",
        lambda: radius_listeners(radius)
    )

    check(
        "PostgreSQL readiness",
        database_ready
    )

    check(
        "Available memory >= 10%",
        lambda: memory_available() >= 0.10
    )

    check(
        "Available disk >= 15%",
        lambda: disk_available() >= 0.15
    )

    check(
        "Recent recovery execution",
        lambda: recent_job(
            "hotspotforge-recovery.service", 240
        )
    )

    check(
        "Recent scanner execution",
        lambda: recent_job(
            "hotspotforge-recovery-scan.service", 900
        )
    )

    healthy = all(
        item["passed"] for item in RESULTS
    )

    print(json.dumps({
        "healthy": healthy,
        "checks": RESULTS,
    }))

    print(
        "HEALTH: CORE CHECKS PASS"
        if healthy
        else "HEALTH: DEGRADED"
    )

    return 0 if healthy else 1


if __name__ == "__main__":
    raise SystemExit(main())
