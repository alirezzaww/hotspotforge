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

The firewall template is not an executable installer.

The guard chain must be explicitly connected to INPUT.

Existing firewall compatibility, IPv6 protection,
outbound IPsec enforcement and runtime behavior
require additional validation.
