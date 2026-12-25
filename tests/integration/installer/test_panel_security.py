import sys
import secrets
import tempfile
import subprocess
from pathlib import Path

sys.path.insert(0, "/project/installer")

from panel_security import generate

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    output = root / "security"

    password = secrets.token_hex(24)

    generate(password, output)

    admin = output / "admin.hash"
    rate = output / "rate.key"

    assert admin.stat().st_mode & 0o777 == 0o600
    assert rate.stat().st_mode & 0o777 == 0o600

    assert password not in admin.read_text()
    assert len(rate.read_text().strip()) == 64

    def verify(value):
        return subprocess.run(
            [
                "php", "-r",
                '$p = stream_get_contents(STDIN);'
                'exit(password_verify($p, trim(file_get_contents($argv[1]))) ? 0 : 1);',
                str(admin)
            ],
            input=value,
            text=True,
            capture_output=True
        ).returncode

    assert verify(password) == 0
    assert verify("incorrect-test-password") == 1

    print("PASS: Correct admin password accepted")
    print("PASS: Incorrect admin password rejected")
    print("PASS: Plaintext password not stored")

    generate(password, root / "second")

    assert admin.read_bytes() != (
        root / "second/admin.hash"
    ).read_bytes()

    assert rate.read_bytes() != (
        root / "second/rate.key"
    ).read_bytes()

    print("PASS: Independent hashes and rate secrets")

    before = admin.read_bytes()

    try:
        generate(password, output)
    except FileExistsError:
        print("PASS: Existing credentials protected")
    else:
        raise AssertionError("Overwrite allowed")

    assert admin.read_bytes() == before

    try:
        generate("short", root / "invalid")
    except ValueError:
        print("PASS: Short password rejected")
    else:
        raise AssertionError("Weak password accepted")

print("ALL PANEL SECURITY TESTS PASSED")
