# PostgreSQL

HotspotForge uses PostgreSQL 14 for centralized
voucher authorization, accounting and recovery.

## Responsibilities

- Voucher creation and admission
- Activation and expiration tracking
- Session identity and concurrent access control
- Quota reservation and consumption tracking
- Accounting history
- VPN reconnect evidence
- Verified session recovery

## Database files

The database directory contains schema, permission
and initialization components.

Deployment tooling generates restricted service
credentials and environment-specific configuration.

## Offline inspection

    python3 -m checks.check_database

This command does not connect to a database.

## Integration testing

    bash lab/run_full_lab.sh --i-understand-local-lab

The isolated tests exercise real PostgreSQL and
FreeRADIUS processes.

Never import the schema into an existing production
database. Production migration and crash-safe
installation are not supported.
