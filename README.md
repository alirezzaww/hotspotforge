# HotspotForge

A self-hosted voucher-based Wi-Fi management platform
for MikroTik HotSpot, powered by FreeRADIUS, PostgreSQL,
and a PHP management panel.

Designed for cafes, hotels, coworking spaces, and
small businesses that need controlled guest internet access.

> **Development preview:** Core functionality has been
> verified in isolated Docker environments.
> Production installation and physical router validation
> are not yet supported.

## Features

- Time-based and data-based internet vouchers
- Centralized RADIUS authentication and accounting
- PostgreSQL-backed voucher and session management
- Concurrent session and quota enforcement
- Session recovery with preserved quota and expiration
- Web-based staff management panel
- MikroTik RouterOS configuration templates
- IPsec/L2TP VPN configuration templates
- Shared VPN firewall policy and atomic guard runtime
- Health monitoring and VPN evidence collection
- Database backup and retention tools
- Deployment bundle generation
- Transactional installation and rollback components
- Isolated integration testing without physical hardware

## Architecture

```mermaid
flowchart TD
    Client[Guest Device] --> Router[MikroTik HotSpot]
    Router --> Tunnel[VPN Tunnel]
    Tunnel --> Radius[FreeRADIUS]
    Radius --> DB[(PostgreSQL)]
    Staff[Staff] --> Nginx[Nginx / HTTPS]
    Nginx --> Panel[PHP Management Panel]
    Panel --> DB
    Recovery[Session Recovery] --> DB
    Evidence[VPN Evidence] --> DB
    Monitor[Health Monitoring] --> Radius
    Backup[Backup Service] --> DB
```

The VPN and RouterOS components describe the intended
deployment architecture and require physical validation.

## Quick Start

Requirements:

- Docker Engine or Docker Desktop
- Python 3.10 or newer
- Bash
- Internet access for building container images

From the repository root:

```bash
bash lab/run_full_lab.sh --i-understand-local-lab
```

This command builds the required test images and runs
unit tests and core integration tests inside an isolated
environment.

No physical MikroTik router is required.

The lab is a test harness, not a persistent hotspot
installation or interactive hosted demo.

## Testing

Run the Python unit tests:

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
```

Verified development results:

| Component | Status |
| --- | --- |
| Python unit tests | 146 passed |
| PostgreSQL integration | Passed in lab |
| FreeRADIUS authentication | Passed in lab |
| RADIUS accounting | Passed in lab |
| PHP management panel | Passed in lab |
| HTTPS configuration | Passed in lab |
| Transactional rollback | Passed in lab |
| Managed deployment files | 65 verified in lab |
| VPN firewall guard | Passed in isolated Linux lab |
| Systemd unit structure | Validated |
| Full Lab workflow | Passed locally |
| Physical RouterOS deployment | Pending |
| Live IPsec/L2TP integration | Pending |
| Production installation | Not enabled |

## Repository Structure

| Directory | Purpose |
| --- | --- |
| database/ | Schema, permissions and database logic |
| radius/ | RADIUS integration components |
| routeros/ | Router configuration and captive portal |
| panel/ | Staff management interface |
| services/ | Firewall guard, recovery, monitoring and backup |
| deploy/ | Server configuration templates |
| installer/ | Deployment generation and lifecycle tools |
| checks/ | Configuration validation and offline checks |
| lab/ | Isolated local testing environments |
| tests/ | Unit and integration tests |
| docs/ | Technical documentation |

## Installation Status

Inspect the proposed installation plan:

```bash
python3 installer/install.py --dry-run
```

The production apply mode is intentionally disabled.

Do not apply configuration templates directly to an
existing router or production server.

## Security

Never commit production credentials, private keys,
customer records, database dumps or live router exports.

See [Security Policy](SECURITY.md).

## Contributing

Contributions to testing, documentation, RouterOS
compatibility, security and deployment automation
are welcome.

See [Contributing Guide](CONTRIBUTING.md).

## Roadmap

- [x] Database and voucher management
- [x] RADIUS authentication and accounting
- [x] Staff management panel
- [x] Recovery and monitoring components
- [x] Transactional rollback testing
- [x] One-command integration lab
- [x] Continuous integration
- [ ] Physical RouterOS compatibility testing
- [ ] Live VPN and systemd validation
- [ ] Supported production installer
- [ ] Stable release

## License

Licensed under the [MIT License](LICENSE).
