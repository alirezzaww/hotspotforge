import ipaddress
import re
from zoneinfo import ZoneInfo


SECRET_KEYS = (
    "ADMIN_WIFI_PASSWORD",
    "VPN_PASSWORD",
    "VPN_IPSEC_SECRET",
    "RADIUS_SHARED_SECRET",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def safe_text(value, name):
    require(
        isinstance(value, str)
        and re.fullmatch(r"[A-Za-z0-9 ._@+/-]+", value),
        f"Invalid characters in {name}"
    )
    return value


def validate_pool(value, interface):
    start, end = map(
        ipaddress.IPv4Address,
        value.split("-")
    )

    network = interface.network

    require(
        start in network and end in network,
        "DHCP pool outside subnet"
    )

    require(start <= end, "Invalid DHCP pool order")

    require(
        start > network.network_address
        and end < network.broadcast_address,
        "DHCP pool contains reserved address"
    )

    require(
        not start <= interface.ip <= end,
        "DHCP pool contains gateway"
    )

    return value


def validate(config, secrets):
    values = {}

    for key, value in config.items():
        if isinstance(value, str):
            values[key] = safe_text(value, key)

    mgmt = ipaddress.IPv4Interface(
        config["MGMT_GATEWAY_CIDR"]
    )

    guest = ipaddress.IPv4Interface(
        config["GUEST_GATEWAY_CIDR"]
    )

    require(
        not mgmt.network.overlaps(guest.network),
        "Management and guest networks overlap"
    )

    for interface in (mgmt, guest):
        require(
            interface.network.prefixlen <= 30
            and interface.ip not in (
                interface.network.network_address,
                interface.network.broadcast_address
            ),
            "Invalid gateway address"
        )

    for prefix, interface in (
        ("MGMT", mgmt),
        ("GUEST", guest)
    ):
        values[prefix + "_GATEWAY"] = str(interface.ip)
        values[prefix + "_SUBNET"] = str(interface.network)

        values[prefix + "_POOL"] = validate_pool(
            config[prefix + "_POOL"],
            interface
        )

    ports = config["MGMT_PORTS"]

    require(
        isinstance(ports, list) and bool(ports),
        "Management ports required"
    )

    interfaces = [
        config["WAN_INTERFACE"],
        config["WLAN_INTERFACE"],
        *ports
    ]

    for name in interfaces:
        require(
            re.fullmatch(r"[A-Za-z0-9_-]+", name),
            "Invalid interface name"
        )

    require(
        len(interfaces) == len(set(interfaces)),
        "Interface conflict"
    )

    require(
        not set(interfaces).intersection({
            "bridgeLocal",
            "bridgeGuest",
            "wlan-admin",
            "hf-vpn"
        }),
        "Reserved interface name"
    )

    values["MGMT_BRIDGE_PORTS"] = "\n".join(
        "add bridge=bridgeLocal interface=" + port
        for port in ports
    )

    dns = config["DNS_SERVERS"]

    require(
        isinstance(dns, list) and bool(dns),
        "DNS servers required"
    )

    values["DNS_SERVERS"] = ",".join(
        str(ipaddress.IPv4Address(ip))
        for ip in dns
    )

    vpn_addresses = []

    for key in (
        "VPN_SERVER",
        "ROUTER_VPN_IP",
        "RADIUS_SERVER_IP"
    ):
        address = ipaddress.IPv4Address(config[key])

        require(
            not address.is_unspecified
            and not address.is_multicast
            and not address.is_loopback,
            "Invalid VPN address"
        )

        require(
            address not in mgmt.network
            and address not in guest.network,
            "VPN address overlaps local subnet"
        )

        vpn_addresses.append(address)
        values[key] = str(address)

    require(
        len(set(vpn_addresses)) == 3,
        "VPN address conflict"
    )

    ZoneInfo(config["TIMEZONE"])

    for key in ("ADMIN_SSID", "GUEST_SSID"):
        require(
            1 <= len(config[key].encode()) <= 32,
            "Invalid SSID length"
        )

    require(
        config["ADMIN_SSID"] != config["GUEST_SSID"],
        "Admin and guest SSIDs must differ"
    )

    hostname = config["HOTSPOT_DNS_NAME"]

    require(
        len(hostname) <= 253
        and "." in hostname
        and all(
            re.fullmatch(
                r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?",
                label
            )
            for label in hostname.split(".")
        ),
        "Invalid portal hostname"
    )

    for key in SECRET_KEYS:
        value = secrets.get(key, "")

        minimum = (
            12 if key == "ADMIN_WIFI_PASSWORD"
            else 24
        )

        require(
            isinstance(value, str)
            and minimum <= len(value) <= 63
            and re.fullmatch(
                r"[A-Za-z0-9_@+.-]+", value
            ),
            f"Missing or invalid secret: {key}"
        )

        values[key] = value

    values["HOTSPOT_PROFILE"] = "hf-hotspot"

    return values
