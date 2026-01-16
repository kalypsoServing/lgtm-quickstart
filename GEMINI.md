# GEMINI.md

This file provides context and guidance for Gemini when working with this repository.


## Project Overview

This repository orchestrates a complete **Grafana LGTM Stack** (Loki, Grafana, Tempo, Mimir) + **Pyroscope** + **MinIO** setup on a local **Kind** (Kubernetes in Docker) cluster. It is designed for observability engineering, testing distributed tracing, metrics, logs, and continuous profiling in a self-contained environment.

## Technology Stack

*   **Cluster**: Kind (Kubernetes in Docker), MetalLB/Cloud-Provider-Kind (for LoadBalancer).
*   **Orchestration**: Helm 3.x.
*   **Observability (LGTM)**:
    *   **Loki**: Logs.
    *   **Grafana**: Visualization.
    *   **Tempo**: Distributed Tracing.
    *   **Mimir**: Metrics (Long-term Prometheus storage).
*   **Profiling**: Pyroscope.
*   **Storage**: MinIO (S3-compatible object storage).
*   **Networking**: Istio (Ambient mode), Cert-Manager.
*   **Application**: Python (FastAPI) for testing instrumentation.

## Architecture

### Storage Strategy (MinIO)
A centralized, external MinIO instance (`minio.minio.svc.cluster.local:9000`) serves as the object storage backend for all LGTM components. Embedded MinIO instances within charts are strictly disabled.

*   **Buckets**: `tempo-bucket`, `loki-bucket`, `mimir-bucket`, `mimir-ruler`, `pyroscope-bucket`.
*   **Auth**: `access_key_id: rootuser`, `secret_access_key: rootpass123`.
*   **Protocol**: HTTP (`insecure: true`).

### Mimir Configuration
*   **Ingestion**: Uses Kafka for ingestion buffering with topic auto-creation.
*   **Coordination**: Uses **Memberlist** (gossip) instead of Etcd/Consul.
*   **Scaling**: Optimized for local dev (replicas set to 1).

### Network & Communication
*   **Namespaces**: Dedicated namespaces per component (`minio`, `tempo`, `mimir`, `pyroscope`, `grafana`).
*   **Access**: Services exposed via ClusterIP. External access via `kubectl port-forward` or Kind LoadBalancer.

## Directory Structure

*   **`values/`**: Helm value override files. **Critical**: These contain the S3/MinIO configuration patterns.
*   **`mimir-distributed/`**: A local Helm chart for Mimir.
*   **`sample-fastapi/`**: A reference Python application using `opentelemetry-instrumentation` and Pyroscope for end-to-end testing.
*   **`.gemini/skills/`**: Contains the `local-e2e-test` skill for automating cluster provisioning and testing.
*   **`.claude/`**: Configuration and skills for Claude (reference).

## Operational Guide

### 1. Cluster Provisioning
```bash
kind create cluster
sudo cloud-provider-kind
```

### 2. Installation Sequence (Strict Order)
Dependencies must be respected:
1.  **Cert-Manager**: `helm install ...` (Required for webhooks/TLS).
2.  **Istio**: `helm install ...` (Service Mesh).
3.  **MinIO**: `helm install ...` (Storage Backend - **Must be healthy before LGTM**).
4.  **LGTM Components**: Mimir, Tempo, Pyroscope (Can be parallel).
5.  **Grafana**: Installed last to configure data sources.

### 3. Accessing Services
*   **Grafana**: `http://localhost:3000` (User: `admin`, Password: via Secret).
    ```bash
    kubectl port-forward -n grafana svc/grafana 3000:80
    ```
*   **MinIO Console**: `http://localhost:9001` (User: `rootuser`, Pass: `rootpass123`).
    ```bash
    kubectl port-forward -n minio svc/minio-console 9001:9001
    ```

### 4. Verification
*   Check Pods: `kubectl get pods -A`
*   Test MinIO Connectivity:
    ```bash
    kubectl exec -n mimir <mimir-pod> -- wget -O- http://minio.minio.svc.cluster.local:9000
    ```

## Development Workflow

### Modifying Configuration
When editing files in `values/*.yaml`, adhere to the **Storage Configuration Pattern**:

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

### Testing with Sample App
The `sample-fastapi` app is used to verify profiling and tracing.
1.  Build/Run locally or deploy to Kind.
2.  Ensure Annotations are present for Pyroscope:
    ```yaml
    profiles.grafana.com/cpu.scrape: "true"
    profiles.grafana.com/memory.scrape: "true"
    ```

## Rules & Conventions

*   Always use Context7 MCP when I need library/API documentation, code generation, setup or configuration steps without me having to explicitly ask.
*   **Context7**: Use the `resolve-library-id` and `query-docs` tools for any library/API documentation needs (Helm, Kubernetes, Python libraries).
*   **Helm Values**: Always set `minio.enabled: false` in component charts to use the central MinIO.
*   **Resource Limits**: Keep resource requests low for Kind environment compatibility.
