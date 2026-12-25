import os
import sys
import socket
import subprocess
from pathlib import Path

sys.path.insert(0, "/project/installer")

from transaction import InstallationTransaction
from firewall_lifecycle import install_firewall

assert Path("/.dockerenv").is_file()
assert os.environ.get("HF_E2E_TEST") == "1"
assert os.geteuid() == 0


def run(*args):
    return subprocess.check_output(
        args, text=True, timeout=15
    )


run("ip", "netns", "add", "hf-client")

run(
    "ip", "link", "add", "hf-server",
    "type", "veth", "peer", "name", "hf-client"
)

run("ip", "link", "set", "hf-client", "netns", "hf-client")

run("ip", "addr", "add", "192.0.2.1/24", "dev", "hf-server")
run("ip", "link", "set", "hf-server", "up")

run(
    "ip", "-n", "hf-client", "addr", "add",
    "192.0.2.6/24", "dev", "hf-client"
)

run("ip", "-n", "hf-client", "link", "set", "hf-client", "up")


def probe(port, expected):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver:
        receiver.bind(("192.0.2.1", port))
        receiver.settimeout(1)

        run(
            "ip", "netns", "exec", "hf-client",
            "python3", "-c",
            "import socket,sys;"
            "s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);"
            "s.sendto(b'probe',('192.0.2.1',int(sys.argv[1])))",
            str(port)
        )

        try:
            data, address = receiver.recvfrom(1024)
            received = data == b"probe"
        except socket.timeout:
            received = False

        assert received == expected, f"Unexpected UDP result: {port}"

        print(
            "PASS: UDP", port,
            "allowed" if expected else "blocked"
        )


ports = (1701, 1812, 1813, 9999)

for port in ports:
    probe(port, True)

tx = InstallationTransaction()

try:
    install_firewall(tx, "192.0.2.6", "192.0.2.1")

    for port in (1701, 1812, 1813):
        probe(port, False)

    probe(9999, True)

finally:
    if tx.state == "open":
        tx.rollback()

for port in ports:
    probe(port, True)

print("ALL FIREWALL TRAFFIC TESTS PASSED")
