import ipaddress


CHAIN = "HF-VPN-GUARD"


def build_rules(router_ip, server_ip):
    router = str(ipaddress.IPv4Address(router_ip))
    server = str(ipaddress.IPv4Address(server_ip))

    if router == server:
        raise ValueError("VPN addresses must differ")

    return [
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


def render_restore(router_ip, server_ip):
    rules = build_rules(router_ip, server_ip)

    lines = [
        "*filter",
        "-N " + CHAIN,
    ]

    for rule in rules:
        lines.append(
            "-A " + CHAIN + " " + " ".join(rule)
        )

    lines.append("-I INPUT 1 -j " + CHAIN)
    lines.append("COMMIT")

    return "\n".join(lines) + "\n"


def classify_guard(snapshot, expected_chain):
    lines = snapshot.splitlines()

    declaration = "-N " + CHAIN
    jump = "-A INPUT -j " + CHAIN

    references = [
        line for line in lines
        if CHAIN in line.split()
    ]

    if not references:
        return "absent"

    if lines.count(declaration) != 1:
        return "conflict"

    input_rules = [
        line for line in lines
        if line.startswith("-A INPUT ")
    ]

    if not input_rules or input_rules[0] != jump:
        return "conflict"

    if lines.count(jump) != 1:
        return "conflict"

    chain_rules = [
        line for line in lines
        if line.startswith("-A " + CHAIN + " ")
    ]

    if chain_rules != expected_chain:
        return "conflict"

    if len(references) != len(expected_chain) + 2:
        return "conflict"

    return "ready"


def canonical_chain(router_ip, server_ip):
    router = str(ipaddress.IPv4Address(router_ip))
    server = str(ipaddress.IPv4Address(server_ip))

    build_rules(router, server)

    prefix = "-A " + CHAIN + " "

    return [
        prefix + "-p udp -m udp --dport 1701 "
        "-m policy --dir in --pol ipsec --mode transport -j RETURN",

        prefix + "-p udp -m udp --dport 1701 -j DROP",

        prefix + "-s " + router + "/32 -d " + server + "/32 "
        "-i ppp+ -p udp -m multiport --dports 1812,1813 -j RETURN",

        prefix + "-p udp -m multiport --dports 1812,1813 -j DROP",

        prefix + "-i lo -p tcp -m tcp --dport 5432 -j RETURN",

        prefix + "-p tcp -m tcp --dport 5432 -j DROP",

        prefix + "-j RETURN"
    ]


def ensure_guard(snapshot, restore, router_ip, server_ip):
    expected = canonical_chain(router_ip, server_ip)

    state = classify_guard(snapshot(), expected)

    if state == "ready":
        return "unchanged"

    if state != "absent":
        raise RuntimeError("Conflicting VPN firewall guard")

    restore(render_restore(router_ip, server_ip))

    if classify_guard(snapshot(), expected) != "ready":
        raise RuntimeError("VPN firewall verification failed")

    return "installed"
