package policy_test

import (
	"fmt"
	"strings"
	"testing"

	"github.com/stretchr/testify/require"

	"github.com/6sLOGAN78/sentinel/tools/k8scheck/policy"
)

const upstream = "example.invalid/image:1@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
const owned = "sentinel-app:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"

func fixture(profile string) string {
	factor, minimum := 3, 2
	voters := "0@kafka-0.kafka-headless:9093,1@kafka-1.kafka-headless:9093,2@kafka-2.kafka-headless:9093"
	note := ""
	pdb := `
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata: {name: kafka, namespace: sentinel}
spec: {maxUnavailable: 1, selector: {matchLabels: {app: kafka}}}
`
	if profile == "kind" {
		factor, minimum, voters = 1, 1, "0@kafka-0.kafka-headless:9093"
		note = ", annotations: {sentinel.local/kafka-topology: single-broker-not-ha}"
		pdb = ""
	}

	var objects strings.Builder
	objects.WriteString("apiVersion: v1\nkind: Namespace\nmetadata: {name: sentinel}\n")
	fmt.Fprintf(&objects, `
---
apiVersion: v1
kind: ConfigMap
metadata: {name: kafka-topology, namespace: sentinel}
data:
  KAFKA_CONTROLLER_QUORUM_VOTERS: %q
  KAFKA_DEFAULT_REPLICATION_FACTOR: "%d"
  KAFKA_MIN_INSYNC_REPLICAS: "%d"
  KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR: "%d"
  KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR: "%d"
  KAFKA_TRANSACTION_STATE_LOG_MIN_ISR: "%d"
  KAFKA_SHARE_COORDINATOR_STATE_TOPIC_REPLICATION_FACTOR: "%d"
  KAFKA_SHARE_COORDINATOR_STATE_TOPIC_MIN_ISR: "%d"
---
apiVersion: v1
kind: ConfigMap
metadata: {name: kafka-topics, namespace: sentinel}
data: {TOPIC_REPLICATION_FACTOR: "%d", TOPIC_MIN_ISR: "%d"}
---
apiVersion: v1
kind: ConfigMap
metadata: {name: sentinel-config, namespace: sentinel}
data: {SENTINEL_PRIMARY.ENV: local}
`, voters, factor, minimum, factor, factor, minimum, factor, minimum, factor, minimum)
	addWorkloads(&objects, factor, note)
	addServices(&objects)
	objects.WriteString(pdb)

	return objects.String()
}

func addWorkloads(objects *strings.Builder, factor int, note string) {
	names := "ingest detector event-writer alert-writer query-api web redis prometheus grafana jaeger " +
		"kafka postgres clickhouse topic-init pg-migrate ch-migrate"
	for _, name := range strings.Fields(names) {
		kind, api, image := "Deployment", "apps/v1", upstream
		spec, metadata, more, pull := "  replicas: 1\n", "", "", ""
		switch name {
		case "ingest", "detector", "event-writer", "alert-writer", "query-api", "pg-migrate", "ch-migrate":
			image, pull = owned, "        imagePullPolicy: Never\n"
			if name != "ch-migrate" {
				more = "        envFrom:\n        - configMapRef: {name: sentinel-config}\n"
			}
		case "web":
			image = strings.Replace(owned, "sentinel-app:", "sentinel-web:", 1)
			pull = "        imagePullPolicy: Never\n"
		case "kafka":
			kind = "StatefulSet"
			metadata = note
			spec = fmt.Sprintf("  replicas: %d\n  serviceName: kafka-headless\n  podManagementPolicy: Parallel\n", factor)
			more = `        envFrom:
        - configMapRef: {name: kafka-topology}
        env:
        - {name: KAFKA_OFFSETS_RETENTION_MINUTES, value: "525600"}
        - {name: KAFKA_AUTO_CREATE_TOPICS_ENABLE, value: "false"}
        - name: KAFKA_NODE_ID
          valueFrom:
            fieldRef: {fieldPath: "metadata.labels['apps.kubernetes.io/pod-index']"}
`
		case "postgres", "clickhouse":
			kind = "StatefulSet"
		case "topic-init":
			more = "        envFrom:\n        - configMapRef: {name: kafka-topics}\n"
		}
		if strings.HasSuffix(name, "-migrate") || name == "topic-init" {
			kind, api = "Job", "batch/v1"
			spec = "  activeDeadlineSeconds: 300\n  backoffLimit: 6\n"
		}
		fmt.Fprintf(objects, "\n---\napiVersion: %s\nkind: %s\nmetadata: {name: %s, namespace: sentinel%s}\nspec:\n%s",
			api, kind, name, metadata, spec)
		addPod(objects, kind == "Job", name, image, pull, more)
	}
}

