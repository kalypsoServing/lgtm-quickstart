# Debug Log - LGTM Stack 설치 과정 문제 해결

이 문서는 Grafana LGTM Stack + Pyroscope + MinIO를 Kind 클러스터에 설치하는 과정에서 발생한 문제들과 해결 방법을 기록합니다.

## 목차
- [Mimir](#mimir)
- [Pyroscope](#pyroscope)
  - [eBPF 프로파일링 실패](#ebpf-프로파일링-실패)
  - [Storage v2 마이그레이션](#storage-v2-마이그레이션)

---

## Mimir

### 문제 1: Ruler Storage 인증 실패

**증상:**
```
mimir-distributed-ruler Pod가 CrashLoopBackOff 상태
에러: "The Access Key Id you provided does not exist in our records"
```

**원인:**
`values/mimir-values.yaml`의 `ruler_storage` 섹션에서 `access_key_id`와 `secret_access_key` 값이 서로 바뀌어 있었음.

**문제 코드 (Line 71-72):**
```yaml
ruler_storage:
  s3:
    endpoint: minio.minio.svc.cluster.local:9000
    bucket_name: mimir-ruler
    secret_access_key: "rootuser"      # 잘못됨
    access_key_id: "rootpass123"       # 잘못됨
    insecure: true
```

**해결 방법:**
```yaml
ruler_storage:
  s3:
    endpoint: minio.minio.svc.cluster.local:9000
    bucket_name: mimir-ruler
    access_key_id: "rootuser"          # 수정
    secret_access_key: "rootpass123"   # 수정
    insecure: true
```

**적용:**
```bash
helm upgrade -i --create-namespace -n mimir mimir-distributed grafana/mimir-distributed \
  --version 6.0.5 \
  --values ./values/mimir-values.yaml
```

**결과:**
- mimir-distributed-ruler Pod 정상 실행됨

---

## Pyroscope

### eBPF 프로파일링 실패

**목표:**
DaemonSet으로 Grafana Alloy를 배포하여 eBPF 기반 no-code 프로파일링 구현

**시도 1: 기본 eBPF 설정**

**증상:**
```
Error: failed to mount tracefs: operation not permitted
Error: unable to read kallsyms addresses - check capabilities
```

**시도한 해결책:**
1. `privileged: true` 추가
2. `hostPID: true`, `hostNetwork: true` 추가
3. capabilities에 `SYS_ADMIN`, `SYS_PTRACE`, `SYS_RESOURCE` 추가
4. `/sys/kernel/debug` 볼륨 마운트
5. `/proc/kallsyms` 볼륨 마운트

**최종 설정:**
```yaml
securityContext:
  privileged: true
  capabilities:
    add:
      - SYS_ADMIN
      - SYS_PTRACE
      - SYS_RESOURCE

hostPID: true
hostNetwork: true

volumeMounts:
  - name: debugfs
    mountPath: /sys/kernel/debug
  - name: kallsyms
    mountPath: /proc/kallsyms

volumes:
  - name: debugfs
    hostPath:
      path: /sys/kernel/debug
      type: Directory
  - name: kallsyms
    hostPath:
      path: /proc/kallsyms
      type: File
```

**결과:**
❌ 여전히 실패

**근본 원인:**
Kind 클러스터는 Docker 컨테이너 내부에서 실행되므로 호스트 커널에 대한 직접적인 접근이 제한됨. eBPF는 커널 레벨 기능이므로 Kind 환경에서는 정상 작동하지 않음.

**최종 결정:**
eBPF 방식 포기 → **Annotation 기반 프로파일링**으로 전환

---

### Annotation 기반 프로파일링 구현

**방법:**
Pyroscope Helm chart에 내장된 Grafana Alloy를 StatefulSet으로 배포하여 Kubernetes Service Discovery 사용

**설정 (values/pyroscope-values.yaml:22-28):**
```yaml
alloy:
  enabled: true
  controller:
    type: "statefulset"
    replicas: 1
```

**사용 방법:**
애플리케이션 Deployment에 annotation 추가:
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-app
spec:
  template:
    metadata:
      annotations:
        profiles.grafana.com/cpu.scrape: "true"
        profiles.grafana.com/cpu.port: "8080"
        profiles.grafana.com/memory.scrape: "true"
        profiles.grafana.com/memory.port: "8080"
```

**결과:**
✅ 성공 - Alloy가 annotation을 기반으로 `/debug/pprof` 엔드포인트 자동 스크래핑

---

### Storage v2 마이그레이션

Pyroscope를 v2 storage architecture로 마이그레이션하는 과정에서 여러 문제 발생.

#### 문제 1: metastore 필드 인식 불가

**증상:**
```
Error: INSTALLATION FAILED: unable to build kubernetes objects from release manifest
field metastore not found in type pyroscope.StorageConfig
```

**문제 코드:**
```yaml
pyroscope:
  structuredConfig:
    storage:
      backend: s3
      metastore:  # 잘못된 필드
        backend: s3
```

**원인:**
`metastore` 필드는 Pyroscope 설정의 최상위 레벨이 아닌 `storage` 내부에 위치할 수 없음.

**해결 방법:**
metastore 설정 제거하고 기본 storage 설정만 사용:
```yaml
storage:
  backend: s3
  s3:
    endpoint: minio.minio.svc.cluster.local:9000
    bucket_name: pyroscope-data
    access_key_id: rootuser
    secret_access_key: rootpass123
    insecure: true
    signature_version: v4
```

---

#### 문제 2: queryBackendFrom "auto" 값 에러

**증상:**
```
Error: invalid value "auto" for flag -enable-query-backend-from:
failed to parse time: time: invalid duration "auto"
```

**문제 코드:**
```yaml
architecture:
  storage:
    migration:
      queryBackend: true
      queryBackendFrom: "auto"
```

**원인:**
`queryBackendFrom` 플래그는 시간 값(duration)을 기대하는데 "auto" 문자열을 받아서 파싱 실패.

**해결 방법:**
빈 문자열로 변경 (= 모든 쿼리에서 v2 사용):
```yaml
architecture:
  storage:
    migration:
      queryBackend: true
      queryBackendFrom: ""  # 빈 문자열 = 모든 쿼리에 v2 사용
```

---

#### 문제 3: ConfigMap 마운트 에러

**증상:**
```
Error: failed to create containerd task: failed to create shim task:
OCI runtime create failed: runc create failed: unable to start container process:
error during container init: error mounting "/var/lib/kubelet/pods/.../config.yaml"
to rootfs at "/etc/pyroscope/config.yaml":
mount /var/lib/kubelet/pods/.../config.yaml (via /proc/self/fd/6):
no such file or directory
```

**원인:**
Helm chart 업그레이드 과정에서 기존 ConfigMap이 삭제되지 않고 남아있어 충돌 발생.

**해결 방법:**
기존 ConfigMap 수동 삭제 후 재설치:
```bash
kubectl delete configmap -n pyroscope pyroscope-config
kubectl delete configmap -n pyroscope pyroscope-overrides-config

helm upgrade -i -n pyroscope --create-namespace pyroscope grafana/pyroscope \
  --version 1.17.0 \
  --values ./values/pyroscope-values.yaml
```

**결과:**
✅ ConfigMap 재생성 및 정상 마운트

---

#### 문제 4: v2-only 모드에서 CrashLoopBackOff

**시도한 설정:**
```yaml
architecture:
  storage:
    v1: false  # v1 비활성화
    v2: true   # v2만 활성화
    migration:
      ingesterWeight: 0.0
      segmentWriterWeight: 1.0
```

**증상:**
```
NAME          READY   STATUS             RESTARTS      AGE
pyroscope-0   0/1     CrashLoopBackOff   4 (55s ago)   3m9s
```

**로그:**
Pod이 지속적으로 재시작하며 Ready 상태에 도달하지 못함.

**원인:**
v1에서 v2로 완전 전환 시 데이터 마이그레이션이 완료되지 않은 상태에서 v1을 비활성화하면 시스템 불안정.

**최종 해결 방법:**
**Hybrid 모드** (v1과 v2 동시 실행)로 변경:
```yaml
architecture:
  storage:
    v1: true   # v1 유지
    v2: true   # v2 활성화
    migration:
      ingesterWeight: 0.5      # v1으로 50% 트래픽
      segmentWriterWeight: 0.5  # v2로 50% 트래픽
      queryBackend: true
      queryBackendFrom: ""
```

**MinIO 버킷 설정:**
```yaml
buckets:
  - name: pyroscope-data   # v2 프로파일 데이터 저장
  - name: pyroscope-admin  # v2 메타데이터 저장
```

**결과:**
```
NAME                READY   STATUS    RESTARTS   AGE
pyroscope-0         1/1     Running   0          110s
pyroscope-alloy-0   2/2     Running   0          3m26s
```

✅ 성공 - Hybrid 모드로 안정적 실행

**로그 확인:**
```bash
kubectl logs -n pyroscope pyroscope-0 --tail=50
```

v1 ingester와 v2 segment-writer가 모두 활성화되어 트래픽 처리 중:
- `ingester.v1.IngesterService/Push` - v1 데이터 수집
- `segmentwriter.v1.SegmentWriterService/Push` - v2 세그먼트 작성
- `metastore.v1.IndexService/AddBlock` - v2 메타데이터 인덱싱

---

### v2 완전 전환 가이드

Hybrid 모드에서 v2 성능 확인 후 완전 전환하려면:

1. **트래픽을 v2로 점진적 이동:**
```yaml
migration:
  ingesterWeight: 0.2      # v1: 20%
  segmentWriterWeight: 0.8  # v2: 80%
```

2. **v2 성능 모니터링:**
- Grafana에서 Pyroscope 쿼리 성능 확인
- MinIO bucket 사용량 확인

3. **v2-only 모드로 전환:**
```yaml
architecture:
  storage:
    v1: false
    v2: true
    migration:
      ingesterWeight: 0.0
      segmentWriterWeight: 1.0
```

4. **적용:**
```bash
helm upgrade -i -n pyroscope pyroscope grafana/pyroscope \
  --version 1.17.0 \
  --values ./values/pyroscope-values.yaml
```

---

## 참고사항

### Kind 클러스터 제약사항

1. **eBPF 기능 제한:**
   - Kind는 Docker 컨테이너 내에서 실행되어 호스트 커널 접근 제한
   - eBPF 기반 프로파일링 불가능
   - 대안: Annotation 기반 프로파일링 사용

2. **LoadBalancer 서비스:**
   - cloud-provider-kind 없이는 EXTERNAL-IP가 Pending 상태
   - Port-forward 또는 NodePort 사용 권장

### 디버깅 유용 명령어

```bash
# Pod 상태 확인
kubectl get pods -n <namespace>

# Pod 로그 확인
kubectl logs -n <namespace> <pod-name> --tail=100 -f

# ConfigMap 확인
kubectl get configmap -n <namespace>
kubectl describe configmap -n <namespace> <configmap-name>

# 리소스 재설치
helm uninstall -n <namespace> <release-name>
kubectl delete namespace <namespace>
helm upgrade -i -n <namespace> --create-namespace <release-name> <chart> \
  --values ./values/<values-file>.yaml

# MinIO 버킷 확인
kubectl port-forward -n minio svc/minio-console 9001:9001
# http://localhost:9001 접속 (rootuser / rootpass123)
```

---

## 결론

모든 컴포넌트가 정상적으로 실행 중:

| 컴포넌트 | 상태 | 주요 이슈 |
|---------|------|----------|
| Mimir | ✅ Running | Ruler storage credentials 스왑 |
| Pyroscope | ✅ Running (Hybrid v1+v2) | eBPF 불가, v2 마이그레이션 설정 |
| Tempo | ✅ Running | 없음 |
| Grafana | ✅ Running | 없음 |
| MinIO | ✅ Running | 없음 |
| Istio | ✅ Running | 없음 |
| Cert-Manager | ✅ Running | 없음 |

**최종 권장사항:**
- Pyroscope는 Hybrid 모드로 운영하며 v2 성능 모니터링
- 프로덕션 환경에서는 실제 Kubernetes 클러스터 사용 (eBPF 지원)
- MinIO는 프로덕션에서 고가용성 모드로 전환 필요

---

## OpenTelemetry Auto-Instrumentation

### 문제: Trace 데이터가 otel-collector로 전송되지 않음

**환경:**
- Application: sample-fastapi (Python 3.14 + FastAPI)
- OTel Operator: 0.141.0
- Auto-instrumentation: Python (ghcr.io/open-telemetry/opentelemetry-operator/autoinstrumentation-python:0.60b0)
- Collector: otel-collector (observability namespace)

**증상:**
```
- sample-fastapi에서 /predict 엔드포인트 호출 시 trace가 생성되지 않음
- otel-collector debug exporter에서 metrics는 수신되지만 traces는 수신되지 않음
- FastAPI 로그에 OpenTelemetry 관련 메시지가 없음
```

---

#### 문제 1: TracerProvider 덮어쓰기 ❌

**위치:** `sample-fastapi/telemetry.py` - `setup_telemetry()` 함수

**원인:**
```python
# 잘못된 코드
def setup_telemetry(app_name: str = "sample-fastapi"):
    provider = TracerProvider()  # 새로운 provider 생성
    provider.add_span_processor(PyroscopeSpanProcessor())
    trace.set_tracer_provider(provider)  # ❌ Auto-instrumentation provider 덮어씀
```

**문제점:**
1. Auto-instrumentation이 OTLP exporter가 포함된 TracerProvider를 자동으로 설정함
2. `setup_telemetry()`에서 새로운 TracerProvider를 생성하여 기존 것을 덮어씀
3. 새 provider에는 Pyroscope processor만 있고 OTLP exporter가 없음
4. **결과:** Trace가 otel-collector로 전송되지 않음

**해결 방법:**
```python
# 수정된 코드
def setup_telemetry(app_name: str = "sample-fastapi"):
    """
    Initialize Pyroscope profiling.

    Note: OpenTelemetry는 auto-instrumentation에 의해 자동으로 설정됩니다.
    이 함수는 Pyroscope만 설정합니다.
    """
    # Pyroscope 설정
    pyroscope.configure(
        application_name=app_name,
        server_address=pyroscope_server,
        tags={"env": os.getenv("ENV", "production")}
    )

    # Auto-instrumentation이 설정한 TracerProvider에 Pyroscope processor만 추가
    try:
        provider = trace.get_tracer_provider()
        if hasattr(provider, 'add_span_processor'):
            provider.add_span_processor(PyroscopeSpanProcessor())
            logger.info("Pyroscope span processor added")
    except Exception as e:
        logger.warning(f"Could not add Pyroscope span processor: {e}")
```

**환경 변수 확인:**
```bash
$ kubectl exec -n default deployment/sample-fastapi -- env | grep OTEL

OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector-collector.observability.svc.cluster.local:4318
OTEL_TRACES_EXPORTER=otlp
OTEL_SERVICE_NAME=sample-fastapi
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_PROPAGATORS=tracecontext,baggage
OTEL_TRACES_SAMPLER_ARG=1.0
```

✅ 환경 변수는 올바르게 설정됨

**Init Container 확인:**
```bash
$ kubectl describe pod -n default <pod-name> | grep "opentelemetry-auto-instrumentation-python"

opentelemetry-auto-instrumentation-python:
  State: Terminated (Completed)
  Exit Code: 0
```

✅ Init container는 정상 실행됨

---

#### 문제 2: Auto-instrumentation 미작동 ✅ 해결됨

**원인:**
```dockerfile
# 문제 있는 CMD
CMD ["uv", "run", "python", "main.py"]
```

`uv run`이 auto-instrumentation의 PYTHONPATH 설정을 무시하여 OpenTelemetry가 로드되지 않음

**해결 방법:**
```dockerfile
# 수정된 CMD
CMD [".venv/bin/uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
```

uvicorn을 직접 실행하여 auto-instrumentation이 정상 작동하도록 수정

**결과:**
```bash
$ kubectl logs -n observability deployment/otel-collector-collector | grep "InstrumentationScope"

InstrumentationScope opentelemetry.instrumentation.fastapi 0.60b0
```

✅ FastAPI auto-instrumentation 정상 작동
✅ Trace spans 생성됨 (HTTP 요청당 3개의 span)
✅ Resource attributes 정상 수집됨

**수집된 Trace 정보:**
- Service name: sample-fastapi
- Telemetry SDK: Python 1.39.0
- Auto-instrumentation version: 0.60b0
- Kubernetes 메타데이터: pod name, deployment name, namespace 등
- HTTP 요청 추적: method, path, status code, ASGI events

**교훈:**
- `uv run`은 OpenTelemetry auto-instrumentation과 호환되지 않음
- uvicorn을 직접 실행하거나 `python -m uvicorn`을 사용해야 함
- Auto-instrumentation은 `python` 명령어 실행 시 PYTHONPATH를 통해 자동 활성화됨

---

### OTel Collector Debug Exporter 설정

Trace 데이터 수신 여부를 확인하기 위해 debug exporter 추가:

```yaml
# otel-collector config
exporters:
  debug:
    verbosity: detailed
    sampling_initial: 5
    sampling_thereafter: 200

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug, otlp/tempo]  # debug 추가
```

**로그 확인:**
```bash
kubectl logs -n observability deployment/otel-collector-collector --tail=100 | grep "ResourceSpans"
```

**결과:**
- ✅ Metrics 데이터 수신됨 (Python runtime metrics)
- ✅ Traces 데이터 수신됨 (FastAPI HTTP spans)
- ⚠️ Tempo export 에러 발생 (replication factor 문제)

---

### Tempo Export 에러 ✅ 해결됨

**증상:**
```
error: rpc error: code = Unavailable desc = at least 2 live replicas required, could only find 1
```

**원인:**
```bash
$ kubectl get pods -n tempo | grep ingester
tempo-distributed-ingester-0   1/1   Running   0   31h
```

- Tempo ingester replica가 1개만 실행 중
- Tempo 기본 설정의 `replication_factor`가 3으로 설정됨
- 최소 replica 수를 충족하지 못해 trace를 받지 못함

**해결 방법 (개발 환경):**
```yaml
# values/tempo-values.yaml
tempo:
  structuredConfig:
    ingester:
      lifecycler:
        ring:
          replication_factor: 1  # 단일 replica를 위한 설정
```

**적용:**
```bash
helm upgrade tempo-distributed grafana/tempo-distributed \
  --version 1.60.0 \
  -n tempo \
  -f values/tempo-values.yaml
```

**결과:**
```bash
$ kubectl get pods -n tempo
NAME                                               READY   STATUS    RESTARTS   AGE
tempo-distributed-compactor-6c6b88648-9p4kw        1/1     Running   0          83s
tempo-distributed-distributor-779d597f96-j7cgg     1/1     Running   0          83s
tempo-distributed-ingester-0                       1/1     Running   0          74s
tempo-distributed-querier-749f579cd7-zpw7v         1/1     Running   0          83s
tempo-distributed-query-frontend-76b487878-5dxl8   1/1     Running   0          83s
```

✅ 모든 Tempo Pod 정상 실행
✅ otel-collector에서 Tempo로 trace export 성공
✅ "at least 2 live replicas required" 에러 완전히 사라짐

**테스트 결과:**
```bash
# /predict 엔드포인트 호출 후 otel-collector 로그 확인
$ kubectl logs -n observability deployment/otel-collector-collector --since=1m | grep error
# 에러 없음!
```

**프로덕션 권장사항:**
- 프로덕션 환경에서는 고가용성을 위해 ingester replica를 3개 이상 유지
- replication_factor는 3으로 설정 (기본값)
- 이렇게 하면 1-2개의 ingester가 다운되어도 서비스 지속 가능

---

### 참고 자료

- [OpenTelemetry Python Auto-Instrumentation](https://opentelemetry.io/docs/languages/python/automatic/)
- [FastAPI Instrumentation](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/fastapi/fastapi.html)
- [OpenTelemetry Operator - Python Auto-Instrumentation](https://github.com/open-telemetry/opentelemetry-operator/blob/main/autoinstrumentation/python/README.md)

---

## Pyroscope Python Profiling

### 문제: sample-fastapi 프로파일 데이터가 Pyroscope에 수집되지 않음

**일자:** 2026-01-12

**환경:**
- Pyroscope: v1.17.0 (Microservices 모드)
- Application: sample-fastapi (Python 3.14 → 3.12)
- Pyroscope SDK: pyroscope-io 0.8.14

**증상:**
- Grafana에서 `pyroscope/*` 서비스만 보이고 `sample-fastapi`는 보이지 않음
- Alloy가 annotation 기반으로 Pyroscope 자체 서비스들만 수집하는 것으로 보임

---

#### 디버깅 과정

**1단계: Alloy 설정 확인**

**발견:**
```yaml
# kubectl get configmap alloy-config-pyroscope -n pyroscope -o yaml
pyroscope.scrape "pyroscope_scrape_memory" {
  targets = concat(discovery.relabel.kubernetes_pods_memory_default_name.output, ...)
  forward_to = [pyroscope.write.pyroscope_write.receiver]
}
```

**문제:**
- Alloy는 **Pull 모드**만 설정됨 (annotation 기반 pprof 엔드포인트 스크래핑)
- Go 애플리케이션의 `net/http/pprof` 같은 엔드포인트를 pull하는 방식
- Python의 push 모드는 지원하지 않음

**결론:**
- ✅ Alloy는 Python 애플리케이션의 push 모드와 무관
- ✅ Python의 `pyroscope.configure()`는 데이터를 직접 Pyroscope distributor로 push
- ❌ Alloy를 거칠 필요 없음

---

**2단계: Pyroscope 서비스 이름 확인**

**예상 서비스 이름:**
```python
pyroscope_server = "http://pyroscope-v2-distributor.pyroscope.svc.cluster.local:4040"
```

**실제 서비스 이름:**
```bash
$ kubectl get svc -n pyroscope | grep distributor
pyroscope-distributor  ClusterIP  10.96.119.176  <none>  4040/TCP,9095/TCP
```

**문제:**
- 서비스 이름이 `pyroscope-v2-distributor`가 아닌 `pyroscope-distributor`

**해결:**
```python
# sample-fastapi/telemetry.py:47
pyroscope_server = "http://pyroscope-distributor.pyroscope.svc.cluster.local:4040"

# sample-fastapi/k8s/base/deployment.yaml:34
env:
- name: PYROSCOPE_SERVER_ADDRESS
  value: "http://pyroscope-distributor.pyroscope.svc.cluster.local:4040"
```

---

**3단계: 네트워크 연결 테스트**

```bash
$ kubectl exec -n default deploy/sample-fastapi -- python -c \
  "import socket; sock = socket.create_connection(('pyroscope-distributor.pyroscope.svc.cluster.local', 4040), timeout=5); print('Connection successful'); sock.close()"

Connection successful
```

✅ 네트워크는 정상

---

**4단계: Python 3.14 호환성 문제 ⚠️ 핵심 문제**

**로그 확인:**
```bash
$ kubectl logs -l app=sample-fastapi --tail=50

2026-01-11T15:41:50.477Z INFO  py_spy::python_process_info > Failed to get version from BSS section: failed to find version string
2026-01-11T15:41:50.477Z INFO  py_spy::python_spy          > Failed to connect to process, retrying. Error: Failed to find python version from target process
2026-01-11T15:41:50.543Z WARN  py_spy::sampler             > Failed to profile python from process 1: Failed to find python version from target process
2026-01-11T15:41:50.644Z WARN  py_spy::sampler             > Failed to get initialization status from PythonSpyThread: receiving on a closed channel
```

**원인:**
- Python 3.14는 2025년 10월에 릴리스된 최신 버전
- Pyroscope SDK는 `py-spy`를 사용하여 프로파일링 데이터 수집
- **py-spy가 아직 Python 3.14를 지원하지 않음**

**해결 방법:**

1. **Dockerfile 수정:**
```dockerfile
# Before
FROM python:3.14-slim

# After
FROM python:3.12-slim
```

2. **pyproject.toml 수정:**
```toml
# Before
requires-python = ">=3.14"

# After
requires-python = ">=3.12,<3.14"
```

3. **.python-version 수정:**
```
# Before
3.14

# After
3.12
```

4. **uv.lock 재생성:**
```bash
uv lock
```

5. **이미지 재빌드 및 배포:**
```bash
podman build -t localhost/sample-fastapi:latest .
podman save -o /tmp/sample-fastapi.tar localhost/sample-fastapi:latest
kind load image-archive /tmp/sample-fastapi.tar
rm /tmp/sample-fastapi.tar
kubectl rollout restart deployment/sample-fastapi
```

---

#### 성공 확인

**Python 3.12로 변경 후 로그:**
```bash
$ kubectl logs -l app=sample-fastapi --tail=50 | grep -E "py_spy|Python|Pyroscope|Session"

2026-01-11T15:45:50.513Z INFO  py_spy::version             > Found matching version string '3.12.12 (main, Dec 30 2025, 00:46:06) [GCC 14.2.0]'
2026-01-11T15:45:50.513Z INFO  py_spy::python_spy          > python version 3.12.12 detected
2026-01-11T15:45:50.513Z INFO  py_spy::python_spy          > Found interpreter at 0x0000ffffb1370408
2026-01-11T15:46:00.000Z INFO  Pyroscope::Session          > Creating Session
2026-01-11T15:46:00.000Z INFO  Pyroscope::Session          > Sending Session: 1768146350 - 1768146360
2026-01-11T15:46:10.000Z INFO  Pyroscope::Session          > Creating Session
2026-01-11T15:46:10.000Z INFO  Pyroscope::Session          > Sending Session: 1768146360 - 1768146370
```

✅ **py-spy가 Python 3.12.12를 정상적으로 감지**
✅ **Pyroscope Session이 정상적으로 생성 및 전송**

**Distributor 로그 확인:**
```bash
$ kubectl logs -n pyroscope deploy/pyroscope-distributor --tail=100 | grep "sample-fastapi"

ts=2026-01-11T15:48:50.029426607Z caller=distributor.go:392 component=distributor tenant=anonymous user=anonymous level=debug msg="profile accepted" service_name=sample-fastapi profile_type=process_cpu matched_usage_groups=[] detected_language=python profile_time=2026-01-11T15:48:40Z ingestion_delay=10.003s decompressed_size=3418 sample_count=8

ts=2026-01-11T15:49:00.032280262Z caller=distributor.go:392 component=distributor tenant=anonymous user=anonymous level=debug msg="profile accepted" service_name=sample-fastapi profile_type=process_cpu matched_usage_groups=[] detected_language=python profile_time=2026-01-11T15:48:50Z ingestion_delay=10.002s decompressed_size=1882 sample_count=6
```

✅ **sample-fastapi 프로파일 데이터가 정상적으로 수집됨**
✅ **Python으로 detected_language가 올바르게 인식됨**

---

### 요약

| 문제 | 원인 | 해결 방법 | 상태 |
|------|------|-----------|------|
| Alloy가 sample-fastapi를 수집하지 않음 | Alloy는 Pull 모드만 설정 | Python은 Alloy 없이 직접 distributor로 push | ✅ 정상 |
| 서비스 이름 불일치 | pyroscope-v2-distributor vs pyroscope-distributor | 서비스 주소를 `pyroscope-distributor`로 수정 | ✅ 해결 |
| **Python 3.14 호환성** | **py-spy가 Python 3.14 미지원** | **Python 3.12로 다운그레이드** | ✅ **해결** |

### 수정된 파일

1. **sample-fastapi/Dockerfile**
   - `FROM python:3.14-slim` → `FROM python:3.12-slim`

2. **sample-fastapi/pyproject.toml**
   - `requires-python = ">=3.14"` → `requires-python = ">=3.12,<3.14"`

3. **sample-fastapi/.python-version**
   - `3.14` → `3.12`

4. **sample-fastapi/telemetry.py:47**
   - Pyroscope 서비스 주소 수정
   - `enable_logging=True` 추가

5. **sample-fastapi/k8s/base/deployment.yaml:34**
   - `PYROSCOPE_SERVER_ADDRESS` 환경변수 수정

6. **values/pyroscope-values.yaml**
   - Microservices 모드 활성화
   - v2 컴포넌트 설정 (replica=1로 로컬 환경 최적화)

### 교훈

1. **Python SDK 호환성**
   - 최신 Python 버전은 프로파일링 도구 지원이 늦을 수 있음
   - py-spy, pyroscope-io 같은 low-level 도구는 Python 버전에 민감
   - **권장:** Python 3.11 또는 3.12 사용 (안정적인 지원)

2. **서비스 이름 검증**
   - Helm chart가 생성하는 실제 서비스 이름을 확인해야 함
   - microservices 모드에서도 chart에 따라 prefix가 다를 수 있음
   - `kubectl get svc -n <namespace>`로 실제 이름 확인 필수

3. **Push vs Pull**
   - Python은 Alloy 없이 직접 Pyroscope distributor로 push 가능
   - Alloy는 pprof 엔드포인트를 노출하는 Go 애플리케이션에 적합
   - 언어별로 적절한 프로파일링 방식 선택 필요

4. **Pyroscope SDK 로깅**
   - `enable_logging=True` 설정으로 SDK 동작 상태 확인 가능
   - py-spy 로그를 통해 Python 버전 감지 여부 확인 가능

---

### 향후 개선 사항

1. **telemetry.py 개선**
   - ✅ `tag_wrapper`에서 `"controller"` 대신 `"function"`, `"span"` 사용
   - ✅ 함수 이름을 자동으로 추출하여 태깅
   - Grafana에서 함수별 프로파일링 데이터 분류 가능

2. **Python 버전 고정**
   - pyproject.toml에 명시적인 Python 버전 제약 추가
   - CI/CD에서 호환성 체크 자동화

3. **프로덕션 배포 전 체크리스트**
   - [ ] Pyroscope distributor replica 증가 (최소 2개)
   - [ ] Python 버전 호환성 확인
   - [ ] Pyroscope SDK 버전 업데이트 확인
   - [ ] py-spy 최신 버전 지원 여부 확인

---

### 참고 자료

- [Pyroscope Python SDK](https://grafana.com/docs/pyroscope/latest/configure-client/language-sdks/python/)
- [py-spy GitHub](https://github.com/benfred/py-spy)
- [Pyroscope Architecture](https://grafana.com/docs/pyroscope/latest/reference-pyroscope-architecture/)
