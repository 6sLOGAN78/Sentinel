// Package policy checks the security and deployment invariants Sentinel needs
// beyond Kubernetes API schema validation.
package policy

import (
	"bytes"
	"errors"
	"fmt"
	"io"
	"math"
	"regexp"
	"slices"
	"strconv"
	"strings"

	"go.yaml.in/yaml/v3"
)

const (
	namespace       = "sentinel"
	secret          = "sentinel-secrets"
	kindLocal       = "kind"
	maxRender       = 2 << 20
	maxSeconds      = 300
	maxReplicas     = 32
	maxJobRetries   = 6
	kib             = 1 << 10
	mib             = 1024 * kib
	gib             = 1024 * mib
	milli           = 0.001
	namespaceKind   = "Namespace"
	deploymentKind  = "Deployment"
	statefulKind    = "StatefulSet"
	jobKind         = "Job"
	clickhouseKey   = "SENTINEL_CLICKHOUSE_PASSWORD"
	ingestName      = "ingest"
	detectorName    = "detector"
	eventWriterName = "event-writer"
	alertWriterName = "alert-writer"
	queryName       = "query-api"
	queryOpsName    = "query-api-ops"
	kafkaName       = "kafka"
	pgMigrateName   = "pg-migrate"
	webName         = "web"
)

type object = map[string]any
type inventory map[string]map[string]object

func expectedResources() map[string][]string {
	return map[string][]string{
		namespaceKind: {namespace},
		deploymentKind: {
			ingestName, detectorName, eventWriterName, alertWriterName, queryName, webName,
			"redis", "prometheus", "grafana", "jaeger",
		},
		statefulKind: {kafkaName, "postgres", "clickhouse"},
		jobKind:      {"topic-init", pgMigrateName, "ch-migrate"},
		"Service": {
			ingestName, detectorName, eventWriterName, alertWriterName, queryName, queryOpsName, webName,
			kafkaName, "kafka-headless", "postgres", "clickhouse", "redis", "prometheus", "grafana", "jaeger",
		},
	}
}

func apiVersion(kind string) string {
	switch kind {
	case namespaceKind, "ConfigMap", "Service":
		return "v1"
	case deploymentKind, statefulKind:
		return "apps/v1"
	case jobKind:
		return "batch/v1"
	case "PodDisruptionBudget":
		return "policy/v1"
	default:
		return ""
	}
}

func credentialKey(name string) string {
	switch name {
	case "POSTGRES_PASSWORD", "SENTINEL_DATABASE.PASSWORD":
		return "SENTINEL_POSTGRES_PASSWORD"
	case "CLICKHOUSE_PASSWORD", "SENTINEL_CLICKHOUSE.PASSWORD", clickhouseKey:
		return clickhouseKey
	case "SENTINEL_AUTH.JWT_SECRET":
		return "SENTINEL_AUTH_JWT_SECRET"
	case "GF_SECURITY_ADMIN_PASSWORD":
		return "SENTINEL_GRAFANA_ADMIN_PASSWORD"
	default:
		return ""
	}
}

var (
	sensitive = regexp.MustCompile(`(?i)(password|secret|token|_key|private[_-]?key)$`)
	pinned    = regexp.MustCompile(`^[a-z0-9][a-z0-9./_:-]*:[a-zA-Z0-9][a-zA-Z0-9._-]*@sha256:[0-9a-f]{64}$`)
	owned     = regexp.MustCompile(`^sentinel-(app|web):[0-9a-f]{40}$`)
	nameRE    = regexp.MustCompile(`^[a-z0-9][a-z0-9-]{0,62}$`)
	quantity  = regexp.MustCompile(`^([0-9]+(?:\.[0-9]+)?)(m|Ki|Mi|Gi)?$`)
)

// Check validates either the three-broker base or the one-broker kind profile.
// Errors describe the violated policy without including rendered values.
func Check(reader io.Reader, profile string) error {
	if profile != "base" && profile != kindLocal {
		return errors.New("profile must be base or kind")
	}
	rendered, err := io.ReadAll(io.LimitReader(reader, maxRender+1))
	if err != nil || len(rendered) > maxRender {
		return errors.New("cannot read the bounded manifest stream")
	}
	expected := expectedResources()
	objects, err := parse(bytes.NewReader(rendered), expected)
	if err != nil {
		return err
	}
	if err = verifyInventory(objects, expected, profile); err != nil {
		return err
	}
	if err = verifyConfigMaps(objects["ConfigMap"]); err != nil {
		return err
	}
	for _, name := range expected["Service"] {
		if !privateService(spec(objects["Service"][name])) {
			return fmt.Errorf("service %s must use private ClusterIP ports", name)
		}
	}
	for _, kind := range []string{deploymentKind, statefulKind, jobKind} {
		for _, name := range expected[kind] {
			if err = verifyWorkload(objects, kind, name, profile); err != nil {
				return fmt.Errorf("%s %s: %w", kind, name, err)
			}
		}
	}
	return verifyKafka(objects, profile)
}

