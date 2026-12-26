# Changelog

## v0.2.0 - Interactive Demo Preview

### Added

- Interactive local Docker demonstration.
- One-command demo startup and cleanup.
- RADIUS customer connection simulator.
- English and Persian management interface.
- Right-to-left language support.
- Configurable branding and timezone.
- Demo mode notification.

### Changed

- Improved login page and dashboard styling.
- Verified HTTPS demo startup.
- Improved voucher expiration display.
- Updated README and Quick Start documentation.
- Expanded managed deployment inventory from 65 to 67 files.

### Verified

- Full local integration lab passed.
- All 67 managed deployment files verified.
- PostgreSQL lifecycle and rollback passed.
- HTTPS authentication and voucher issuance passed.
- RADIUS authentication and accounting passed.
- All three default voucher packages tested.
- Reconnection preserves remaining quota and expiration.
- Duplicate sessions rejected.
- VPN Guard runtime tests passed.
- Source and Git history secret scans passed.
- All eight feature branch and pull request CI checks passed.

### Limitations

- Demo accounting uses simulated customer traffic.
- Physical Wi-Fi access is not provided by the demo.
- Demo HTTPS uses a self-signed certificate.
- Production installation remains disabled.
- Generalized RouterOS deployment remains unverified.
- Live VPN and systemd activation remain unverified.


## v0.1.1

### Added

- Shared VPN firewall policy.
- Atomic VPN Guard runtime for isolated Linux testing.
- Systemd guard unit and VPN service dependencies.
- VPN Guard environment configuration.
- Runtime conflict detection and idempotency checks.
- Firewall integration tests in the Full Lab workflow.

### Changed

- Generate firewall restore files from the shared policy.
- Attach the guard chain at the beginning of INPUT.
- Prioritize VPN Guard in service activation.
- Expand managed deployment inventory from 58 to 65 files.
- Expand Python unit test coverage from 134 to 146 tests.

### Verified

- All 146 Python unit tests passed.
- All 65 managed deployment files verified.
- Transactional deployment and rollback passed.
- Isolated Linux VPN Guard integration passed.
- Systemd structural validation passed.
- Full Lab passed locally.

### Limitations

- Production installation remains disabled.
- VPN Guard runtime remains restricted to Docker testing.
- Real systemd activation and reboot persistence are unverified.
- Physical RouterOS and live IPsec/L2TP tests remain pending.
- Installer firewall application is not atomic.
- IPv6 firewall protection is not validated.

## v0.1.0

- Initial development preview.
- PostgreSQL voucher and session management.
- FreeRADIUS authentication and accounting.
- PHP staff management panel.
- RouterOS and VPN configuration templates.
- Recovery, monitoring and backup components.
- Deployment bundle generation and transactional rollback.
- Local integration lab and GitHub CI.
