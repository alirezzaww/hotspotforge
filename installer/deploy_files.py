import os
from pathlib import Path

FILES = (
    ("vpn/vpn/ipsec.conf",
     "etc/ipsec.conf", "root", 0o600),

    ("vpn/vpn/ipsec.secrets",
     "etc/ipsec.secrets", "root", 0o600),

    ("vpn/vpn/xl2tpd.conf",
     "etc/xl2tpd/xl2tpd.conf", "root", 0o644),

    ("vpn/vpn/options.hotspotforge",
     "etc/ppp/options.hotspotforge", "root", 0o600),

    ("vpn/vpn/chap-secrets",
     "etc/ppp/chap-secrets", "root", 0o600),

    ("vpn/firewall/vpn-guard.rules",
     "etc/hotspotforge/vpn-guard.rules", "root", 0o600),

    ("radius/clients.conf",
     "etc/freeradius/3.0/clients.conf", "freerad", 0o600),

    ("radius/sql.conf",
     "etc/freeradius/3.0/mods-available/sql",
     "freerad", 0o600),

    ("radius/queries.conf",
     "etc/freeradius/3.0/mods-config/sql/main/postgresql/queries.conf",
     "freerad", 0o600),

    ("radius/auth.conf",
     "etc/freeradius/3.0/sites-available/hotspotforge-auth",
     "freerad", 0o600),

    ("radius/accounting.conf",
     "etc/freeradius/3.0/sites-available/hotspotforge-accounting",
     "freerad", 0o600),

    ("nginx/nginx.conf",
     "etc/nginx/sites-available/hotspotforge",
     "root", 0o644),

    ("nginx/php-fpm.conf",
     "etc/php/8.1/fpm/pool.d/hotspotforge.conf",
     "root", 0o644),

    ("credentials/hotspotforge_panel.password",
     "etc/hotspotforge/secrets/hotspotforge_panel.password",
     "hotspotforge-panel", 0o600),

    ("credentials/recovery.pgpass",
     "etc/hotspotforge/secrets/recovery.pgpass",
     "hotspotforge-recovery", 0o600),

    ("credentials/evidence.pgpass",
     "etc/hotspotforge/secrets/evidence.pgpass",
     "hotspotforge-evidence", 0o600),

    ("credentials/backup.pgpass",
     "etc/hotspotforge/secrets/backup.pgpass",
     "hotspotforge-backup", 0o600),
)

def deploy_fixture(staging, destination):
    staging = Path(staging)
    destination = Path(destination)

    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Destination already exists")

    if destination.resolve().is_relative_to(staging.resolve()):
        raise ValueError("Destination inside staging")

    for source, target, owner, mode in FILES:
        path = staging / source

        if not path.is_file() or path.is_symlink():
            raise ValueError("Missing or invalid source: " + source)

        if not path.resolve().is_relative_to(staging.resolve()):
            raise ValueError("Source outside staging")

    destination.mkdir(mode=0o700)

    try:
        for source, target, owner, mode in FILES:
            path = destination / target
            path.parent.mkdir(parents=True, exist_ok=True)

            fd = os.open(
                path,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                mode
            )

            with os.fdopen(fd, "wb") as stream:
                stream.write((staging / source).read_bytes())

            path.chmod(mode)

            print("PASS:", target)

    except BaseException:
        import shutil
        shutil.rmtree(destination)
        raise

    print("PASS: VPS filesystem fixture deployed")
