# Architecture

HotspotForge separates network access enforcement from
centralized voucher and session management.

## Components

| Component | Responsibility |
| --- | --- |
| MikroTik RouterOS | Wi-Fi, DHCP, firewall and HotSpot enforcement |
| FreeRADIUS | Authentication, authorization and accounting |
| PostgreSQL | Voucher state, quotas, sessions and recovery |
| PHP panel | Staff authentication and voucher management |
| Nginx | HTTPS and application access control |
| VPN | Intended protected router-to-server connectivity |
| Recovery services | Evidence-based session reconciliation |
| Monitoring | Passive infrastructure health checks |
| Backup services | Database backup and retention preview |

## Design principles

- Keep router-side processing lightweight.
- Centralize voucher state and accounting.
- Preserve expiration and recorded consumption across reconnects.
- Reject duplicate or ambiguous active sessions.
- Separate management and guest networks.
- Use restricted service accounts.
- Avoid releasing sessions based solely on stale accounting.

The database, RADIUS and web components have been tested
in isolated containers. Physical router and live VPN
integration remain unverified in this distribution.
