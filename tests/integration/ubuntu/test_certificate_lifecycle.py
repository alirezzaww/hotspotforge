import sys
import stat
import tempfile
import subprocess
from pathlib import Path

sys.path.insert(0, "/project/installer")

from transaction import InstallationTransaction
from certificate_lifecycle import install_test_certificate


with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    (root / "etc/hotspotforge").mkdir(parents=True)

    hostname = "panel.hotspotforge.test"
    directory = root / "etc/hotspotforge/tls"

    tx = InstallationTransaction()

    install_test_certificate(tx, root, hostname)

    key = directory / "panel.key"
    cert = directory / "panel.crt"

    assert key.is_file()
    assert cert.is_file()

    assert stat.S_IMODE(key.stat().st_mode) == 0o600

    key_public = subprocess.check_output([
        "openssl", "pkey",
        "-in", str(key),
        "-pubout"
    ])

    cert_public = subprocess.check_output([
        "openssl", "x509",
        "-in", str(cert),
        "-pubkey", "-noout"
    ])

    assert key_public == cert_public

    print("PASS: Certificate and private key match")
    print("PASS: Private key permissions")

    try:
        install_test_certificate(tx, root, hostname)
    except RuntimeError as error:
        assert str(error) == "TLS directory already exists"
    else:
        raise AssertionError("Overwrite protection failed")

    print("PASS: Existing certificate protected")

    tx.rollback()

    assert not directory.exists()

    print("PASS: Certificate rollback")

    tx = InstallationTransaction()

    install_test_certificate(tx, root, hostname)

    tx.commit()

    assert key.is_file()
    assert cert.is_file()

    print("PASS: Certificate commit")

print("ALL CERTIFICATE LIFECYCLE TESTS PASSED")
