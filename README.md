# Grafana LGTM Stack + Pyroscope + MinIO

Grafana의 LGTM 스택(Loki, Grafana, Tempo, Mimir)과 Pyroscope, MinIO를 Kind 클러스터에 설치하여 완벽한 관찰성(Observability) 환경을 구성하는 프로젝트입니다.

## 개요

이 프로젝트는 다음 컴포넌트들을 포함합니다:

- **Loki**: 로그 수집 및 쿼리 시스템
- **Grafana**: 통합 모니터링 대시보드
- **Tempo**: 분산 추적(Distributed Tracing) 시스템
- **Mimir**: 장기 메트릭 저장소
- **Pyroscope**: 지속적인 프로파일링 플랫폼
- **MinIO**: S3 호환 오브젝트 스토리지 (백엔드 저장소)

## 전제 조건

- Docker
- kubectl
- helm 3.x
- kind
- (선택) cloud-provider-kind

## 설치 가이드

### 1. Kind 클러스터 생성

```bash
kind create cluster
sudo cloud-provider-kind
```

### 2. Cert-Manager 설치

TLS 인증서 관리를 위한 cert-manager를 설치합니다.

```bash
helm install \
  cert-manager oci://quay.io/jetstack/charts/cert-manager \
  --version v1.19.2 \
  --namespace cert-manager \
  --create-namespace \
  --set crds.enabled=true
```

### 3. Istio 설치 (Ambient Mode)

서비스 메시를 위한 Istio를 ambient 모드로 설치합니다.

```bash
# Gateway API CRDs 설치
kubectl apply --server-side -f https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.4.0/experimental-install.yaml

# Istio Helm Repository 추가
helm repo add istio https://istio-release.storage.googleapis.com/charts
helm repo update

# Istio 컴포넌트 설치
helm upgrade -i istiod istio/istiod --create-namespace --namespace istio-system --set profile=ambient --wait
helm upgrade -i istio-cni istio/cni -n istio-system --set profile=ambient --wait
helm upgrade -i ztunnel istio/ztunnel -n istio-system --wait
```

### 4. MinIO 설치

LGTM 스택의 백엔드 저장소로 사용할 MinIO를 설치합니다.

```bash
helm repo add minio-official https://charts.min.io
helm repo update
helm upgrade -i --create-namespace -n minio minio minio-official/minio \
  --version 5.4.0 \
  --values ./values/minio-values.yaml
```

### 5. Grafana Helm Repository 추가

```bash
helm repo add grafana https://grafana.github.io/helm-charts
helm repo update
```

### 6. Tempo 설치

분산 추적을 위한 Tempo를 설치합니다.

```bash
helm upgrade -i -n tempo --create-namespace tempo-distributed grafana/tempo-distributed \
  --version 1.60.0 \
  --values ./values/tempo-values.yaml
```

### 7. Mimir 설치

장기 메트릭 저장을 위한 Mimir를 설치합니다.

```bash
helm upgrade -i --create-namespace -n mimir mimir-distributed grafana/mimir-distributed \
  --version 6.0.5 \
  --values ./values/mimir-values.yaml
```

### 8. Pyroscope 설치

지속적인 프로파일링을 위한 Pyroscope를 설치합니다.

```bash
helm upgrade -i -n pyroscope --create-namespace pyroscope grafana/pyroscope \
  --version 1.17.0 \
  --values ./values/pyroscope-values.yaml
```

### 9. Grafana 설치

통합 대시보드를 위한 Grafana를 설치합니다.

```bash
helm upgrade -i --create-namespace -n grafana grafana grafana/grafana \
  --version 10.4.3 \
  --values ./values/grafana-values.yaml
```

### 10. OpenTelemetry Operator 설치 (선택)

OpenTelemetry 수집기를 관리하기 위한 Operator를 설치합니다.

```bash
helm repo add opentelemetry-helm https://open-telemetry.github.io/opentelemetry-helm-charts
helm repo update
helm upgrade -i -n otel-operator --create-namespace otel-operator opentelemetry-helm/opentelemetry-operator \
  --version 0.102.0
```

## 설치된 컴포넌트 버전

| 컴포넌트 | 버전 | 설명 |
|---------|------|------|
| cert-manager | v1.19.2 | TLS 인증서 관리 |
| Istio | latest | 서비스 메시 (ambient 모드) |
| MinIO | v5.4.0 | S3 호환 오브젝트 스토리지 |
| Tempo | v1.60.0 | 분산 추적 백엔드 |
| Mimir | v6.0.5 | 장기 메트릭 저장소 (Kafka 수집) |
| Pyroscope | v1.17.0 | 지속적 프로파일링 (Alloy 포함) |
| Grafana | v10.4.3 | 통합 관찰성 대시보드 |

## 접속 방법

### Grafana 대시보드

```bash
# 1. Admin 비밀번호 확인
kubectl get secret --namespace grafana grafana -o jsonpath="{.data.admin-password}" | base64 --decode ; echo

# 2. Port-forward로 접속
kubectl port-forward -n grafana svc/grafana 3000:80

# 3. 브라우저에서 http://localhost:3000 접속
# - Username: admin
# - Password: 위 명령어로 확인한 비밀번호
```

