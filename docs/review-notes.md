# Engineering limitations

HotspotForge is a development preview.

## Verified in isolated environments

- PostgreSQL-backed voucher management
- RADIUS authentication and accounting
- Staff panel and HTTPS integration
- Selected recovery and backup workflows
- Transactional rollback of managed resources

## Remaining engineering work

- Physical RouterOS validation
- Live VPN establishment and reconnect handling
- Real systemd service activation
- Router certificate deployment and renewal
- Recovery behavior under real network failures
- Concurrent installation protection
- Durable installation transaction journal
- Production security and performance validation

Passing integration tests does not establish
production readiness or physical router capacity.
