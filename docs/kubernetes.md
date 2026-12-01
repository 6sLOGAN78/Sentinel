# Kubernetes packaging

The base and kind overlay run Sentinel in local mode. Both use plaintext
internal connections. Use them for development and controlled validation.
Production deployment requires production mode, edge TLS, PostgreSQL and Redis
TLS, and cluster-specific network, storage, identity and secret controls.

## Prepare and start an isolated kind cluster

From an amd64 Linux checkout with Docker running and committed build inputs:

```sh
make k8s-tools
bash scripts/install-k8s-tools.sh --check
bash scripts/check-resources.sh
make k8s-check
make k8s-up RUN=reviewer-01
python3 -B scripts/k8s.py verify --run reviewer-01 --repeat-bootstrap
```

The tool installer uses repository-local `.local/bin/kind` v0.33.0
and `.local/bin/kubectl` v1.37.2. It verifies the pinned binaries on every
check. The cluster uses kindest/node v1.37.0 with an immutable image digest.
See the [release provenance and checksums](../.planning/phases/06-kubernetes-hardening-docs/06-PIN-EVIDENCE.md)
and the [complete image table](../README.md#runtime-and-build-images).
Keep 10 GiB free on both the repository and Docker filesystems and 3 GiB
available memory. A run ID must be unique.

`make k8s-check` renders both profiles with Kustomize and runs the Go
manifest policy. The committed base and overlay use placeholders for
Sentinel-owned images. `k8s-up` builds the shared Go image and the
React/nginx image from source, labels both with the full Git SHA, stages
that revision into Kustomize, and loads the images into the owned kind node.
The builds include PostgreSQL migrations and dashboard assets. They run
without locally compiled artifacts or existing service containers.

The lifecycle uses strict `kubectl apply -k` and waits for infrastructure,
the bootstrap Jobs and rollout readiness. Verification includes a server-side
dry run, pod image identity checks, and an end-to-end authenticated smoke
through ingest, Kafka, writers, query and the nginx SSE proxy. The
`--repeat-bootstrap` option recreates the three Jobs and checks that they
converge against the same data. `make k8s-smoke RUN=reviewer-01` runs the
same verification without recreating the Jobs.

## Configuration and credentials

Non-secret settings, rule and observability files come from the checked-in
Kustomize ConfigMaps. For the owned kind run, the lifecycle generates
per-run credentials in `.local/k8s/reviewer-01/env`, under a mode-0700
directory, and provisions the Kubernetes Secret out of band. The private
kubeconfig and owner metadata are in the same run directory. Keep those files
private. Plain rendered manifests contain Secret references and no values.

To provision again for an owned run, use the stored private directory and
`python3 -B scripts/k8s-secrets.py --context kind-sentinel-k8s-reviewer-01 --namespace sentinel --directory .local/k8s/reviewer-01`.
The helper checks the expected context, refuses unsafe files and respects
Kubernetes server-side field ownership. Keep credentials away from command arguments, YAML dumps,
logs and source control. See the [configuration and storage runbook](operations.md#kubernetes-runbook)
before making changes to any retained deployment.

## Service and resource inventory

All Services are private ClusterIP or headless Services. The
[manifests](../deployments/k8s/base/) declare 10 Deployments, 3 StatefulSets,
3 Jobs and 15 Services. Workload CPU, memory and volume requests are scheduling
and policy bounds. They do not estimate operating headroom or throughput.

| Components | Internal service or probe | Per-container CPU and memory request → limit |
| --- | --- | --- |
| Ingest | HTTP 8080, readiness/liveness on 9101 | 50m / 32Mi → 1 / 384Mi |
| Detector, alert writer | Readiness/liveness on 9102 and 9104 | 50m / 32Mi → 1 / 256Mi each |
| Event writer | Readiness/liveness on 9103 | 50m / 32Mi → 1 / 384Mi |
| Query | HTTP 8081, readiness/liveness on 9105 | 50m / 32Mi → 1 / 256Mi |
| Web | HTTP 8080, HTTP health probe | 25m / 16Mi → 250m / 64Mi |
| Kafka | Broker 9092, headless controller 9093, TCP and broker readiness | 250m / 768Mi → 2 / 1Gi |
| PostgreSQL | 5432, PostgreSQL readiness and liveness | 100m / 128Mi → 1 / 512Mi |
| ClickHouse | 8123 HTTP, 9000 native, HTTP probes | 250m / 1Gi → 2 / 2Gi |
| Redis | 6379, Redis readiness and liveness | 50m / 48Mi → 500m / 128Mi |
| Prometheus, Grafana | HTTP 9090 and 3000, HTTP probes | 100m / 192Mi → 1 / 512Mi each |
| Jaeger | UI 16686, OTLP/HTTP 4318, health 13133 | 50m / 96Mi → 1 / 512Mi |
| Topic init | Job completion | 100m / 192Mi → 1 / 384Mi |
| PostgreSQL and ClickHouse migration | Job completion | 50m / 32Mi → 500m / 128Mi each |

The stateful claims request 5 GiB per Kafka broker, 3 GiB for PostgreSQL and
8 GiB for ClickHouse. Claims do not guarantee physical disk availability.
See [published benchmark reports](../benchmarks/README.md) for measured Compose
results and their methodology. Treat them separately from Kubernetes resource policy.

## Kafka failure boundary

| Profile | Replication | Behaviour during a broker failure |
| --- | --- | --- |
| Base | Three combined KRaft broker/controllers, RF=3, minISR=2, acks=all | With a healthy quorum, leader election and two in-sync copies, the cluster can continue acknowledging writes after one broker fails. Losing two brokers prevents the required quorum and replication. |
| Kind | One combined KRaft broker/controller, RF=1, minISR=1, acks=all | A broker outage stops Kafka reads/writes until it recovers. Losing the only disk can lose retained data. This profile has no Kafka HA. |

The base is a topology template. Spread brokers and storage across failure
domains for an independent replica benefit. A shared-node or shared-disk
failure can affect all replicas. Both profiles use single instances of
PostgreSQL, ClickHouse and Redis. See the [recovery runbook](operations.md#kubernetes-runbook)
before replacing a broker or claim.

## Access and teardown

Kind publishes its API on an automatically allocated loopback port. The
application and datastore Services are internal. For dashboard access, use an
explicit owned kubeconfig and a loopback port-forward:

```sh
.local/bin/kubectl --kubeconfig .local/k8s/reviewer-01/kubeconfig \
  --context kind-sentinel-k8s-reviewer-01 -n sentinel \
  port-forward --address 127.0.0.1 service/web 38088:8080
```

Open `http://127.0.0.1:38088`. Avoid running this forward beside the Compose
demo, which owns the same port. No Ingress or ingress controller is installed.
Stop the port-forward before teardown.

```sh
make k8s-down RUN=reviewer-01
```

This deletes the owned test cluster and its in-cluster data. Verify the run ID
and preserve any evidence you need first.