### MinIO 콘솔

```bash
# Port-forward로 접속
kubectl port-forward -n minio svc/minio-console 9001:9001

# 브라우저에서 http://localhost:9001 접속
# - Access Key: rootuser
# - Secret Key: rootpass123
```

## Grafana 데이터 소스 설정

Grafana에서 다음 URL을 사용하여 데이터 소스를 추가할 수 있습니다:

### Tempo (Traces)
```
http://tempo-distributed-query-frontend.tempo.svc.cluster.local:3100
```

### Mimir (Metrics)
```
http://mimir-distributed-gateway.mimir.svc:80/prometheus
```

### Pyroscope (Profiles)
```
http://pyroscope.pyroscope.svc.cluster.local.:4040
```

## Pyroscope 프로파일링 사용 방법

Pyroscope는 Annotation 기반 자동 프로파일링을 지원합니다. 애플리케이션 코드 수정 없이 Deployment/Pod에 annotation만 추가하면 자동으로 프로파일이 수집됩니다.

### 전제 조건

애플리케이션이 `/debug/pprof` 엔드포인트를 노출해야 합니다:

**Go 애플리케이션 예제:**
```go
import _ "net/http/pprof"

func main() {
    // 기존 HTTP 서버가 있다면 pprof가 자동으로 등록됩니다
    http.ListenAndServe(":8080", nil)
}
```

**Python 애플리케이션 예제:**
```python
from pyroscope import configure
configure(
    application_name="my-python-app",
    server_address="http://pyroscope.pyroscope.svc.cluster.local:4040",
)
```

### Deployment에 Annotation 추가

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-app
spec:
  template:
    metadata:
      annotations:
        # CPU 프로파일링 활성화
        profiles.grafana.com/cpu.scrape: "true"
        profiles.grafana.com/cpu.port: "8080"

        # 메모리 프로파일링 활성화
        profiles.grafana.com/memory.scrape: "true"
        profiles.grafana.com/memory.port: "8080"

        # Goroutine 프로파일링 활성화 (Go 애플리케이션)
        profiles.grafana.com/goroutine.scrape: "true"
        profiles.grafana.com/goroutine.port: "8080"

        # Mutex 프로파일링 활성화 (Go 애플리케이션)
        profiles.grafana.com/mutex.scrape: "true"
        profiles.grafana.com/mutex.port: "8080"

        # Block 프로파일링 활성화 (Go 애플리케이션)
        profiles.grafana.com/block.scrape: "true"
        profiles.grafana.com/block.port: "8080"
    spec:
      containers:
      - name: my-app
        image: my-app:latest
        ports:
        - containerPort: 8080
          name: http
```

### 지원되는 Profile 타입

| Profile 타입 | Annotation 키 | 설명 |
|-------------|--------------|------|
| CPU | `profiles.grafana.com/cpu.*` | CPU 사용량 프로파일링 |
| Memory | `profiles.grafana.com/memory.*` | 메모리 할당 프로파일링 |
| Goroutine | `profiles.grafana.com/goroutine.*` | Goroutine 스택 추적 (Go) |
| Mutex | `profiles.grafana.com/mutex.*` | Mutex 경합 프로파일링 (Go) |
| Block | `profiles.grafana.com/block.*` | Blocking 프로파일링 (Go) |

### 프로파일 확인

1. **Grafana에서 확인:**
   - Grafana 로그인 → Explore
   - Data source: Pyroscope 선택
   - Service name으로 검색

2. **Pyroscope UI에서 직접 확인:**
   ```bash
   kubectl port-forward -n pyroscope svc/pyroscope 4040:4040
   # http://localhost:4040 접속
   ```

## 프로젝트 구조

```
.
├── README.md
├── values/
│   ├── alloy-values.yaml
│   ├── grafana-values.yaml
│   ├── istio-values.yaml
│   ├── mimir-values.yaml
│   ├── minio-values.yaml
│   ├── pyroscope-values.yaml
│   └── tempo-values.yaml
└── mimir-distributed/
    └── (mimir chart files)
```

## 참고사항

- **Grafana Alloy**: Pyroscope에 내장되어 annotation 기반 프로파일 수집을 자동화합니다.
- **네임스페이스 분리**: 모든 컴포넌트는 각각의 네임스페이스에 설치됩니다 (cert-manager, istio-system, minio, tempo, mimir, pyroscope, grafana).
- **MinIO 백엔드**: Mimir, Tempo, Pyroscope의 오브젝트 스토리지 백엔드로 사용됩니다.
- **Pyroscope 프로파일링**: Annotation 기반이므로 코드 수정 없이 Deployment에 annotation만 추가하면 자동 프로파일링이 가능합니다.
- **프로덕션 고려사항**:
  - values 파일의 리소스 설정을 프로덕션 워크로드에 맞게 조정해야 합니다.
  - LoadBalancer 타입의 서비스는 클라우드 환경에서 자동으로 외부 IP를 할당받습니다.
  - Kind 클러스터에서는 cloud-provider-kind를 사용하여 LoadBalancer를 시뮬레이션할 수 있습니다.
