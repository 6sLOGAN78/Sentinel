# 0015. Package development Kubernetes with Kustomize

## Status

Accepted.

## Context

Compose serves local development. A Kubernetes reviewer needs reproducible
workloads, readiness checks, migrations, and a way to prove the real pipeline
without modifying an existing stack. A three-broker example alone would make
single-host evaluation harder.

## Decision

Use a Kustomize base and a single-node kind overlay in the `sentinel`
namespace. The base uses three KRaft brokers, RF=3 and minISR=2 with acks=all.
The kind overlay uses one broker, RF=1 and minISR=1. Keep Services private.
Bind the kind API and proposed web port-forward to loopback. Provision Secrets
out of band. Check in configuration and topic/init scripts, and require the
topic and migration Jobs to converge against retained storage.

Build the Go and React/nginx images from a clean checkout, including migrations
and client assets. Stage full Git SHA image tags, load the images into the owned
kind node, and verify pod image identity. Install verified, user-local kind and
kubectl from the [pin evidence](../../.planning/phases/06-kubernetes-hardening-docs/06-PIN-EVIDENCE.md).
Use static policy and the [owned kind lifecycle](../kubernetes.md) for validation.

## Consequences

The base can maintain Kafka write availability through a single broker failure
when the quorum and two in-sync copies remain. Shared failure domains undermine
that benefit. Kind and the single-instance datastores have no HA coverage.
Both profiles use local mode and internal plaintext. Production requires
production settings, edge TLS, PostgreSQL and Redis TLS, RBAC and
deployment-specific credential, network and storage controls. No ingress
controller is shipped.
