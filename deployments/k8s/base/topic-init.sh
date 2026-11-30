#!/usr/bin/env bash
# Create missing topics and converge mutable policy without changing topology.
set -euo pipefail

fail() { printf 'topic-init: %s\n' "$*" >&2; exit 1; }

replicas="${TOPIC_REPLICATION_FACTOR:-}"
minimum="${TOPIC_MIN_ISR:-}"
[[ "$replicas" =~ ^[1-3]$ ]] || fail "TOPIC_REPLICATION_FACTOR must be an integer from 1 through 3"
[[ "$minimum" =~ ^[1-3]$ ]] && (( minimum <= replicas )) ||
  fail "TOPIC_MIN_ISR must be between 1 and TOPIC_REPLICATION_FACTOR"

events_parts="${EVENTS_PARTITIONS:-6}"
alerts_parts="${ALERTS_PARTITIONS:-3}"
events_retention="${EVENTS_RETENTION_MS:-86400000}"
alerts_retention="${ALERTS_RETENTION_MS:-604800000}"
dlq_retention="${DLQ_RETENTION_MS:-604800000}"
for parts in "$events_parts" "$alerts_parts"; do
  [[ "$parts" =~ ^[1-9][0-9]*$ ]] || fail "partition count must be a positive integer"
done
for retention in "$events_retention" "$alerts_retention" "$dlq_retention"; do
  [[ "$retention" =~ ^(-1|[0-9]+)$ ]] || fail "retention must be -1 or a non-negative integer"
done

bin="${KAFKA_BIN_DIR:-/opt/kafka/bin}"
bootstrap="${KAFKA_BOOTSTRAP_SERVERS:?set KAFKA_BOOTSTRAP_SERVERS}"
export KAFKA_HEAP_OPTS="-Xms32m -Xmx128m"

wait_for_brokers() {
  local attempt output
  for ((attempt = 1; attempt <= 8; attempt++)); do
    if output="$(timeout --kill-after=2s 8s "$bin/kafka-broker-api-versions.sh" --bootstrap-server "$bootstrap" 2>/dev/null)" &&
       awk -v needed="$replicas" 'index($0, " -> (") {count++} END {exit !(count >= needed)}' <<<"$output"; then
      return
    fi
    if (( attempt < 8 )); then
      sleep 2
    fi
  done
  fail "cannot reach $replicas registered Kafka brokers"
}

kafka() {
  local tool="$1"
  shift
  timeout --kill-after=2s 20s "$bin/kafka-$tool.sh" --bootstrap-server "$bootstrap" "$@"
}

ensure_topic() {
  local name="$1" parts="$2" retention="$3" description
  kafka topics --create --if-not-exists --topic "$name" --partitions "$parts" \
    --replication-factor "$replicas" --config "retention.ms=$retention" \
    --config "min.insync.replicas=$minimum"
  description="$(kafka topics --describe --topic "$name")"
  if ! grep -Eq "PartitionCount:[[:space:]]*$parts([[:space:]]|$)" <<<"$description" ||
     ! grep -Eq "ReplicationFactor:[[:space:]]*$replicas([[:space:]]|$)" <<<"$description"; then
    fail "$name partition or replication mismatch. Follow the documented migration or owned reset procedure."
  fi
  kafka configs --entity-type topics --entity-name "$name" --alter \
    --add-config "retention.ms=$retention,min.insync.replicas=$minimum"
  printf 'topic-init: %s ready (partitions=%s RF=%s minISR=%s)\n' "$name" "$parts" "$replicas" "$minimum"
}

wait_for_brokers
ensure_topic security.events.v1 "$events_parts" "$events_retention"
ensure_topic security.alerts.v1 "$alerts_parts" "$alerts_retention"
ensure_topic security.events.dlq.v1 1 "$dlq_retention"
