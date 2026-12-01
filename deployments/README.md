# Deployment files

| Folder | What it contains |
| --- | --- |
| [`compose/`](compose/) | Base development stack, an observability overlay, isolated bench and demo overlays, and the two-replica browser acceptance overlay. |
| [`docker/`](docker/) | The multi-service Go image and the dashboard build and serving image. |
| [`k8s/`](k8s/) | Kustomize base, local kind overlay, and kind cluster configuration. |
| [`proxy/`](proxy/) | Nginx settings for the dashboard, Kubernetes, and live-delivery acceptance. |

Use the [Compose quickstart](../README.md#local-quickstart) for development, the [reviewer demo](../docs/demo.md) for a disposable end-to-end walkthrough, or the [Kubernetes guide](../docs/kubernetes.md) for render, smoke, and cleanup commands. These deployment profiles target local and test environments. The Kubernetes guide documents the settings and controls needed for a production deployment.