func parse(reader io.Reader, expected map[string][]string) (inventory, error) {
	objects := make(inventory)
	decoder := yaml.NewDecoder(reader)
	for {
		var doc object
		err := decoder.Decode(&doc)
		if errors.Is(err, io.EOF) {
			return objects, nil
		}
		if err != nil {
			return nil, errors.New("malformed YAML or duplicate mapping key")
		}
		if len(doc) == 0 {
			continue
		}
		kind := stringValue(doc["kind"])
		meta := asObject(doc["metadata"])
		name := stringValue(meta["name"])
		if apiVersion(kind) == "" || doc["apiVersion"] != apiVersion(kind) || !nameRE.MatchString(name) {
			return nil, errors.New("unsupported resource kind, API version or name")
		}
		if !validScope(kind, name, stringValue(meta["namespace"]), expected) {
			return nil, errors.New("unexpected resource or namespace")
		}
		if objects[kind] == nil {
			objects[kind] = make(map[string]object)
		}
		if _, exists := objects[kind][name]; exists {
			return nil, errors.New("duplicate Kubernetes resource")
		}
		objects[kind][name] = doc
	}
}

func validScope(kind, name, scope string, expected map[string][]string) bool {
	if kind == namespaceKind {
		return name == namespace && scope == ""
	}
	if scope != namespace {
		return false
	}
	switch kind {
	case "ConfigMap":
		return true
	case "PodDisruptionBudget":
		return name == kafkaName
	default:
		return slices.Contains(expected[kind], name)
	}
}

func verifyInventory(objects inventory, expected map[string][]string, profile string) error {
	for kind, names := range expected {
		for _, name := range names {
			if objects[kind][name] == nil {
				return fmt.Errorf("missing required %s %s", kind, name)
			}
		}
	}
	pdb := spec(objects["PodDisruptionBudget"][kafkaName])
	if profile == kindLocal && pdb != nil {
		return errors.New("kind must omit the Kafka disruption budget")
	}
	if profile == "base" && (pdb["maxUnavailable"] != 1 ||
		at(pdb, "selector", "matchLabels")["app"] != kafkaName) {
		return errors.New("base must have a Kafka disruption budget with maxUnavailable 1")
	}
	return nil
}

func configData(maps map[string]object, base string) (object, error) {
	var data object
	for name, config := range maps {
		if name == base || strings.HasPrefix(name, base+"-") {
			candidate := asObject(config["data"])
			if data != nil || candidate == nil {
				return nil, errors.New("missing or ambiguous generated configuration")
			}
			data = candidate
		}
	}
	if data == nil {
		return nil, errors.New("missing required generated configuration")
	}
	return data, nil
}

func verifyConfigMaps(maps map[string]object) error {
	for _, config := range maps {
		if config["binaryData"] != nil {
			return errors.New("binary ConfigMap data is not permitted")
		}
		for key, value := range asObject(config["data"]) {
			if _, ok := value.(string); !ok || sensitive.MatchString(key) {
				return errors.New("ConfigMap data must be text and may not contain credential keys")
			}
		}
	}
	config, err := configData(maps, "sentinel-config")
	if err != nil || config["SENTINEL_PRIMARY.ENV"] != "local" {
		return errors.New("the Sentinel configuration must explicitly select local mode")
	}
	return nil
}

func privateService(s object) bool {
	if s["type"] != "ClusterIP" || s["externalName"] != nil || s["loadBalancerIP"] != nil ||
		s["externalIPs"] != nil || len(asObject(s["selector"])) == 0 {
		return false
	}
	ports := asList(s["ports"])
	for _, entry := range ports {
		port := asObject(entry)
		if !positiveInt(port["port"], math.MaxUint16) || port["nodePort"] != nil {
			return false
		}
	}
	return len(ports) > 0
}

