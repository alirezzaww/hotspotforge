#!/usr/bin/env python3

"""Collect trusted L2TP reconnect evidence from systemd journal."""

import datetime as dt
import ipaddress
import json
import os
import re
import subprocess

from postgres_connection import connection_args
from postgres_auth import authentication_env

UTC = dt.timezone.utc

SQL = """
INSERT INTO cafe_recovery.vpn_reconnect_evidence
    (nas_ip, connected_at, journal_cursor)
VALUES
    (:'nas'::inet, :'connected'::timestamptz, :'cursor')
ON CONFLICT DO NOTHING;
"""


def load_config():
    nas = ipaddress.IPv4Address(
        os.environ["HF_ROUTER_VPN_IP"]
    )

    if nas.is_unspecified or nas.is_multicast:
        raise ValueError("Invalid NAS address")

    unit = os.environ.get(
        "HF_VPN_SYSTEMD_UNIT", "xl2tpd.service"
    )

    if not re.fullmatch(
        r"[A-Za-z0-9_.@-]+\.service", unit
    ):
        raise ValueError("Invalid systemd unit")

    if os.environ.get("HF_DB_USER") != "hotspotforge_evidence":
        raise ValueError("Dedicated evidence database user required")

    return str(nas), unit


def is_evidence(event, nas, unit):
    if not isinstance(event, dict):
        return False

    return (
        event.get("_SYSTEMD_UNIT") == unit
        and event.get("_COMM") == "pppd"
        and event.get("_EXE") == "/usr/sbin/pppd"
        and event.get("MESSAGE") == f"remote IP address {nas}"
    )


def parse_event(event, nas, unit, now=None):
    if not is_evidence(event, nas, unit):
        return None

    now = now or dt.datetime.now(UTC)

    try:
        micros = int(event["__REALTIME_TIMESTAMP"])

        connected = (
            dt.datetime(1970, 1, 1, tzinfo=UTC)
            + dt.timedelta(microseconds=micros)
        )

        cursor = event["__CURSOR"]

    except (KeyError, ValueError, TypeError, OverflowError):
        return None

    if not isinstance(cursor, str):
        return None

    if not cursor or len(cursor) > 4096:
        return None

    if any(ord(c) < 33 or ord(c) > 126 for c in cursor):
        return None

    if connected > now:
        return None

    if connected < now - dt.timedelta(hours=26):
        return None

    return {
        "nas": nas,
        "connected": connected.isoformat(),
        "cursor": cursor,
    }


def journal_command(nas, unit):
    pattern = (
        "^remote IP address "
        + re.escape(nas)
        + "$"
    )

    return [
        "/usr/bin/journalctl",
        "-u", unit,
        "--since", "26 hours ago",
        "--lines=all",
        "--follow",
        "--no-pager",
        "--output=json",
        "--grep=" + pattern,
    ]


def record_evidence(evidence):
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("PG")
    }

    env.update(authentication_env())

    env.update({
        "PGCONNECT_TIMEOUT": "5",
        "PGOPTIONS": (
            "-c statement_timeout=5000 "
            "-c lock_timeout=1500"
        ),
    })

    command = [
        "/usr/bin/psql",
        "-X", "-w", "-q",
        "-v", "ON_ERROR_STOP=1",
    ] + connection_args()

    for key in ("nas", "connected", "cursor"):
        command.extend([
            "-v", f"{key}={evidence[key]}"
        ])

    subprocess.run(
        command,
        input=SQL,
        text=True,
        env=env,
        check=True,
        timeout=12,
    )


def main():
    nas, unit = load_config()

    authentication_env()

    print(
        "HotspotForge VPN evidence collector started",
        flush=True
    )

    with subprocess.Popen(
        journal_command(nas, unit),
        stdout=subprocess.PIPE,
        text=True,
    ) as journal:

        try:
            for line in journal.stdout:
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    print(
                        "Invalid journal entry ignored",
                        flush=True
                    )
                    continue

                evidence = parse_event(
                    event, nas, unit
                )

                if evidence is None:
                    continue

                record_evidence(evidence)

                print(
                    "VPN evidence processed:",
                    evidence["connected"],
                    flush=True
                )
        finally:
            if journal.poll() is None:
                journal.terminate()

                try:
                    journal.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    journal.kill()
                    journal.wait()

    raise SystemExit("Journal stream ended")


if __name__ == "__main__":
    main()
