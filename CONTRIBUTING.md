# Contributing to HotspotForge

HotspotForge aims to provide reproducible,
self-hosted guest Wi-Fi management tooling.

## Development

Run the unit tests:

    python3 -m unittest discover -s tests -p 'test_*.py'

Run the isolated integration lab:

    bash lab/run_full_lab.sh --i-understand-local-lab

## Contribution guidelines

- Keep changes focused and documented.
- Include regression tests for behavioral changes.
- Use four spaces for Python indentation.
- Preserve security and recovery safeguards.
- Distinguish simulated tests from hardware tests.
- Never include real credentials or customer data.

Production infrastructure must not be used as
a development test environment.

Public contributions are subject to the approved
project license and contribution terms.