func verifyWorkload(objects inventory, kind, name, profile string) error {
	s := spec(objects[kind][name])
	pod := at(s, "template", "spec")
	if kind == jobKind {
		if !positiveInt(s["activeDeadlineSeconds"], maxSeconds) ||
			!positiveInt(s["backoffLimit"], maxJobRetries) || pod["restartPolicy"] != "Never" {
			return errors.New("job needs bounded deadline and retries")
		}
	} else if !positiveInt(s["replicas"], maxReplicas) {
		return errors.New("workload needs explicit bounded replicas")
	}
	if isApp(name) && !positiveInt(pod["terminationGracePeriodSeconds"], maxSeconds) {
		return errors.New("application termination grace is invalid")
	}
	if isApp(name) && intValue(pod["terminationGracePeriodSeconds"]) < 40 {
		return errors.New("application termination grace is under 40 seconds")
	}
	if err := verifyPod(pod, objects["ConfigMap"]); err != nil {
		return err
	}
	containers := asList(pod["containers"])
	if len(containers) == 0 {
		return errors.New("missing container")
	}
	for _, entry := range containers {
		if err := verifyContainer(asObject(entry), objects["ConfigMap"], name, profile, kind != jobKind); err != nil {
			return err
		}
	}
	for _, entry := range asList(pod["initContainers"]) {
		if err := verifyContainer(asObject(entry), objects["ConfigMap"], name, profile, false); err != nil {
			return err
		}
	}
	return nil
}

func verifyPod(pod object, maps map[string]object) error {
	if pod["enableServiceLinks"] != false || pod["automountServiceAccountToken"] != false ||
		pod["hostNetwork"] == true || pod["hostPID"] == true || pod["hostIPC"] == true {
		return errors.New("pod must disable service links, service account mounts and host namespaces")
	}
	security := asObject(pod["securityContext"])
	if security["runAsNonRoot"] != true || !positiveInt(security["runAsUser"], math.MaxInt32) ||
		at(security, "seccompProfile")["type"] != "RuntimeDefault" {
		return errors.New("pod requires an explicit non-root user and RuntimeDefault seccomp")
	}
	for _, entry := range asList(pod["volumes"]) {
		volume := asObject(entry)
		if len(volume) != 2 || volume["name"] == nil {
			return errors.New("pod volume must declare one permitted source")
		}
		config := asObject(volume["configMap"])
		if volume["emptyDir"] != nil || volume["persistentVolumeClaim"] != nil {
			continue
		}
		if config == nil || maps[stringValue(config["name"])] == nil || config["optional"] == true {
			return errors.New("pod volume must be temporary, a PVC or a required ConfigMap")
		}
	}
	return nil
}

func verifyContainer(container object, maps map[string]object, workload, profile string, probes bool) error {
	security := asObject(container["securityContext"])
	drop := asList(at(security, "capabilities")["drop"])
	if security["allowPrivilegeEscalation"] != false || security["privileged"] == true ||
		security["runAsNonRoot"] == false || security["runAsUser"] == 0 || len(drop) != 1 || drop[0] != "ALL" ||
		len(asList(at(security, "capabilities")["add"])) != 0 || security["seccompProfile"] != nil {
		return errors.New("container must drop all capabilities and prevent privilege escalation")
	}
	if (isApp(workload) || workload == pgMigrateName) && !envFromConfig(container, "sentinel-config") {
		return errors.New("container must consume the local Sentinel configuration")
	}
	if !validImage(container, workload, profile) {
		return errors.New("container image or pull policy is invalid")
	}
	if !boundedResources(asObject(container["resources"])) {
		return errors.New("container needs valid CPU and memory requests and limits")
	}
	for _, port := range asList(container["ports"]) {
		if asObject(port)["hostPort"] != nil || asObject(port)["hostIP"] != nil {
			return errors.New("container host ports and IPs are forbidden")
		}
	}
	if probes {
		for _, key := range []string{"startupProbe", "readinessProbe", "livenessProbe"} {
			if !validProbe(asObject(container[key])) {
				return fmt.Errorf("container has an invalid or missing %s", key)
			}
		}
	}
	return verifyEnv(container, maps)
}

func isApp(name string) bool {
	switch name {
	case ingestName, detectorName, eventWriterName, alertWriterName, queryName:
		return true
	default:
		return false
	}
}