func addPod(objects *strings.Builder, job bool, name, image, pull, more string) {
	objects.WriteString(`  template:
    spec:
      automountServiceAccountToken: false
      enableServiceLinks: false
      terminationGracePeriodSeconds: 60
      securityContext: {runAsNonRoot: true, runAsUser: 1000, seccompProfile: {type: RuntimeDefault}}
`)
	if job {
		objects.WriteString("      restartPolicy: Never\n")
	}
	fmt.Fprintf(objects, "      containers:\n      - name: %s\n        image: %s\n%s%s", name, image, pull, more)
	objects.WriteString("        resources: {requests: {cpu: 50m, memory: 32Mi}, limits: {cpu: '1', memory: 1Gi}}\n")
	objects.WriteString("        securityContext: {allowPrivilegeEscalation: false, capabilities: {drop: [ALL]}}\n")
	if !job {
		for _, probe := range []string{"startupProbe", "livenessProbe", "readinessProbe"} {
			fmt.Fprintf(objects, "        %s: {httpGet: {path: /healthz, port: 8080}}\n", probe)
		}
	}
}

func addServices(objects *strings.Builder) {
	names := "ingest detector event-writer alert-writer query-api query-api-ops web kafka kafka-headless " +
		"postgres clickhouse redis prometheus grafana jaeger"
	for _, name := range strings.Fields(names) {
		fmt.Fprintf(objects, "\n---\napiVersion: v1\nkind: Service\nmetadata: {name: %s, namespace: sentinel}\n", name)
		if name == "kafka-headless" {
			objects.WriteString(`spec:
  type: ClusterIP
  clusterIP: None
  publishNotReadyAddresses: true
  selector: {app: kafka}
  ports: [{port: 9092}]
`)
		} else {
			fmt.Fprintf(objects, "spec: {type: ClusterIP, selector: {app: %s}, ports: [{port: 8080}]}\n", name)
		}
	}
}

func TestProfiles(t *testing.T) {
	t.Parallel()
	for _, profile := range []string{"base", "kind"} {
		require.NoError(t, policy.Check(strings.NewReader(fixture(profile)), profile))
	}
	require.Error(t, policy.Check(strings.NewReader(fixture("base")), "unknown"))
	require.Error(t, policy.Check(strings.NewReader(""), "kind"))
	require.Error(t, policy.Check(strings.NewReader(fixture("kind")), "base"))
	mutable := strings.Replace(fixture("kind"), "imagePullPolicy: Never", "imagePullPolicy: Always", 1)
	require.Error(t, policy.Check(strings.NewReader(mutable), "kind"))
}

func TestUnsafeManifestsFailWithoutExposingValues(t *testing.T) {
	t.Parallel()
	for _, tc := range []struct{ from, to string }{
		{"type: ClusterIP", "type: NodePort"},
		{"type: ClusterIP", "type: LoadBalancer"},
		{"type: ClusterIP", "type: ClusterIP, externalIPs: [192.0.2.1]"},
		{"port: 8080}]}", "port: 8080, nodePort: 31000}]}"},
		{"kind: ConfigMap", "kind: Secret"},
		{"SENTINEL_PRIMARY.ENV: local", "SENTINEL_PRIMARY.ENV: production"},
		{"SENTINEL_PRIMARY.ENV: local", "SENTINEL_PRIMARY.ENV: local, PASSWORD: synthetic-secret"},
		{"enableServiceLinks: false", "enableServiceLinks: true"},
		{"enableServiceLinks: false", "enableServiceLinks: false\n      hostNetwork: true"},
		{"enableServiceLinks: false", "enableServiceLinks: false\n      enableServiceLinks: false"},
		{"allowPrivilegeEscalation: false", "allowPrivilegeEscalation: true"},
		{"readinessProbe: {httpGet: {path: /healthz, port: 8080}}", "readinessProbe: {}"},
		{"ch-migrate, namespace:", "wrong-job, namespace:"},
		{"backoffLimit: 6", "backoffLimit: -1"},
		{"activeDeadlineSeconds: 300", "activeDeadlineSeconds: 3000"},
		{"TOPIC_MIN_ISR: \"2\"", "TOPIC_MIN_ISR: \"1\""},
		{owned, "sentinel-app:dev"},
		{upstream, "example.invalid/image:1"},
		{"cpu: 50m", "cpu: 2"},
		{"memory: 32Mi", "memory: malformed"},
		{"configMapRef: {name: kafka-topology}", "secretRef: {name: sentinel-secrets}"},
		{"KAFKA_OFFSETS_RETENTION_MINUTES, value: \"525600\"", "KAFKA_OFFSETS_RETENTION_MINUTES, value: \"7\""},
		{"name: KAFKA_NODE_ID", "name: AUTH_TOKEN\n          value: synthetic-secret\n        - name: KAFKA_NODE_ID"},
	} {
		t.Run(tc.to, func(t *testing.T) {
			t.Parallel()
			base := fixture("base")
			require.Contains(t, base, tc.from)
			err := policy.Check(strings.NewReader(strings.Replace(base, tc.from, tc.to, 1)), "base")
			require.Error(t, err)
			require.NotContains(t, err.Error(), "synthetic-secret")
		})
	}
}
