"""Read-only inventory of PostgreSQL recovery functions."""

import re
from pathlib import Path

SCHEMA = Path(__file__).resolve().parents[1] / "database/schema.sql"

NAMES = [
    "cafe_radius.reserve_reply",
    "cafe_radius.reserve_reply_recovery",
    "cafe_radius.reserve_quota",
    "cafe_recovery.resolve_verified_logout",
]

source = SCHEMA.read_text()

for name in NAMES:
    pattern = (
        r"CREATE\s+(?:OR\s+REPLACE\s+)?FUNCTION\s+"
        + re.escape(name)
        + r"\b"
    )

    match = re.search(pattern, source, re.I)

    print(f"\n=== {name} ===")

    if not match:
        print("NOT FOUND")
        continue

    remaining = source[match.start():]
    delimiter = re.search(r"\$[A-Za-z0-9_]*\$", remaining)

    if not delimiter:
        print("NO FUNCTION BODY")
        continue

    tag = delimiter.group()
    closing = remaining.find(tag, delimiter.end())

    if closing < 0:
        print("NO CLOSING DELIMITER")
        continue

    body = remaining[delimiter.end():closing]

    references = sorted(set(re.findall(
        r"\b(?:FROM|JOIN|UPDATE|INTO|PERFORM)\s+"
        r"([A-Za-z_][\w.]*)",
        body,
        re.I,
    )))

    calls = sorted(set(re.findall(
        r"\b(cafe_[a-z_]+\.[a-z_]+)\s*\(",
        body,
        re.I,
    )))

    print("Body size:", len(body))
    print("References:", ", ".join(references) or "none detected")
    print("Function calls:", ", ".join(calls) or "none detected")

    for term in ("expires_at", "deadline", "quota", "bytes", "radacct"):
        if re.search(r"\b" + term + r"\b", body, re.I):
            print("Relevant term:", term)

print("\nAnalysis complete. No SQL executed.")
