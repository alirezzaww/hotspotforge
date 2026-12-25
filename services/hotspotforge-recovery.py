#!/usr/bin/python3

from postgres_connection import connection_args
from postgres_auth import authentication_env
from router_connection import ssh_command
from recovery_config import load_config
import argparse
import datetime as dt
import json
import os
import re
import subprocess
from zoneinfo import ZoneInfo

TZ = ZoneInfo(os.environ.get("HF_ROUTER_TIMEZONE", "UTC"))
UTC = dt.timezone.utc



def now():
    return dt.datetime.now(UTC)

def stamp(s):
    return dt.datetime.fromisoformat(s).astimezone(UTC)

def sql(query, variables=None):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("PG")}
    env.update(authentication_env())

    env.update(
        PGREQUIREPEER="postgres",
        PGCONNECT_TIMEOUT="5",
        PGOPTIONS="-c statement_timeout=5000 -c lock_timeout=1500"
    )

    cmd = ['/usr/bin/psql', '-X', '-w', '-qAt', '-v', 'ON_ERROR_STOP=1'] + connection_args()

    for k, v in (variables or {}).items():
        cmd += ["-v", f"{k}={v}"]

    result = subprocess.run(
        cmd, input=query, env=env, text=True,
        stdout=subprocess.PIPE,
        check=True, timeout=12
    )
    return result.stdout.strip()


def collect():
    command = r'''
{
:put "BEGIN-P62";
:put ("CLOCK|" . [/system clock get date] . "|" . [/system clock get time]);
:put ("UPTIME|" . [/system resource get uptime]);
:local a [/ip hotspot active find];
:put ("N1|" . [:len $a]);
:foreach x in=$a do={
    :put ("A1|" . [/ip hotspot active get $x user])
};
:foreach l in=[/log find where topics~"hotspot" and message~"^CF"] do={
    :put ("LOG|" . [/log get $l time] . "|" . [/log get $l message])
};
:local b [/ip hotspot active find];
:put ("N2|" . [:len $b]);
:foreach x in=$b do={
    :put ("A2|" . [/ip hotspot active get $x user])
};
:put ("CLOCK_END|" . [/system clock get date] . "|" . [/system clock get time]);
:put "END-P62";
}
'''

    command = " ".join(
        line.strip()
        for line in command.splitlines()
        if line.strip()
    )

    before = now()

    result = subprocess.run(ssh_command(command), text=True, stdout=subprocess.PIPE,
       check=True, timeout=25)

    observed = now()
    lines = [
        line.strip()
        for line in result.stdout.splitlines()
        if line.strip()
    ]

    if not lines or lines[0] != "BEGIN-P62" or lines[-1] != "END-P62":
        raise RuntimeError(
            "Incomplete router snapshot: invalid boundary markers"
        )

    def get(prefix):
        values = [x[len(prefix):] for x in lines
                  if x.startswith(prefix)]
        if len(values) != 1:
            raise RuntimeError("Missing or duplicate " + prefix)
        return values[0]

    def clock(value):
        return dt.datetime.strptime(
            value, "%b/%d/%Y|%H:%M:%S"
        ).replace(tzinfo=TZ)

    start = clock(get("CLOCK|"))
    end = clock(get("CLOCK_END|"))

    margin = dt.timedelta(seconds=5)

    if not before - margin <= start <= end <= observed + margin:
        raise RuntimeError("Router clock mismatch")

    if start.date() != end.date():
        raise RuntimeError("Snapshot crosses midnight")

    m = re.fullmatch(
        r"(?:(\d+)w)?(?:(\d+)d)?(\d+):(\d+):(\d+)",
        get("UPTIME|")
    )

    if not m:
        raise RuntimeError("Unknown uptime format")

    w, d, h, mi, s = [int(x or 0) for x in m.groups()]
    boot = start - dt.timedelta(
        weeks=w, days=d, hours=h, minutes=mi, seconds=s
    )

    active = set()

    for n in (1, 2):
        members = [x[3:] for x in lines
                   if x.startswith(f"A{n}|")]

        if len(members) != int(get(f"N{n}|")):
            raise RuntimeError("Incomplete active-session list")

        active.update(members)

    events = []

    for line in lines:
        if not line.startswith("LOG|"):
            continue

        _, t, msg = line.split("|", 2)

        match = re.fullmatch(
            r"(CF[0-9]{8}) \(([0-9.]+)\): (.*)", msg
        )
        if not match:
            continue

        user, ip, event = match.groups()

        if not (
            event == "logged in"
            or event.startswith("logged out:")
            or event == "RADIUS accounting stop request not sent: no response"
        ):
            continue

        if re.fullmatch(r"\d\d:\d\d:\d\d", t):
            at = dt.datetime.combine(
                start.date(), dt.time.fromisoformat(t), TZ
            )
        elif re.fullmatch(r"[a-z]{3}/\d\d \d\d:\d\d:\d\d", t):
            at = dt.datetime.strptime(
                f"{start.year}/{t}", "%Y/%b/%d %H:%M:%S"
            ).replace(tzinfo=TZ)
            if at > end + margin:
                at = at.replace(year=at.year - 1)
        else:
            at = dt.datetime.strptime(
                t, "%b/%d/%Y %H:%M:%S"
            ).replace(tzinfo=TZ)

        if boot - margin <= at <= end + margin:
            events.append({
                "user": user, "ip": ip, "event": event,
                "time": at.astimezone(UTC), "raw": line
            })

    return active, events, observed, boot


