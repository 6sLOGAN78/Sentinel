# GitHub automation

[`workflows/ci.yml`](workflows/ci.yml) runs Sentinel’s schema and language checks, integration and browser suites, Compose and kind smoke tests, and secret, dependency, and image scans.

Use the [root development commands](../README.md#stop-and-verify) to reproduce the appropriate test family locally. The [deployment guide](../deployments/README.md) and [security scanner guide](../security/README.md) explain the runtime profiles and scanner inputs used by CI.
