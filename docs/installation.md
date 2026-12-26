# Installation

## Supported development workflow

Requirements:

- Docker Engine or Docker Desktop
- Python 3.10 or newer
- Bash
- Internet access for container image builds

Run from the repository root:

    bash lab/run_full_lab.sh --i-understand-local-lab

The command runs unit tests, builds test images
and executes isolated core integration tests.

It does not configure a physical router or VPS.

## Deployment bundle

Inspect the available builder options:

    python3 installer/build.py --help

The builder prepares deployment configuration and
credentials. Generated bundles must be kept private.

The current bundle contains 67 managed files, including
the VPN Guard runtime, shared policy, environment file,
systemd unit and service dependency drop-ins.

## Production installation

Inspect the proposed installation plan:

    python3 installer/install.py --dry-run

Production apply mode is intentionally disabled.

The transactional installer components have been
tested in disposable environments. They do not yet
provide a supported production installation procedure.

Live VPN connectivity, systemd activation, router
compatibility and crash recovery require further testing.
