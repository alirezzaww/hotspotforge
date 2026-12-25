import os
import re
import time
import subprocess
from pathlib import Path

assert Path("/.dockerenv").exists()
assert os.environ.get("HF_E2E_TEST") == "1"
assert os.geteuid() == 0

os.umask(0o077)

def sql(query):
    return subprocess.check_output([
        "runuser", "-u", "postgres", "--",
        "psql", "-XAt", "-v", "ON_ERROR_STOP=1",
        "-d", "hotspotforge", "-c", query
    ], text=True).strip()

username = sql(
    "SELECT username FROM cafe_core.vouchers"
)

assert re.fullmatch(r"CF[0-9]{8}", username)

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

secret_file = Path("/tmp/hf-radius-secret")
secret_file.write_text(secret.group(1) + "\n")
secret_file.chmod(0o600)

updated, count = re.subn(
    r"(?m)^(\s*ipaddr\s*=\s*)192\.0\.2\.6\s*$",
    r"\g<1>127.0.0.1",
    config
)

assert count == 1

clients.write_text(updated)

with open("/tmp/hf-radius-validation.log", "w") as log:
    subprocess.run(
        ["freeradius", "-C"],
        stdout=log, stderr=log, check=True
    )

subprocess.run(
    ["pkill", "-TERM", "-x", "freeradius"],
    check=True
)

time.sleep(2)

subprocess.run(["freeradius"], check=True)

time.sleep(2)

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

reply = auth("80100001")

assert "Received Access-Accept" in reply
assert "Mikrotik-Total-Limit = 500000000" in reply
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

def accounting(status, seconds, uploaded, downloaded):
    packet = f'''
User-Name = "{username}"
NAS-IP-Address = 192.0.2.6
NAS-Port = 1
NAS-Port-Type = Wireless-802.11
Acct-Session-Id = "80100001"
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
Class = {class_value}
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

accounting("Interim-Update", 2, 40000000, 80000000)

time.sleep(2)

accounting("Stop", 4, 40000000, 80000000)

verification = Path(
    "tests/integration/freeradius/verify_accounting.sql"
).read_text().replace("CF97000001", username)

subprocess.run([
    "runuser", "-u", "postgres", "--",
    "psql", "-X", "-v", "ON_ERROR_STOP=1",
    "-d", "hotspotforge"
], input=verification, text=True, check=True)

reply = auth("80100007")

assert "Received Access-Accept" in reply
assert "Mikrotik-Total-Limit = 380000000" in reply

timeout = re.search(r"Session-Timeout = (\d+)", reply)

assert timeout
assert 0 < int(timeout.group(1)) < 3600

assert sql(deadline_query) == deadline

print("PASS: Reconnection preserves quota and deadline")

duplicate = auth("80100008", "02:00:00:00:00:02")

assert "Received Access-Reject" in duplicate
assert sql(deadline_query) == deadline

print("PASS: Duplicate session rejected")

grants = sql(f"""
SELECT count(*),
       count(*) FILTER (
           WHERE closed_at IS NOT NULL
           AND granted_bytes = 500000000
           AND acctuniqueid IS NOT NULL
       ),
       count(*) FILTER (
           WHERE closed_at IS NULL
           AND granted_bytes = 380000000
       )
FROM cafe_radius.quota_grants
WHERE username = '{username}'
""")

assert grants == "2|1|1", grants

print("PASS: Historical and current grants verified")
print("ALL RADIUS E2E TESTS PASSED")
