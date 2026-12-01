# Development and operations scripts

Run these entry points from the repository root. The [Makefile](../Makefile) delegates to several of them.

| Task | Entry point |
| --- | --- |
| Run the isolated reviewer walkthrough | [`demo.sh`](demo.sh) and [`demo.py`](demo.py) |
| Send synthetic events and verify persistence | [`seed.py`](seed.py) and [`seed_scenarios.py`](seed_scenarios.py) |
| Validate deployment prerequisites and local readiness | [`check-resources.sh`](check-resources.sh) and [`check-stack.sh`](check-stack.sh) |
| Exercise the dashboard through a real proxy | [`check-phase4-browser.sh`](check-phase4-browser.sh) |
| Manage and smoke-test kind | [`install-k8s-tools.sh`](install-k8s-tools.sh), [`k8s.py`](k8s.py), and [`k8s_smoke.py`](k8s_smoke.py) |
| Run and evaluate dependency and image scans | [`scan.py`](scan.py) and [`vuln_gate.py`](vuln_gate.py) |

The [demo guide](../docs/demo.md) and [operations runbook](../docs/operations.md) describe the credentials, prerequisites, and state each workflow uses. Python checks for the scripts live alongside them as `test_*.py`.
