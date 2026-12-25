"""Concurrent voucher reservation integration test."""

import subprocess
import sys
import time


def run_case(mode, username, profile):
    print(f"\\n=== Scenario {mode} ===", flush=True)
    container = sys.argv[1]
    database = sys.argv[2]

    base = [
        "docker", "exec", "-i", container,
        "psql", "-X", "-qAt",
        "-v", "ON_ERROR_STOP=1",
        "-v", f"voucher={username}",
        "-v", f"profile={profile}",
        "-U", "postgres",
        "-d", database,
    ]

    def sql(query):
        result = subprocess.run(
            base,
            input=query,
            text=True,
            capture_output=True,
            timeout=20,
        )
        if result.returncode:
            raise RuntimeError(result.stderr)
        return result.stdout.strip()


    sql("""
    BEGIN;

    INSERT INTO cafe_core.plans (
        profile, duration_seconds, upload_bps,
        download_bps, max_sessions
    )
    VALUES (:'profile', 3600, 2000000, 5000000, 1);

    INSERT INTO cafe_core.vouchers (
        username, profile, enabled, quota_bytes
    )
    VALUES (:'voucher', :'profile', true, 500000000);

    INSERT INTO cafe_radius.credentials (username, secret)
    VALUES (:'voucher', 'concurrency-test-only');

    INSERT INTO cafe_radius.admitted_vouchers (username)
    VALUES (:'voucher');

    COMMIT;
    """)

    print("PASS: Concurrent test fixture created")

    first = subprocess.Popen(
        base,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

    second = None

    try:
        first.stdin.write("""
    SET statement_timeout = '15s';
    SET idle_in_transaction_session_timeout = '30s';
    BEGIN;
    SELECT pg_backend_pid();
    SELECT reservation_id
    FROM cafe_radius.reserve_quota(:'voucher');
    SELECT activated_at, expires_at
    FROM cafe_core.vouchers
    WHERE username = :'voucher';
    \\echo READY
    """)
        first.stdin.flush()

        pid = int(first.stdout.readline().strip())
        grant = first.stdout.readline().strip()
        deadline = first.stdout.readline().strip()
        ready = first.stdout.readline().strip()

        if ready != "READY" or not grant or not deadline:
            raise RuntimeError("First reservation failed")

        print("PASS: First reservation acquired")

        second = subprocess.Popen(
            base,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        second.stdin.write("""
    SET statement_timeout = '15s';
    SELECT reservation_id
    FROM cafe_radius.reserve_quota(:'voucher');
    """)
        second.stdin.close()

        blocked = False

        for _ in range(30):
            result = sql(f"""
                SELECT count(*)
                FROM pg_stat_activity
                WHERE {pid} = ANY(pg_blocking_pids(pid))
                  AND datname = current_database()
                  AND query LIKE '%reserve_quota%';
            """)

            if int(result) >= 1:
                blocked = True
                break

            if second.poll() is not None:
                break

            time.sleep(0.1)

        if not blocked:
            raise RuntimeError(
                "Second reservation was not observed waiting for lock"
            )

        print("PASS: Concurrent request waits for database lock")

        if mode == "DISCONNECT":
            first.stdin.close()
        else:
            first.stdin.write(mode + ";\n\\q\n")
            first.stdin.flush()

        if first.wait(timeout=10) != 0:
            raise RuntimeError("First transaction failed")

        if second.wait(timeout=20) != 0:
            raise RuntimeError(second.stderr.read())

        result = second.stdout.read().strip()

        if mode == "COMMIT":
            if result:
                raise RuntimeError("Duplicate reservation allowed")
            print("PASS: Second reservation rejected")
        else:
            if not result:
                raise RuntimeError("Second reservation was not granted")
            if result == grant:
                raise RuntimeError("Rolled-back grant survived")
            if len(result.splitlines()) != 1:
                raise RuntimeError("Multiple reservations returned")

            grant = result
            print("PASS: Second reservation succeeded")
            print("PASS: Rolled-back grant discarded")

        result = sql("""
            SELECT count(*),
                   count(*) FILTER (WHERE closed_at IS NULL),
                   sum(granted_bytes),
                   min(grant_id::text)
            FROM cafe_radius.quota_grants
            WHERE username = :'voucher';
        """)

        if result != f"1|1|500000000|{grant}":
            raise RuntimeError(f"Incorrect grant state: {result}")

        print("PASS: Exactly one grant exists")
        print("PASS: No duplicate quota allocated")

        current_deadline = sql("""
            SELECT activated_at, expires_at
            FROM cafe_core.vouchers
            WHERE username = :'voucher';
        """)

        if mode == "COMMIT":
            if current_deadline != deadline:
                raise RuntimeError("Voucher deadline changed")
            print("PASS: Original deadline preserved")

        validity = sql("""
            SELECT activated_at IS NOT NULL
               AND expires_at IS NOT NULL
               AND expires_at - activated_at = interval '1 hour'
            FROM cafe_core.vouchers
            WHERE username = :'voucher';
        """)

        if validity != "t":
            raise RuntimeError("Incorrect voucher validity")

        print("PASS: Voucher duration verified")
        print(f"PASS: Concurrency scenario {mode}")


    finally:
        for process in (first, second):
            if process is not None and process.poll() is None:
                process.kill()
                process.wait()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Expected container and database arguments")

    if sys.argv[2] != "hotspotforge_test":
        raise SystemExit("Refusing non-test database")

    run_case("COMMIT", "CF99000001", "HF-COMMIT")
    run_case("ROLLBACK", "CF99000002", "HF-ROLLBACK")
    run_case("DISCONNECT", "CF99000003", "HF-DISCONNECT")

    print("PASS: All concurrency scenarios completed")