def proof(row, snapshot):
    active, events, observed, boot = snapshot

    user = row["username"]
    ip = row["client_ip"]

    if user in active:
        return None

    started = stamp(row["started_at"])
    updated = stamp(row["updated_at"])
    reconnect = stamp(row["reconnected_at"])

    if started < boot - dt.timedelta(seconds=5):
        return None

    events = [e for e in events if e["user"] == user]

    logins = [
        i for i, e in enumerate(events)
        if e["event"] == "logged in"
        and e["ip"] == ip
        and abs((e["time"] - started).total_seconds()) <= 5
    ]

    if len(logins) != 1:
        return None

    index = logins[0]
    later = events[index + 1:]

    if any(e["event"] == "logged in" for e in later):
        return None

    exits = [
        e for e in later
        if e["ip"] == ip
        and e["event"].startswith("logged out:")
        and updated <= e["time"] < reconnect
    ]

    if len(exits) != 1:
        return None

    logout = exits[0]

    failures = [
        e for e in later
        if e["ip"] == ip
        and e["event"] ==
            "RADIUS accounting stop request not sent: no response"
        and logout["time"] <= e["time"] < reconnect
        and (e["time"] - logout["time"]).total_seconds() <= 15
    ]

    if len(failures) != 1:
        return None

    return {
        "complete": True,
        "active_count": 0,
        "observed_at": observed.isoformat(),
        "login_at": events[index]["time"].isoformat(),
        "logout_at": logout["time"].isoformat(),
        "stop_failure_at": failures[0]["time"].isoformat(),
        "login_log": events[index]["raw"],
        "logout_log": logout["raw"],
        "stop_failure_log": failures[0]["raw"]
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview-expired", action="store_true")
    parser.add_argument("--only")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    config = load_config()

    if args.apply and not config.apply_enabled:
        parser.error(
            "Recovery apply requires HF_RECOVERY_APPLY=true"
        )

    if args.apply and args.preview_expired:
        parser.error("Cannot apply recovery to expired vouchers")

    include = "true" if args.preview_expired else "false"

    output = sql(
        f"SELECT * FROM cafe_recovery.logout_candidates({include});"
    )

    rows = [json.loads(x) for x in output.splitlines() if x]

    if args.only:
        rows = [r for r in rows if r["username"] == args.only]

    print("CANDIDATES:", len(rows), flush=True)

    if not rows:
        return

    snapshot = collect()

    for row in rows:
        evidence = proof(row, snapshot)

        if evidence is None:
            print("NO VERIFIED LOGOUT:", row["username"])
            continue

        print("VERIFIED LOGOUT:", row["username"])
        print(json.dumps(evidence, ensure_ascii=False))

        if row["expired"]:
            print("EXPIRED: NO CHANGE")
        elif args.apply:
            if stamp(row["expires_at"]) <= now():
                print("EXPIRED DURING CHECK: NO CHANGE")
                continue

            remaining = sql(
                """
                SELECT cafe_recovery.resolve_verified_logout(
                    :'id'::bigint,
                    :'uniqueid'::text,
                    :'updated'::timestamptz,
                    :'client_ip'::inet,
                    :'login'::timestamptz,
                    :'logout'::timestamptz,
                    :'failure'::timestamptz,
                    :'reconnect'::timestamptz,
                    :'observed'::timestamptz,
                    :'evidence'::jsonb
                );
                """,
                {
                    "id": row["radacctid"],
                    "uniqueid": row["acctuniqueid"],
                    "updated": row["updated_at"],
                    "client_ip": row["client_ip"],
                    "login": evidence["login_at"],
                    "logout": evidence["logout_at"],
                    "failure": evidence["stop_failure_at"],
                    "reconnect": row["reconnected_at"],
                    "observed": evidence["observed_at"],
                    "evidence": json.dumps(evidence)
                }
            )

            print("RECOVERED:", row["username"],
                  "remaining_bytes:", remaining, flush=True)
        else:
            print("PREVIEW ONLY: ELIGIBLE FOR RECOVERY")

    if args.apply:
        print("RECOVERY PASS COMPLETE")
    else:
        print("NO DATABASE CHANGES PERFORMED")


if __name__ == "__main__":
    main()
