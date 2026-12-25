import os
import secrets
import subprocess
import tempfile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    output = work / "deployment"
    queries = work / "queries.conf"

    with queries.open("wb") as stream:
        subprocess.run([
            "docker", "run", "--rm",
            "--network", "none",
            "--entrypoint", "cat",
            "hotspotforge-freeradius:test",
            "/etc/freeradius/3.0/mods-config/sql/main/postgresql/queries.conf"
        ], stdout=stream, check=True)

    env = os.environ.copy()

    for key in (
        "ADMIN_WIFI_PASSWORD",
        "VPN_PASSWORD",
        "VPN_IPSEC_SECRET",
        "RADIUS_SHARED_SECRET"
    ):
        env["HF_" + key] = secrets.token_hex(24)

    command = [
        sys.executable,
        str(ROOT / "installer/stage.py"),
        "--config", str(ROOT / "routeros/config.example.json"),
        "--output", str(output),
        "--queries", str(queries),
        "--hostname", "panel.example.invalid",
        "--certificate", "/etc/ssl/hotspotforge.pem",
        "--private-key", "/etc/ssl/hotspotforge.key"
    ]

    subprocess.run(
        command + ["--dry-run"],
        env=env, check=True, cwd=ROOT
    )

    assert not output.exists()
    print("PASS: Dry run creates no files")

    subprocess.run(
        command,
        env=env, check=True, cwd=ROOT
    )

    expected = (
        "schema.sql",
        "secrets",
        "routeros",
        "vpn",
        "radius",
        "nginx"
    )

    for name in expected:
        assert (output / name).exists(), name
        print("PASS: Staged component:", name)

    assert len(list(
        (output / "secrets").glob("*.password")
    )) == 5

    assert output.stat().st_mode & 0o777 == 0o700

    for path in output.rglob("*"):
        assert not path.is_symlink()
        assert path.stat().st_mode & 0o077 == 0, path.name

    print("PASS: All staged files are private")

    credentials = output / "credentials"

    assert credentials.is_dir()

    assert len(list(credentials.glob("*.pgpass"))) == 3
    assert len(list(credentials.glob("*.password"))) == 2

    assert credentials.stat().st_mode & 0o777 == 0o700

    for path in credentials.iterdir():
        assert path.stat().st_mode & 0o777 == 0o600

    print("PASS: Integrated service credentials")

    sys.path.insert(0, str(ROOT / "installer"))

    from deploy_files import FILES, deploy_fixture

    deployed = work / "ubuntu-filesystem"

    deploy_fixture(output, deployed)

    assert len(FILES) == 17

    for source, target, owner, mode in FILES:
        path = deployed / target

        assert path.read_bytes() == (
            output / source
        ).read_bytes()

        assert path.stat().st_mode & 0o777 == mode

    print("PASS: All 17 deployment files verified")
    print("PASS: Deployment permissions verified")

    try:
        deploy_fixture(output, deployed)
    except FileExistsError:
        print("PASS: Existing filesystem protected")
    else:
        raise AssertionError("Overwrite allowed")



    def snapshot():
        return {
            str(p.relative_to(output)): p.read_bytes()
            for p in output.rglob("*")
            if p.is_file()
        }

    before = snapshot()

    result = subprocess.run(
        command,
        env=env,
        cwd=ROOT,
        capture_output=True
    )

    assert result.returncode != 0
    assert snapshot() == before

    print("PASS: Existing deployment cannot be overwritten")
    failed_output = work / "failed-deployment"

    failed_command = command.copy()

    failed_command[
        failed_command.index("--output") + 1
    ] = str(failed_output)

    failed_command[
        failed_command.index("--queries") + 1
    ] = str(work / "missing-queries.conf")

    result = subprocess.run(
        failed_command,
        env=env,
        cwd=ROOT,
        capture_output=True,
        text=True
    )

    assert result.returncode != 0
    assert "ROLLBACK:" in result.stdout
    assert not failed_output.exists()
    assert not list(work.glob(".hf-stage-*"))
    assert snapshot() == before

    print("PASS: Renderer failure detected")
    print("PASS: Partial deployment removed")
    print("PASS: Temporary secrets removed")
    print("PASS: Existing deployment unaffected")

    print("ALL INSTALLER STAGING TESTS PASSED")

print("PASS: Temporary deployment removed")
