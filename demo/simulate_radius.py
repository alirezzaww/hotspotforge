import os
import re
import time
import subprocess
from pathlib import Path

assert Path("/.dockerenv").exists()
assert os.environ.get("HF_DEMO") == "1"
assert os.geteuid() == 0

os.umask(0o077)

def sql(query):
    return subprocess.check_output([
        "runuser", "-u", "postgres", "--",
        "psql", "-XAt", "-v", "ON_ERROR_STOP=1",
        "-d", "hotspotforge", "-c", query
    ], text=True).strip()

import argparse
import secrets
import tempfile
import atexit

parser = argparse.ArgumentParser(
    description="HotspotForge local RADIUS simulator"
)
parser.add_argument("username")
args = parser.parse_args()

username = args.username

if not re.fullmatch(r"CF[0-9]{8}", username):
    parser.error("Expected a voucher username such as CF12345678")

metadata = sql(f"""
SELECT v.quota_bytes, p.duration_seconds,
       p.upload_bps, p.download_bps
FROM cafe_core.vouchers v
JOIN cafe_core.plans p ON p.profile = v.profile
JOIN cafe_radius.admitted_vouchers a ON a.username = v.username
WHERE v.username = '{username}'
AND v.enabled
AND v.activated_at IS NULL
AND v.expires_at IS NULL
AND v.source_capture_id IS NULL
AND NOT EXISTS (
    SELECT 1 FROM cafe_accounting.radacct r
    WHERE r.username = v.username
)
AND NOT EXISTS (
    SELECT 1 FROM cafe_radius.quota_grants g
    WHERE g.username = v.username
)
""")

if not metadata:
    parser.error("Select a fresh, enabled, unused demo voucher")

quota, duration, upload, download = map(int, metadata.split("|"))

assert 0 < quota <= 4294967295
assert duration > 10

uploaded = quota // 10
downloaded = quota // 5
consumed = uploaded + downloaded
remaining = quota - consumed

session_id = "80" + secrets.token_hex(3)
reconnect_id = "80" + secrets.token_hex(3)
duplicate_id = "80" + secrets.token_hex(3)

assert len({session_id, reconnect_id, duplicate_id}) == 3

print(f"Voucher: {username}")
print(f"Quota: {quota} bytes")
print(f"Duration: {duration} seconds")

password = sql(
    "SELECT secret FROM cafe_radius.credentials "
    f"WHERE username = '{username}'"
)

assert re.fullmatch(r"[A-Za-z0-9]+", password)

clients = Path("/etc/freeradius/3.0/clients.conf")
config = clients.read_text()

secret = re.search(
    r'(?m)^\s*secret\s*=\s*"([^"]+)"',
    config
)

assert secret, "Missing RADIUS secret"

secret_dir = tempfile.TemporaryDirectory(prefix="hf-radius-")
atexit.register(secret_dir.cleanup)
secret_file = Path(secret_dir.name) / "secret"
secret_file.write_text(secret.group(1) + "\n")
secret_file.chmod(0o600)

def send(packet, kind):
    port = 1812 if kind == "auth" else 1813

    result = subprocess.run([
        "radclient", "-x", "-r", "1", "-t", "5",
        "-S", str(secret_file),
        f"127.0.0.1:{port}", kind
    ], input=packet, text=True, capture_output=True)

    return result.stdout + result.stderr

def auth(session, mac="02:00:00:00:00:01"):
    return send(f'''
User-Name = "{username}"
User-Password = "{password}"
NAS-IP-Address = 192.0.2.6
NAS-Port = 1
NAS-Port-Type = Wireless-802.11
Acct-Session-Id = "{session}"
Calling-Station-Id = "{mac}"
Message-Authenticator = 0x00
''', "auth")

reply = auth(session_id)

assert "Received Access-Accept" in reply
assert f"Mikrotik-Total-Limit = {quota}" in reply
assert "Port-Limit = 1" in reply

assert re.search(
    r'Mikrotik-Rate-Limit = "(2M/5M|2000000/5000000)"',
    reply
)

match = re.search(r"Class = (0x[0-9a-fA-F]+)", reply)
assert match

class_value = match.group(1)

deadline_query = (
    "SELECT activated_at, expires_at "
    "FROM cafe_core.vouchers "
    f"WHERE username = '{username}'"
)

deadline = sql(deadline_query)

print("PASS: Dynamic voucher authentication")

