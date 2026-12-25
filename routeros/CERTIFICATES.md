# HotspotForge TLS Certificate Management

## Requirements

- A dedicated DNS hostname for the captive portal.
- A trusted TLS certificate matching that hostname.
- The corresponding private key.
- Correct router date and time.
- A documented certificate renewal procedure.

## Configuration

Set HOTSPOT_DNS_NAME to the deployment hostname.

Set HOTSPOT_CERTIFICATE to the name of the
certificate installed on RouterOS.

The certificate must include the portal hostname
in its Subject Alternative Name.

The guest network must resolve the portal hostname
to the HotSpot gateway.

## Security

Never commit private keys, PKCS12 bundles,
certificate passwords or production credentials.

Never disable certificate validation to bypass
TLS errors.

Do not reuse certificates from another deployment.

Do not automatically fall back to HTTP-PAP.

## Activation checklist

- Certificate and private key installed.
- Certificate chain trusted by client devices.
- Hostname matches the certificate.
- Certificate is not expired.
- Portal DNS resolves correctly.
- Login form submits credentials over HTTPS.
- VPN and RADIUS connectivity verified.

Keep the HotSpot disabled until these checks pass.

## Validation status

RouterOS certificate provisioning and renewal
have not yet been integration-tested by HotspotForge.