func validImage(c object, workload, profile string) bool {
	image := stringValue(c["image"])
	if isApp(workload) || workload == webName || workload == pgMigrateName || workload == "ch-migrate" {
		prefix := "sentinel-app:"
		if workload == webName {
			prefix = "sentinel-web:"
		}
		return strings.HasPrefix(image, prefix) && owned.MatchString(image) &&
			(profile != kindLocal || c["imagePullPolicy"] == "Never")
	}
	return pinned.MatchString(image) && !strings.Contains(image, ":latest@")
}

func boundedResources(resources object) bool {
	for _, name := range []string{"cpu", "memory"} {
		request := resourceValue(at(resources, "requests")[name], name)
		limit := resourceValue(at(resources, "limits")[name], name)
		if request <= 0 || limit <= 0 || request > limit {
			return false
		}
	}
	return true
}

func resourceValue(value any, resource string) float64 {
	parts := quantity.FindStringSubmatch(fmt.Sprint(value))
	if len(parts) == 0 {
		return 0
	}
	scale := map[string]float64{"": 1, "m": milli}
	if resource == "memory" {
		scale = map[string]float64{"": 1, "Ki": kib, "Mi": mib, "Gi": gib}
	}
	number, err := strconv.ParseFloat(parts[1], 64)
	if err != nil {
		return 0
	}
	return number * scale[parts[2]]
}

func validProbe(probe object) bool {
	for _, key := range []string{"timeoutSeconds", "periodSeconds", "successThreshold", "failureThreshold"} {
		if probe[key] != nil && !positiveInt(probe[key], maxSeconds) {
			return false
		}
	}
	http, tcp, exec := asObject(probe["httpGet"]), asObject(probe["tcpSocket"]), asObject(probe["exec"])
	switch {
	case http != nil:
		return tcp == nil && exec == nil && strings.HasPrefix(stringValue(http["path"]), "/") && probePort(http["port"])
	case tcp != nil:
		return exec == nil && probePort(tcp["port"])
	case exec != nil:
		command := asList(exec["command"])
		return len(command) > 0 && stringValue(command[0]) != ""
	default:
		return false
	}
}

func probePort(value any) bool {
	return positiveInt(value, math.MaxUint16) || nameRE.MatchString(stringValue(value))
}

func verifyEnv(container object, maps map[string]object) error {
	for _, entry := range asList(container["envFrom"]) {
		ref := asObject(entry)
		source := asObject(ref["configMapRef"])
		if len(ref) != 1 || source == nil || maps[stringValue(source["name"])] == nil || source["optional"] == true {
			return errors.New("envFrom requires an unprefixed non-secret ConfigMap")
		}
	}
	seen := make(map[string]bool)
	for _, entry := range asList(container["env"]) {
		env := asObject(entry)
		name := stringValue(env["name"])
		if name == "" || seen[name] {
			return errors.New("environment variable name is empty or duplicated")
		}
		seen[name] = true
		if !validEnvEntry(env, name, maps) {
			return errors.New("unsafe environment value or credential reference")
		}
	}
	return nil
}

func validEnvEntry(env object, name string, maps map[string]object) bool {
	from := asObject(env["valueFrom"])
	if sensitive.MatchString(name) {
		secretRef := asObject(from["secretKeyRef"])
		key := credentialKey(name)
		return key != "" && len(from) == 1 && env["value"] == nil &&
			secretRef["name"] == secret && secretRef["key"] == key && secretRef["optional"] != true
	}
	if name == "SENTINEL_PRIMARY.ENV" {
		return env["value"] == "local" && from == nil
	}
	if from["secretKeyRef"] != nil {
		return false
	}
	if config := asObject(from["configMapKeyRef"]); config != nil {
		return asObject(maps[stringValue(config["name"])]["data"])[stringValue(config["key"])] != nil &&
			config["optional"] != true
	}
	return true
}

