# Examples - local-e2e-test

실제 사용 예시 및 워크플로우입니다.

## 기본 워크플로우

### 1. 클러스터 생성 및 테스트

```bash
# 스킬 디렉토리로 이동
cd .gemini/skills/local-e2e-test

# 클러스터 생성
make -C scripts create-cluster

# 상태 확인
make -C scripts check-cluster

# E2E 테스트 실행
make -C scripts run-e2e-test

# 정리
make -C scripts clean
```

**예상 출력**:
```
=== Kind Cluster 생성 시작 ===
Kind 클러스터를 생성합니다...
Creating cluster "kind" ...
 ✓ Ensuring node image (kindest/node:v1.27.3) 🖼
 ✓ Preparing nodes 📦 📦 📦
 ✓ Writing configuration 📜
 ✓ Starting control-plane 🕹️
 ✓ Installing CNI 🔌
 ✓ Installing StorageClass 💾
 ✓ Joining worker nodes 🚜
Set kubectl context to "kind-kind"
You can now use your cluster with:

kubectl cluster-info --context kind-kind

=== 클러스터 정보 확인 ===
Kubernetes control plane is running at https://127.0.0.1:xxxxx
...

=== 노드 상태 확인 ===
NAME                 STATUS   ROLES           AGE   VERSION
kind-control-plane   Ready    control-plane   1m    v1.27.3
kind-worker          Ready    <none>          1m    v1.27.3
kind-worker2         Ready    <none>          1m    v1.27.3

=== 클러스터 생성 완료 ===
```

---

## 고급 워크플로우

### 2. Helm 차트 테스트

Helm 차트를 로컬 클러스터에서 테스트합니다.

```bash
# 클러스터 생성
make -C scripts create-cluster

# Helm 차트 설치 (예: Mimir)
cd ../../..  # helm-charts 루트로 이동
helm install mimir ./mimir-distributed -f values/mimir-values.yaml

# Pod 상태 확인
kubectl get pods -w

# 테스트 완료 후 정리
cd .gemini/skills/local-e2e-test
make -C scripts clean
```

---

### 3. 여러 차트 동시 테스트

```bash
# 클러스터 생성
make -C scripts create-cluster

# 네임스페이스 생성
kubectl create namespace monitoring
kubectl create namespace logging

# 여러 차트 설치
helm install prometheus prometheus-community/prometheus -n monitoring
helm install loki grafana/loki -n logging

# 전체 상태 확인
kubectl get pods -A

# 정리
make -C scripts clean
```

---

### 4. CI/CD 파이프라인 예시

GitHub Actions에서 사용하는 예시:

```yaml
name: E2E Test

on: [push, pull_request]

jobs:
  e2e-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3

      - name: Install tools
        run: |
          cd .gemini/skills/local-e2e-test
          make -C scripts install-tools

      - name: Create cluster
        run: |
          cd .gemini/skills/local-e2e-test
          make -C scripts create-cluster

      - name: Run E2E tests
        run: |
          cd .gemini/skills/local-e2e-test
          make -C scripts run-e2e-test

      - name: Cleanup
        if: always()
        run: |
          cd .gemini/skills/local-e2e-test
          make -C scripts clean
```

---

### 5. 개발 환경 설정

로컬 개발 시 클러스터를 유지하면서 작업:

```bash
# 클러스터 생성 (한 번만)
make -C scripts create-cluster

# 개발 작업 반복
while true; do
  # 차트 수정
  vim ../../mimir-distributed/values.yaml

  # 재배포
  helm upgrade --install mimir ../../mimir-distributed

  # 테스트
  kubectl port-forward svc/mimir 8080:80
  curl localhost:8080

  # 상태 확인
  make -C scripts check-cluster
done

# 작업 완료 후 정리
make -C scripts clean
```

---

### 6. 디버깅 워크플로우

문제 발생 시 디버깅:

