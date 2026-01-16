# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Rules
* Always use Context7 MCP when I need library/API documentation, code generation, setup or configuration steps without me having to explicitly ask.

## Project Overview

This repository sets up a complete observability stack using Grafana's LGTM Stack (Loki, Grafana, Tempo, Mimir) + Pyroscope + MinIO on a local Kind cluster. All components use external MinIO as the S3-compatible object storage backend.

## Architecture

### Storage Architecture

**Centralized MinIO Backend**: All LGTM components use a single external MinIO instance (minio.minio.svc.cluster.local:9000) with separate buckets:
- `tempo-bucket` - Distributed traces
- `loki-bucket` - Log aggregation
- `mimir-bucket` - Metrics TSDB blocks
- `mimir-ruler` - Mimir ruler/alertmanager storage
- `pyroscope-bucket` - Continuous profiling data

**Authentication**: Shared credentials across all components:
- access_key_id: `rootuser`
- secret_access_key: `rootpass123`
- All S3 connections use `insecure: true` (HTTP not HTTPS)

### Mimir Special Configuration

Mimir uses Kafka for ingestion buffering:
- Kafka enabled with topic auto-creation
- Ingest storage pattern with 100 default partitions
- Memberlist (gossip protocol) for ring coordination instead of etcd/Consul
- Resource-optimized with all replicas set to 1

### Component Communication

- All components deployed in separate namespaces (minio, tempo, mimir, pyroscope, grafana)
- Services accessible via Kubernetes DNS (e.g., `minio.minio.svc.cluster.local`)
- Grafana and MinIO exposed via LoadBalancer for local access

## Common Commands

### Cluster Setup

```bash
# Create Kind cluster
kind create cluster
sudo cloud-provider-kind

# Install all components in order (from README.md)
# 1. cert-manager
# 2. istio (ambient mode)
# 3. minio
# 4. tempo, mimir, pyroscope, grafana
```

### Accessing Services

```bash
# Grafana (port 80 via LoadBalancer or port-forward)
kubectl port-forward -n grafana svc/grafana 3000:80

# MinIO Console (port 9001 via LoadBalancer)
kubectl port-forward -n minio svc/minio-console 9001:9001

# Check component status
kubectl get pods -n mimir
kubectl get pods -n tempo
kubectl get pods -n pyroscope
kubectl get pods -n grafana
```

### Debugging Storage Issues

```bash
# Check MinIO buckets
kubectl exec -n minio deploy/minio -- mc ls local/

# View component logs
kubectl logs -n mimir deployment/mimir-distributed-distributor
kubectl logs -n tempo deployment/tempo-distributed-distributor

# Verify S3 connectivity from pods
kubectl exec -n mimir deployment/mimir-distributed-querier -- wget -O- http://minio.minio.svc.cluster.local:9000
```

### Testing with Sample FastAPI App

The `sample-fastapi/` directory contains a Python application instrumented for profiling:

```bash
cd sample-fastapi
uv sync
uv run python main.py

# Deploy to cluster with profiling annotations
# profiles.grafana.com/memory.scrape: "true"
# profiles.grafana.com/cpu.scrape: "true"
```

## Values File Patterns

When modifying Helm values files in `values/`:

1. **Storage Configuration Pattern** - All components follow this structure:
   ```yaml
   storage:
     backend: s3
     s3:
       endpoint: minio.minio.svc.cluster.local:9000
       access_key_id: rootuser
       secret_access_key: rootpass123
       bucket_name: <component>-bucket
       insecure: true
   ```

2. **Disable Embedded MinIO** - Always set `minio.enabled: false` in component charts

3. **Resource Optimization** - All replicas are set to 1 for local Kind cluster with minimal resource requests

## Installation Order Dependencies

1. **cert-manager** - Required first for TLS cert management
2. **Istio** - Service mesh foundation (ambient mode)
3. **MinIO** - Must be running before LGTM components
4. **Tempo/Mimir/Pyroscope** - Can be installed in parallel after MinIO
5. **Grafana** - Install last to connect to all data sources

## Important Configuration Notes

- Mimir uses Kafka for ingest storage (`mimir.structuredConfig.ingest_storage.enabled: true`)
- All components use memberlist for ring coordination (lightweight gossip protocol)
- Tempo accepts OTLP (HTTP/gRPC) and Jaeger Thrift HTTP traces
- Pyroscope v1 storage layer is enabled (`architecture.storage.v1: true`)
- LoadBalancer services require cloud-provider-kind for local development

## Skill: local-e2e-test

Automates Kind cluster creation and E2E testing:

```bash
cd .claude/skills/local-e2e-test
make -C scripts create-cluster  # Create cluster
make -C scripts run-e2e-test    # Run tests
make -C scripts delete-cluster  # Clean up
```
