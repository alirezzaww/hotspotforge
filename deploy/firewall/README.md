# HotspotForge Firewall Policy

## VPN protection

L2TP traffic must be protected by IPsec transport mode.

Unencrypted inbound UDP port 1701 must be dropped.

## RADIUS protection

Authentication and accounting traffic must arrive
through the authorized PPP tunnel.

Both the router source address and server tunnel
destination address must match the configuration.

## Database protection

PostgreSQL must listen on localhost only.

External access to TCP port 5432 must be blocked.

## Deployment requirements

- Preserve existing administrator SSH access.
- Do not flush existing firewall rules.
- Detect the active firewall backend.
- Prevent unauthorized forwarding through PPP.
- Install the guard before broad INPUT accept rules.
- Verify firewall ordering and persistence.
- Provide a rollback procedure.

## Current status

The installer, VPS renderer and runtime share a central
policy in `services/vpn_guard_policy.py`.

The generated restore file creates the guard chain and
inserts its jump at the beginning of INPUT.

The runtime uses atomic iptables-restore with --noflush.
Repeated execution preserves a matching configuration.
Conflicting configurations are rejected without mutation.

These behaviors passed isolated Linux integration tests.
The runtime remains restricted to the Docker test environment.
The transactional installer still applies rules individually.

Existing firewall compatibility, IPv6 protection,
outbound IPsec enforcement and runtime behavior
require additional validation.
