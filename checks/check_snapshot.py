#!/usr/bin/env python3
"""Read-only public source inventory check."""

from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]

required = [
    "database/schema.sql",
    "database/bootstrap_roles.sql",
    "database/permissions.sql",
    "panel/cafe-pilot.php",
    "panel/login.php",
    "radius/auth.conf.template",
    "radius/accounting.conf.template",
    "routeros/config.example.json",
    "services/hotspotforge-recovery.py",
    "installer/build.py",
    "installer/install.py",
    "README.md",
    "SECURITY.md",
]

missing = [
    name for name in required
    if not (root / name).is_file()
]

if missing:
    print("FAIL: Missing files:", ", ".join(missing))
    sys.exit(1)

print("PASS: Public source inventory")
print("Required files:", len(required))
