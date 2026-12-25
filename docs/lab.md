# Local integration lab

HotspotForge provides isolated development tests
without requiring a physical MikroTik router.

## Full Lab

    bash lab/run_full_lab.sh --i-understand-local-lab

The workflow performs:

1. Python unit tests.
2. FreeRADIUS test image build.
3. Ubuntu test image build.
4. Core end-to-end integration tests.
5. Transactional deployment and rollback checks.
6. Isolated VPN Guard runtime tests.

The core integration container runs without external
network access and is removed when execution ends.

Docker image builds require network access.

## VPN Guard tests

The isolated Linux tests verify atomic failure handling,
chain installation, SSH rule preservation, idempotency
and rejection of conflicting firewall configurations.

They do not modify the host firewall or validate live VPN traffic.

## Database-only lab

    bash lab/run_lab.sh --i-understand-local-lab

The database-only lab uses a dedicated Docker Compose
project, internal network and persistent named volume.

It expects a fresh database. Repeated initialization
against the same volume may fail.

Do not remove existing Docker volumes without
checking their contents.

## Limitations

The Full Lab is not a persistent interactive demo.
It does not validate physical Wi-Fi, RouterOS imports,
live VPN connectivity or real systemd activation.
