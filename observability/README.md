# Observability

| Component | Configuration |
| --- | --- |
| Prometheus | [Compose scrape targets](prometheus/prometheus.yml), [alert rules](prometheus/alerts.yml), [promtool cases](prometheus/alerts_test.yml), and [Kubernetes scrape targets](kubernetes-prometheus.yml). |
| Grafana | Provisioned [data source and dashboards](grafana/provisioning/) and the [Sentinel pipeline dashboard](grafana/dashboards/sentinel-pipeline.json). |
| Jaeger | [Trace collector and storage configuration](jaeger/config.yaml). |

The [Compose endpoints table](../README.md#endpoints-and-readiness) lists the local ports. The [operations runbook](../docs/operations.md#system-page-and-consumer-lag) explains System metrics and lag availability. Run `bash scripts/check-observability.sh` from the repository root to check the configuration and alert rules.
