# Reference - local-e2e-test

Makefile 타겟 및 상세 사용법에 대한 문서입니다.

## Makefile 타겟

모든 명령어는 스킬 디렉토리에서 실행합니다:
```bash
cd .gemini/skills/local-e2e-test
```

### help

사용 가능한 모든 명령어 목록을 표시합니다.

```bash
make -C scripts help
```

**출력**: 모든 타겟의 설명과 사용법

---

### install-tools

필요한 도구(kind, kubectl)를 Homebrew로 설치합니다.

```bash
make -C scripts install-tools
```

**동작**:
- kind 설치 확인 후 미설치 시 `brew install kind`
- kubectl 설치 확인 후 미설치 시 `brew install kubectl`

**요구사항**:
- Homebrew 설치 필요

---

### create-cluster

Kind 클러스터를 생성합니다.

```bash
make -C scripts create-cluster
```

**동작**:
1. kind와 kubectl 설치 확인
2. 기존 클러스터 존재 여부 확인
3. kind-config.yaml을 사용하여 클러스터 생성
4. 클러스터 정보 및 노드 상태 출력

**클러스터 설정** (kind-config.yaml):
- 클러스터 이름: `kind`
- 노드 구성:
  - 1x Control Plane 노드
  - 2x Worker 노드

**에러 처리**:
- 도구 미설치 시 에러 메시지 및 install-tools 안내
- 기존 클러스터 존재 시 에러 (삭제 필요)

**출력**:
- 클러스터 정보
- 노드 목록 및 상태

---

### delete-cluster

Kind 클러스터를 삭제합니다.

```bash
make -C scripts delete-cluster
```

**동작**:
1. kind 설치 확인
2. 클러스터 존재 확인
3. 클러스터 삭제

**안전성**:
- 존재하지 않는 클러스터 삭제 시도 시 무시 (에러 없음)

---

### check-cluster

클러스터 상태를 확인합니다.

```bash
make -C scripts check-cluster
```

**출력**:
1. **Kind 클러스터 목록**: 모든 Kind 클러스터
2. **클러스터 정보**: API 서버 정보
3. **노드 상태**: 노드 목록 및 상세 정보
4. **시스템 Pod 상태**: 모든 네임스페이스의 Pod
5. **리소스 사용량**: CPU/메모리 사용량 (metrics-server 필요)

**에러 처리**:
- 클러스터 미존재 시 경고 메시지 및 생성 안내
- metrics-server 미설치 시 안내 메시지

---

### run-e2e-test

E2E 테스트를 실행합니다.

```bash
make -C scripts run-e2e-test
```

**테스트 시나리오**:
1. 클러스터 준비 상태 확인 (모든 노드 Ready)
2. `e2e-test` 네임스페이스 생성
3. Nginx Pod 및 Service 배포
4. Pod Ready 대기 (최대 5분)
5. Curl을 사용한 연결 테스트
6. 테스트 리소스 정리 (네임스페이스 삭제)

**테스트 리소스**:
- **Pod**: nginx:latest
- **Service**: ClusterIP 타입, 포트 80
- **네임스페이스**: e2e-test (테스트 후 자동 삭제)

**타임아웃**:
- 노드 Ready 대기: 300초 (5분)
- Pod Ready 대기: 300초 (5분)

**에러 처리**:
- 클러스터 미존재 시 에러 및 생성 안내
- 타임아웃 발생 시 테스트 실패

---

### clean

클러스터를 삭제하고 정리합니다.

```bash
make -C scripts clean
```

**동작**: `delete-cluster`와 동일

---

## 환경 변수

### CLUSTER_NAME

클러스터 이름 (기본값: `kind`)

```bash
make -C scripts CLUSTER_NAME=my-cluster create-cluster
```

### CONFIG_FILE

Kind 설정 파일 경로 (기본값: `kind-config.yaml`)

```bash
make -C scripts CONFIG_FILE=custom-config.yaml create-cluster
```

---

## Kind 설정 (kind-config.yaml)

현재 설정:

```yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
name: kind
nodes:
  - role: control-plane
  - role: worker
  - role: worker
```

### 커스터마이징 옵션

**포트 매핑 추가**:
```yaml
nodes:
  - role: control-plane
    extraPortMappings:
    - containerPort: 30000
      hostPort: 30000
      protocol: TCP
```

**여러 control-plane 노드** (HA 구성):
```yaml
nodes:
  - role: control-plane
  - role: control-plane
  - role: control-plane
  - role: worker
```

**컨테이너 이미지 지정**:
```yaml
nodes:
  - role: control-plane
    image: kindest/node:v1.27.3@sha256:...
```

자세한 내용은 [Kind 공식 문서](https://kind.sigs.k8s.io/docs/user/configuration/)를 참조하세요.

---

## 트러블슈팅

### 클러스터 생성 실패

**증상**: `kind create cluster` 실패

**원인**:
- Docker가 실행 중이지 않음
- 기존 클러스터가 이미 존재
- 네트워크 포트 충돌

**해결**:
```bash
# Docker 상태 확인
docker ps

# 기존 클러스터 확인 및 삭제
kind get clusters
make -C scripts delete-cluster

# Docker 재시작
```

### kubectl 연결 실패

**증상**: `kubectl` 명령어가 클러스터에 연결되지 않음

**해결**:
```bash
# Context 확인
kubectl config get-contexts

# Kind context로 전환
kubectl config use-context kind-kind
```

### E2E 테스트 타임아웃

**증상**: Pod가 Ready 상태가 되지 않음

**원인**:
- 이미지 Pull 느림
- 리소스 부족

**해결**:
```bash
# Pod 상태 확인
kubectl describe pod test-nginx -n e2e-test

# 이벤트 확인
kubectl get events -n e2e-test

# 노드 리소스 확인
kubectl top nodes
```
