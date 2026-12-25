# Configuration

HotspotForge uses example configurations, validators,
deployment templates and generated credentials.

## Router configuration

Start with routeros/config.example.json.

Review the following settings:

- WAN and wireless interfaces
- Management and guest networks
- DHCP address pools
- SSIDs and wireless security
- DNS and captive portal hostname
- VPN endpoint and tunnel addresses
- RADIUS server configuration
- Router timezone

Example addresses are not production endpoints.

## Validation

From the repository root:

    python3 -m unittest discover -s tests -p 'test_*.py'

    python3 installer/build.py --help

## Secrets

Generate unique credentials for each deployment.
Never reuse the disposable credentials found in tests.

Generated deployment files may contain sensitive
information and must remain outside the repository.

RouterOS templates require hardware-specific review
before any import or activation.