def accounting(
    status, seconds, uploaded, downloaded,
    sid=None, grant_class=None
):
    sid = session_id if sid is None else sid
    grant_class = class_value if grant_class is None else grant_class
    packet = f'''
User-Name = "{username}"
NAS-IP-Address = 192.0.2.6
NAS-Port = 1
NAS-Port-Type = Wireless-802.11
Acct-Session-Id = "{sid}"
Calling-Station-Id = "02:00:00:00:00:01"
Called-Station-Id = "02:00:00:00:00:FF"
Framed-IP-Address = 192.168.90.10
Acct-Status-Type = {status}
Acct-Session-Time = {seconds}
Acct-Input-Octets = {uploaded}
Acct-Output-Octets = {downloaded}
Acct-Input-Gigawords = 0
Acct-Output-Gigawords = 0
Acct-Delay-Time = 0
Acct-Authentic = RADIUS
Class = {grant_class}
Message-Authenticator = 0x00
'''

    if status == "Stop":
        packet += "Acct-Terminate-Cause = User-Request\n"

    assert "Received Accounting-Response" in send(
        packet, "acct"
    ), status

    print("PASS: Accounting", status, flush=True)

accounting("Start", 0, 0, 0)

time.sleep(2)

accounting("Interim-Update", 2, uploaded, downloaded)

time.sleep(2)

accounting("Stop", 4, uploaded, downloaded)

status = sql(f"""
SELECT used_bytes, remaining_bytes,
       open_sessions, invalid_sessions, session_count
FROM cafe_core.voucher_quota_status
WHERE username = '{username}'
""")

assert status == f"{consumed}|{remaining}|0|0|1"

assert sql(f"""
SELECT count(*)
FROM cafe_accounting.radacct
WHERE username = '{username}'
AND acctsessionid = '{session_id}'
AND acctinputoctets = {uploaded}
AND acctoutputoctets = {downloaded}
AND acctstoptime IS NOT NULL
AND acctterminatecause = 'User-Request'
""") == "1"

assert sql(f"""
SELECT EXTRACT(EPOCH FROM expires_at - activated_at)::bigint
FROM cafe_core.vouchers
WHERE username = '{username}'
""") == str(duration)

print("PASS: Accounting counters and quota verified")
print("PASS: Original voucher duration verified")

reply = auth(reconnect_id)

assert "Received Access-Accept" in reply
assert f"Mikrotik-Total-Limit = {remaining}" in reply

timeout = re.search(r"Session-Timeout = (\d+)", reply)

assert timeout
assert 0 < int(timeout.group(1)) < duration

assert sql(deadline_query) == deadline

print("PASS: Reconnection preserves quota and deadline")

reconnect_class = re.search(
    r"Class = (0x[0-9a-fA-F]+)", reply
)
assert reconnect_class

duplicate = auth(duplicate_id, "02:00:00:00:00:02")

assert "Received Access-Reject" in duplicate
assert sql(deadline_query) == deadline

print("PASS: Duplicate session rejected")

grants = sql(f"""
SELECT count(*),
       count(*) FILTER (
           WHERE closed_at IS NOT NULL
           AND granted_bytes = {quota}
           AND acctuniqueid IS NOT NULL
       ),
       count(*) FILTER (
           WHERE closed_at IS NULL
           AND granted_bytes = {remaining}
       )
FROM cafe_radius.quota_grants
WHERE username = '{username}'
""")

assert grants == "2|1|1", grants

print("PASS: Historical and current grants verified")
accounting(
    "Start", 0, 0, 0,
    sid=reconnect_id,
    grant_class=reconnect_class.group(1)
)

time.sleep(1)

accounting(
    "Stop", 1, 0, 0,
    sid=reconnect_id,
    grant_class=reconnect_class.group(1)
)

final_status = sql(f"""
SELECT used_bytes, remaining_bytes,
       open_sessions, invalid_sessions, session_count
FROM cafe_core.voucher_quota_status
WHERE username = '{username}'
""")

assert final_status == f"{consumed}|{remaining}|0|0|2"

assert sql(f"""
SELECT count(*)
FROM cafe_radius.quota_grants
WHERE username = '{username}'
AND closed_at IS NULL
""") == "0"

assert sql(deadline_query) == deadline

print("PASS: Reconnection session closed")
print("PASS: No open quota grants")
print(f"Remaining quota: {remaining} bytes")
print("ALL RADIUS E2E TESTS PASSED")
