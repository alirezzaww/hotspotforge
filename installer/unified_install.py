from transaction import InstallationTransaction

PHASES = (
    "preflight",
    "service-accounts",
    "managed-files",
    "directory-permissions",
    "database",
    "vpn",
    "firewall",
    "service-configuration",
    "certificates",
    "service-activation",
    "verification",
)


def execute_installation(handlers):
    if set(handlers) != set(PHASES):
        raise ValueError("Incomplete installation handlers")

    for name in PHASES:
        handler = handlers[name]

        if not callable(handler):
            raise ValueError("Invalid handler: " + name)

    tx = InstallationTransaction()

    try:
        for name in PHASES:
            print("PHASE:", name)

            handlers[name](tx)

            if tx.state != "open":
                raise RuntimeError(
                    "Unexpected transaction state"
                )

        tx.commit()

    except BaseException:
        if tx.state == "open":
            tx.rollback()

        raise

    print("PASS: Unified installation completed")

    return tx.state
