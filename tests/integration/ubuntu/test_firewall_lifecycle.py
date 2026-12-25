import sys
import subprocess

sys.path.insert(0, "/project/installer")

from transaction import InstallationTransaction
from firewall_lifecycle import install_firewall


def run(*args):
    return subprocess.check_output(
        ["iptables", *args],
        text=True
    )


run(
    "-A", "INPUT", "-p", "tcp",
    "--dport", "22", "-j", "ACCEPT"
)

before = run("-S")

tx = InstallationTransaction()

install_firewall(
    tx,
    "192.0.2.6",
    "192.0.2.1"
)

rules = run("-S", "HF-VPN-GUARD")

assert "--dport 1701" in rules
assert "--dports 1812,1813" in rules
assert "--dport 5432" in rules
assert "--pol ipsec" in rules

print("PASS: Real kernel firewall rules")

input_rules = run("-S", "INPUT").splitlines()

assert input_rules[1] == "-A INPUT -j HF-VPN-GUARD"

print("PASS: Guard attached before existing rules")

run(
    "-C", "INPUT", "-p", "tcp",
    "--dport", "22", "-j", "ACCEPT"
)

print("PASS: Existing SSH rule preserved")

try:
    install_firewall(
        tx,
        "192.0.2.6",
        "192.0.2.1"
    )
except RuntimeError as error:
    assert str(error) == "Existing firewall chain"
else:
    raise AssertionError("Existing chain not protected")

print("PASS: Existing chain protected")

tx.rollback()

assert run("-S") == before

print("PASS: Original firewall restored")

print("ALL FIREWALL LIFECYCLE TESTS PASSED")