func verifyKafka(objects inventory, profile string) error {
	kafka := objects[statefulKind][kafkaName]
	s := spec(kafka)
	configs := objects["ConfigMap"]
	topology, topErr := configData(configs, "kafka-topology")
	topics, topicErr := configData(configs, "kafka-topics")
	if topErr != nil || topicErr != nil {
		return errors.New("the Kafka topology and topic settings are required")
	}
	replicas, minimum := 3, "2"
	if profile == kindLocal {
		replicas, minimum = 1, "1"
		if at(kafka, "metadata", "annotations")["sentinel.local/kafka-topology"] != "single-broker-not-ha" {
			return errors.New("kind must label Kafka single-broker-not-ha")
		}
	}
	if s["replicas"] != replicas || s["podManagementPolicy"] != "Parallel" || s["serviceName"] != "kafka-headless" {
		return errors.New("the Kafka replicas or StatefulSet identity do not match the profile")
	}
	peer := spec(objects["Service"]["kafka-headless"])
	if peer["clusterIP"] != "None" || peer["publishNotReadyAddresses"] != true {
		return errors.New("the Kafka peers require headless DNS before readiness")
	}
	if !kafkaSettings(topology, topics, replicas, minimum) || !kafkaContainer(objects, topology, topics) {
		return errors.New("the Kafka voters, retention, ConfigMap links or replication settings do not match the profile")
	}
	return nil
}

func kafkaSettings(topology, topics object, count int, minimum string) bool {
	voters := make([]string, count)
	for index := range voters {
		voters[index] = fmt.Sprintf("%d@kafka-%d.kafka-headless:9093", index, index)
	}
	if topology["KAFKA_CONTROLLER_QUORUM_VOTERS"] != strings.Join(voters, ",") {
		return false
	}
	replicas := strconv.Itoa(count)
	for _, key := range []string{
		"KAFKA_DEFAULT_REPLICATION_FACTOR",
		"KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR",
		"KAFKA_TRANSACTION_STATE_LOG_REPLICATION_FACTOR",
		"KAFKA_SHARE_COORDINATOR_STATE_TOPIC_REPLICATION_FACTOR",
	} {
		if topology[key] != replicas {
			return false
		}
	}
	for _, key := range []string{
		"KAFKA_MIN_INSYNC_REPLICAS",
		"KAFKA_TRANSACTION_STATE_LOG_MIN_ISR",
		"KAFKA_SHARE_COORDINATOR_STATE_TOPIC_MIN_ISR",
	} {
		if topology[key] != minimum {
			return false
		}
	}
	return topics["TOPIC_REPLICATION_FACTOR"] == replicas && topics["TOPIC_MIN_ISR"] == minimum
}

func kafkaContainer(objects inventory, topology, topics object) bool {
	broker := firstContainer(objects[statefulKind][kafkaName])
	job := firstContainer(objects[jobKind]["topic-init"])
	settings := map[string]object{}
	for _, item := range asList(broker["env"]) {
		entry := asObject(item)
		name := stringValue(entry["name"])
		if topology[name] != nil {
			return false
		}
		settings[name] = entry
	}
	for _, item := range asList(job["env"]) {
		if topics[stringValue(asObject(item)["name"])] != nil {
			return false
		}
	}
	nodeID := at(settings["KAFKA_NODE_ID"], "valueFrom", "fieldRef")
	if settings["KAFKA_OFFSETS_RETENTION_MINUTES"]["value"] != "525600" ||
		settings["KAFKA_AUTO_CREATE_TOPICS_ENABLE"]["value"] != "false" ||
		nodeID["fieldPath"] != "metadata.labels['apps.kubernetes.io/pod-index']" {
		return false
	}
	return len(asList(broker["envFrom"])) == 1 && len(asList(job["envFrom"])) == 1 &&
		envFromConfig(broker, "kafka-topology") && envFromConfig(job, "kafka-topics")
}

func firstContainer(doc object) object {
	containers := asList(at(doc, "spec", "template", "spec")["containers"])
	if len(containers) == 0 {
		return nil
	}
	return asObject(containers[0])
}

func envFromConfig(container object, base string) bool {
	for _, item := range asList(container["envFrom"]) {
		name := stringValue(at(asObject(item), "configMapRef")["name"])
		if name == base || strings.HasPrefix(name, base+"-") {
			return true
		}
	}
	return false
}

func spec(doc object) object { return asObject(doc["spec"]) }

func at(doc object, keys ...string) object {
	for _, key := range keys {
		doc = asObject(doc[key])
	}
	return doc
}

func asObject(value any) object {
	mapped, _ := value.(map[string]any)
	return mapped
}

func asList(value any) []any {
	list, _ := value.([]any)
	return list
}

func stringValue(value any) string {
	text, _ := value.(string)
	return text
}

func intValue(value any) int {
	number, _ := value.(int)
	return number
}

func positiveInt(value any, upper int) bool {
	number := intValue(value)
	return number > 0 && number <= upper
}
