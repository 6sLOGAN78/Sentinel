# Security scanning configuration

- [`scanners.json`](scanners.json) declares scanner and image inputs used by CI.
- [`vuln-allowlist.json`](vuln-allowlist.json) holds reviewed, scoped vulnerability exceptions used by the gate.
- [`scan.py`](../scripts/scan.py) and [`vuln_gate.py`](../scripts/vuln_gate.py) produce and evaluate scan reports.

The [vulnerability-gate decision](../docs/decisions/0016-vulnerability-gates.md) describes severity policy, owned versus upstream images, and exception requirements. The [threat model](../docs/threat-model.md) covers security controls outside the scanners.
