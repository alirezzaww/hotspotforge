from pathlib import Path
from ipaddress import ip_address
import argparse
import re

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_DIR = ROOT / "radius"
OUTPUT_DIR = ROOT / "lab/generated/radius"

def valid_ip(value):
    try:
        return str(ip_address(value))
    except ValueError:
        raise argparse.ArgumentTypeError("Invalid IP address")

def render(text, values):
    placeholders = set(re.findall(r"\{\{([A-Z_]+)\}\}", text))
    missing = placeholders - values.keys()
    if missing:
        raise ValueError(f"Missing values: {sorted(missing)}")
    for key in placeholders:
        text = text.replace("{{" + key + "}}", values[key])
    if re.search(r"\{\{[^}]+\}\}", text):
        raise ValueError("Unresolved placeholders")
    return text

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--listen-ip", required=True, type=valid_ip)
    parser.add_argument("--accounting-listen-ip", required=True, type=valid_ip)
    parser.add_argument("--nas-ip", required=True, type=valid_ip)
    parser.add_argument("--packet-source-ip", required=True, type=valid_ip)
    parser.add_argument("--recovery-client-ip", required=True, type=valid_ip)
    args = parser.parse_args()

    values = {
        "RADIUS_LISTEN_IP": args.listen_ip,
        "RADIUS_ACCOUNTING_LISTEN_IP": args.accounting_listen_ip,
        "NAS_IP": args.nas_ip,
        "PACKET_SOURCE_IP": args.packet_source_ip,
        "RECOVERY_CLIENT_IP": args.recovery_client_ip,
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for name in ("auth.conf", "accounting.conf"):
        template = (TEMPLATE_DIR / f"{name}.template").read_text()
        result = render(template, values)
        (OUTPUT_DIR / name).write_text(result)
        print(f"Generated: {OUTPUT_DIR / name}")

if __name__ == "__main__":
    main()