```bash
# 클러스터 생성
make -C scripts create-cluster

# 차트 설치
helm install myapp ./myapp

# Pod가 실행되지 않는 경우
kubectl get pods
kubectl describe pod <pod-name>
kubectl logs <pod-name>

# 이벤트 확인
kubectl get events --sort-by='.lastTimestamp'

# 노드 상태 확인
make -C scripts check-cluster

# 리소스 확인
kubectl top nodes
kubectl top pods

# 문제 해결 후 재시도
helm uninstall myapp
helm install myapp ./myapp

# 정리
make -C scripts clean
```

---

### 7. 커스텀 설정으로 클러스터 생성

kind-config.yaml을 수정하여 커스텀 설정 사용:

**kind-config.yaml 수정**:
```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
name: kind
nodes:
  - role: control-plane
    extraPortMappings:
    - containerPort: 30080
      hostPort: 30080
      protocol: TCP
  - role: worker
  - role: worker
  - role: worker  # Worker 노드 추가
```

**사용**:
```bash
# 수정된 설정으로 클러스터 생성
make -C scripts create-cluster

# NodePort 서비스 테스트
kubectl create deployment nginx --image=nginx
kubectl expose deployment nginx --type=NodePort --port=80 --node-port=30080

# 로컬에서 접근
curl localhost:30080

# 정리
make -C scripts clean
```

---

### 8. 여러 클러스터 관리

다른 이름으로 클러스터 생성:

```bash
# 첫 번째 클러스터
make -C scripts CLUSTER_NAME=dev create-cluster

# 두 번째 클러스터 (다른 설정 필요)
# kind-config.yaml을 복사하여 수정
cp kind-config.yaml kind-config-staging.yaml
# name을 'staging'으로 변경

make -C scripts CLUSTER_NAME=staging CONFIG_FILE=kind-config-staging.yaml create-cluster

# Context 전환
kubectl config use-context kind-dev
kubectl config use-context kind-staging

# 정리
kind delete cluster --name dev
kind delete cluster --name staging
```

---

### 9. 빠른 테스트 루프

빠르게 테스트를 반복 실행:

```bash
# 한 줄로 실행
make -C scripts create-cluster && \
make -C scripts run-e2e-test && \
make -C scripts clean

# 또는 쉘 함수로
quick_test() {
  cd .gemini/skills/local-e2e-test
  make -C scripts create-cluster && \
  make -C scripts run-e2e-test && \
  make -C scripts clean
}

# 사용
quick_test
```

---

### 10. 모니터링 스택 설치 예시

완전한 모니터링 스택을 설치:

```bash
# 클러스터 생성
make -C scripts create-cluster

# Helm repo 추가
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add grafana https://grafana.github.io/helm-charts
helm repo update

# Prometheus 설치
helm install prometheus prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  --create-namespace

# Loki 설치
helm install loki grafana/loki-stack \
  --namespace logging \
  --create-namespace

# 상태 확인
kubectl get pods -n monitoring
kubectl get pods -n logging

# Grafana 접근
kubectl port-forward -n monitoring svc/prometheus-grafana 3000:80

# 브라우저에서 localhost:3000 접근
# admin / prom-operator (기본 비밀번호)

# 정리
make -C scripts clean
```

---

## 유용한 명령어 모음

### 클러스터 정보

```bash
# 모든 클러스터 확인
kind get clusters

# 클러스터 설정 확인
kubectl cluster-info --context kind-kind

# 현재 context
kubectl config current-context

# 모든 노드 확인
kubectl get nodes -o wide
```

### 리소스 확인

```bash
# 모든 네임스페이스의 Pod
kubectl get pods -A

# 모든 리소스
kubectl get all -A

# 특정 네임스페이스
kubectl get all -n <namespace>
```

### 로그 확인

```bash
# Pod 로그
kubectl logs <pod-name>

# 이전 컨테이너 로그
kubectl logs <pod-name> --previous

# 실시간 로그
kubectl logs -f <pod-name>
```

### 디버깅

```bash
# Pod 상세 정보
kubectl describe pod <pod-name>

# 이벤트
kubectl get events --sort-by='.lastTimestamp'

# 임시 Pod로 디버깅
kubectl run debug --rm -it --image=busybox -- sh
```
