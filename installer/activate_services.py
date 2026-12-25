CORE_SERVICES = (
    "hotspotforge-vpn-guard.service",
    "postgresql.service",
    "strongswan-starter.service",
    "xl2tpd.service",
    "freeradius.service",
    "php8.1-fpm.service",
    "nginx.service",
)

BACKGROUND_SERVICES = (
    "hotspotforge-vpn-evidence.service",
)

TIMERS = (
    "hotspotforge-recovery-scan.timer",
    "hotspotforge-backup.timer",
    "hotspotforge-health-monitor.timer",
)

def activate(executor, verify, ready, is_active):
    if not ready:
        raise RuntimeError("Deployment prerequisites incomplete")

    units = (
        *CORE_SERVICES,
        *BACKGROUND_SERVICES,
        *TIMERS,
    )

    initial = {}

    for unit in units:
        state = is_active(unit)

        if type(state) is not bool:
            raise RuntimeError(
                "Unknown initial service state: " + unit
            )

        initial[unit] = state

    attempted = []

    try:
        executor(["systemctl", "daemon-reload"])

        for unit in units:
            if initial[unit]:
                if not verify(unit):
                    raise RuntimeError(
                        "Existing service unhealthy: " + unit
                    )

                print("PRESERVED:", unit)
                continue

            attempted.append(unit)

            executor(["systemctl", "start", unit])

            if not verify(unit):
                raise RuntimeError(
                    "Service verification failed: " + unit
                )

            print("PASS:", unit)

    except Exception:
        failures = []

        for unit in reversed(attempted):
            try:
                executor(["systemctl", "stop", unit])

                if is_active(unit) is not False:
                    raise RuntimeError("Stop verification failed")

            except Exception:
                failures.append(unit)

        if failures:
            raise RuntimeError(
                "Activation rollback incomplete: "
                + ", ".join(failures)
            )

        print("ROLLBACK: Attempted units stopped")
        raise

    print("PASS: Service activation sequence completed")
    return attempted


def activate_transactional(
    transaction,
    executor,
    verify,
    ready,
    is_active
):
    if not ready:
        raise RuntimeError(
            "Deployment prerequisites incomplete"
        )

    units = (
        *CORE_SERVICES,
        *BACKGROUND_SERVICES,
        *TIMERS,
    )

    initial = {}

    for unit in units:
        state = is_active(unit)

        if type(state) is not bool:
            raise RuntimeError(
                "Unknown service state: " + unit
            )

        initial[unit] = state

    executor(["systemctl", "daemon-reload"])

    for unit in units:
        if initial[unit]:
            if not verify(unit):
                raise RuntimeError(
                    "Existing service unhealthy: " + unit
                )

            print("PRESERVED:", unit)
            continue

        attempted = {"start": False}

        def apply(unit=unit, attempted=attempted):
            if is_active(unit) is not False:
                raise RuntimeError(
                    "Unexpected service state: " + unit
                )

            attempted["start"] = True

            executor(["systemctl", "start", unit])

            if not verify(unit):
                raise RuntimeError(
                    "Service verification failed: " + unit
                )

        def undo(unit=unit, attempted=attempted):
            if not attempted["start"]:
                return

            executor(["systemctl", "stop", unit])

            if is_active(unit) is not False:
                raise RuntimeError(
                    "Service rollback failed: " + unit
                )

        transaction.execute(
            "Activate " + unit,
            apply,
            undo
        )

    print("PASS: Services registered in unified transaction")
