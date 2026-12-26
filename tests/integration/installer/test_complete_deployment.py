import os
import sys
import json
import secrets
import tempfile
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

sys.path.insert(0, str(ROOT / "installer"))

from build_deployment import build

with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    staging = work / "staging"
    destination = work / "deployment"

    env = os.environ.copy()

    for name in (
        "ADMIN_WIFI_PASSWORD",
        "VPN_PASSWORD",
        "VPN_IPSEC_SECRET",
        "RADIUS_SHARED_SECRET"
    ):
        env["HF_" + name] = secrets.token_hex(24)

    subprocess.run([
        sys.executable,
        str(ROOT / "installer/stage.py"),
        "--config",
        str(ROOT / "routeros/config.example.json"),
        "--output", str(staging),
        "--queries", "/tmp/hf-queries.conf",
        "--hostname", "panel.example.invalid",
        "--certificate", "/etc/ssl/hotspotforge.pem",
        "--private-key", "/etc/ssl/hotspotforge.key"
    ], env=env, cwd=ROOT, check=True)

    password = secrets.token_hex(24)

    build(staging, destination, password)

    manifest = json.loads(
        (destination / "deployment-manifest.json").read_text()
    )

    assert len(manifest) == 67

    for target, info in manifest.items():
        path = destination / target

        assert path.is_file()
        assert not path.is_symlink()

        assert path.stat().st_mode & 0o777 == int(
            info["mode"], 8
        )

    actual = {
        str(path.relative_to(destination))
        for path in destination.rglob("*")
        if path.is_file()
    }

    assert actual == (
        set(manifest) | {"deployment-manifest.json"}
    )

    print("PASS: All 67 managed files verified")
    print("PASS: Deployment inventory complete")

    admin = destination / "etc/hotspotforge/secrets/admin.hash"

    assert password not in admin.read_text()

    try:
        build(staging, destination, password)
    except FileExistsError:
        print("PASS: Existing deployment protected")
    else:
        raise AssertionError("Overwrite allowed")

    try:
        build(staging, work / "failed", "short")
    except ValueError:
        print("PASS: Invalid admin password rejected")
    else:
        raise AssertionError("Invalid password accepted")

    assert not (work / "failed").exists()
    assert not list(work.glob(".hf-build-*"))

    print("PASS: Complete deployment rollback")
    print("ALL COMPLETE DEPLOYMENT TESTS PASSED")
