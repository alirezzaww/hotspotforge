import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SERVICES = (
    "hotspotforge-vpn-guard.py",
    "vpn_guard_policy.py",
    "hotspotforge-backup-retention.py",
    "hotspotforge-backup.py",
    "hotspotforge-config-backup.py",
    "hotspotforge-health-monitor.py",
    "hotspotforge-recovery-scan.py",
    "hotspotforge-recovery.py",
    "hotspotforge-vpn-evidence.py",
    "postgres_auth.py",
    "postgres_connection.py",
    "recovery_config.py",
    "router_connection.py",
)

UNITS = (
    "hotspotforge-vpn-guard.service",
    "strongswan-starter.service.d/10-hotspotforge-guard.conf",
    "xl2tpd.service.d/10-hotspotforge-guard.conf",
    "freeradius.service.d/10-hotspotforge-guard.conf",
    "hotspotforge-backup.service",
    "hotspotforge-backup.timer",
    "hotspotforge-cert-renew.service",
    "hotspotforge-cert-renew.timer",
    "hotspotforge-health-monitor.service",
    "hotspotforge-health-monitor.timer",
    "hotspotforge-recovery-scan.service",
    "hotspotforge-recovery-scan.timer",
    "hotspotforge-recovery.service",
    "hotspotforge-recovery.timer",
    "hotspotforge-vpn-evidence.service",
)

PANEL = (
    "auth.php",
    "settings.php",
    "translations.php",
    "login.php",
    "rate_limit.php",
    "cafe-pilot.php",
    "cafe-assets/print-a4.css",
    "cafe-assets/print-business.css",
    "cafe-assets/print-receipt58.css",
    "cafe-assets/print-receipt80.css",
    "cafe-assets/staff.css",
    "cafe-assets/staff.js",

)

def inventory():
    files = []

    for name in SERVICES:
        source = "services/" + name
        files.append(
            (source, "opt/hotspotforge/" + source, 0o644)
        )

    for name in UNITS:
        files.append((
            "deploy/systemd/" + name,
            "etc/systemd/system/" + name,
            0o644
        ))

    for name in PANEL:
        source = "panel/" + name
        files.append(
            (source, "opt/hotspotforge/" + source, 0o644)
        )

    files.append((
        "deploy/certificates/reload-nginx.sh",
        "opt/hotspotforge/deploy/certificates/reload-nginx.sh",
        0o755
    ))

    return files

def deploy(destination):
    destination = Path(destination)

    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Destination already exists")

    files = inventory()

    for source, target, mode in files:
        path = ROOT / source

        if not path.is_file() or path.is_symlink():
            raise ValueError("Invalid source: " + source)

        if not path.resolve().is_relative_to(ROOT):
            raise ValueError("Source outside repository")

    destination.mkdir(mode=0o700)

    try:
        for source, target, mode in files:
            path = destination / target
            path.parent.mkdir(parents=True, exist_ok=True)

            fd = os.open(
                path,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                mode
            )

            with os.fdopen(fd, "wb") as stream:
                stream.write((ROOT / source).read_bytes())

            path.chmod(mode)

            print("PASS:", target)

    except BaseException:
        shutil.rmtree(destination)
        raise

    print("Application files deployed:", len(files))
