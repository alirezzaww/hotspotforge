import os
import ipaddress
import subprocess
from pathlib import Path


CHAIN = "HF-VPN-GUARD"


def install_firewall(transaction, router_ip, server_ip):
    if not Path("/.dockerenv").is_file():
        raise RuntimeError("Docker required")

    if os.environ.get("HF_E2E_TEST") != "1":
        raise RuntimeError("Test mode required")

    if os.geteuid() != 0:
        raise RuntimeError("Root required")

    router = str(ipaddress.IPv4Address(router_ip))
    server = str(ipaddress.IPv4Address(server_ip))

    if router == server:
        raise ValueError("VPN addresses must differ")

    def run(*args):
        return subprocess.run(
            ["iptables", "-w", "5", *args],
            capture_output=True,
            text=True,
            check=True,
            timeout=15
        ).stdout

    before = run("-S")

    if CHAIN in before:
        raise RuntimeError("Existing firewall chain")

    rules = [
        [
            "-p", "udp", "--dport", "1701",
            "-m", "policy", "--dir", "in",
            "--pol", "ipsec", "--mode", "transport",
            "-j", "RETURN"
        ],
        [
            "-p", "udp", "--dport", "1701",
            "-j", "DROP"
        ],
        [
            "-i", "ppp+", "-s", router + "/32",
            "-d", server + "/32",
            "-p", "udp", "-m", "multiport",
            "--dports", "1812,1813",
            "-j", "RETURN"
        ],
        [
            "-p", "udp", "-m", "multiport",
            "--dports", "1812,1813",
            "-j", "DROP"
        ],
        [
            "-i", "lo", "-p", "tcp",
            "--dport", "5432", "-j", "RETURN"
        ],
        [
            "-p", "tcp", "--dport", "5432",
            "-j", "DROP"
        ],
        ["-j", "RETURN"]
    ]

    state = {
        "created": False,
        "attached": False
    }

    def apply():
        run("-N", CHAIN)
        state["created"] = True

        for rule in rules:
            run("-A", CHAIN, *rule)

        run("-I", "INPUT", "1", "-j", CHAIN)
        state["attached"] = True

        run("-C", "INPUT", "-j", CHAIN)

        for rule in rules:
            run("-C", CHAIN, *rule)

    def undo():
        if state["attached"]:
            run("-D", "INPUT", "-j", CHAIN)

        if state["created"]:
            run("-F", CHAIN)
            run("-X", CHAIN)

        if run("-S") != before:
            raise RuntimeError("Firewall rollback mismatch")

    transaction.execute(
        "VPN firewall guard",
        apply,
        undo
    )
