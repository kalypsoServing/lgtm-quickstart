.PHONY: help create-cluster delete-cluster check-cluster run-e2e-test clean install-tools

CLUSTER_NAME := kind
CONFIG_FILE := ../kind-config.yaml

help:
	@echo "=== Kind Cluster 관리 ==="
	@echo ""
	@echo "사용 가능한 명령어:"
	@echo "  make create-cluster    - Kind 클러스터 생성"
	@echo "  make delete-cluster    - Kind 클러스터 삭제"
	@echo "  make check-cluster     - 클러스터 상태 확인"
	@echo "  make run-e2e-test      - E2E 테스트 실행"
	@echo "  make install-tools     - 필요한 도구 설치 (kind, kubectl)"
	@echo "  make clean             - 클러스터 삭제 및 정리"
	@echo ""

install-tools:
	@echo "=== 필요한 도구 설치 ==="
	@command -v kind >/dev/null 2>&1 || brew install kind
	@command -v kubectl >/dev/null 2>&1 || brew install kubectl
	@echo "모든 도구가 설치되었습니다."

create-cluster:
	@echo "=== Kind Cluster 생성 시작 ==="
	@if ! command -v kind &> /dev/null; then \
		echo "Error: kind가 설치되어 있지 않습니다."; \
		echo "설치: make install-tools"; \
		exit 1; \
	fi
	@if ! command -v kubectl &> /dev/null; then \
		echo "Error: kubectl이 설치되어 있지 않습니다."; \
		echo "설치: make install-tools"; \
		exit 1; \
	fi
	@if kind get clusters 2>/dev/null | grep -q "^$(CLUSTER_NAME)$$"; then \
		echo "기존 '$(CLUSTER_NAME)' 클러스터가 존재합니다."; \
		echo "삭제하려면: make delete-cluster"; \
		exit 1; \
	fi
	@echo "Kind 클러스터를 생성합니다..."
	kind create cluster --config $(CONFIG_FILE)
	@echo ""
	@echo "=== 클러스터 정보 확인 ==="
	kubectl cluster-info --context kind-$(CLUSTER_NAME)
	@echo ""
	@echo "=== 노드 상태 확인 ==="
	kubectl get nodes
	@echo ""
	@echo "=== 클러스터 생성 완료 ==="

delete-cluster:
	@echo "=== Kind Cluster 삭제 시작 ==="
	@if ! command -v kind &> /dev/null; then \
		echo "Error: kind가 설치되어 있지 않습니다."; \
		exit 1; \
	fi
	@if ! kind get clusters 2>/dev/null | grep -q "^$(CLUSTER_NAME)$$"; then \
		echo "삭제할 '$(CLUSTER_NAME)' 클러스터가 존재하지 않습니다."; \
		exit 0; \
	fi
	kind delete cluster --name $(CLUSTER_NAME)
	@echo "=== 클러스터 삭제 완료 ==="

check-cluster:
	@echo "=== Kind Cluster 상태 확인 ==="
	@if ! command -v kind &> /dev/null; then \
		echo "Error: kind가 설치되어 있지 않습니다."; \
		exit 1; \
	fi
	@if ! command -v kubectl &> /dev/null; then \
		echo "Error: kubectl이 설치되어 있지 않습니다."; \
		exit 1; \
	fi
	@echo ""
	@echo "=== Kind 클러스터 목록 ==="
	@kind get clusters || echo "클러스터가 없습니다."
	@if ! kind get clusters 2>/dev/null | grep -q "^$(CLUSTER_NAME)$$"; then \
		echo ""; \
		echo "Warning: '$(CLUSTER_NAME)' 클러스터가 존재하지 않습니다."; \
		echo "클러스터 생성: make create-cluster"; \
		exit 0; \
	fi
	@echo ""
	@echo "=== 클러스터 정보 ==="
	@kubectl cluster-info --context kind-$(CLUSTER_NAME)
	@echo ""
	@echo "=== 노드 상태 ==="
	@kubectl get nodes -o wide
	@echo ""
	@echo "=== 시스템 Pod 상태 ==="
	@kubectl get pods -A
	@echo ""
	@echo "=== 노드 리소스 사용량 ==="
	@kubectl top nodes 2>/dev/null || echo "metrics-server가 설치되어 있지 않습니다."
	@echo ""
	@echo "=== 클러스터 상태 확인 완료 ==="

run-e2e-test:
	@echo "=== E2E 테스트 시작 ==="
	@if ! kind get clusters 2>/dev/null | grep -q "^$(CLUSTER_NAME)$$"; then \
		echo "Error: '$(CLUSTER_NAME)' 클러스터가 존재하지 않습니다."; \
		echo "먼저 클러스터를 생성하세요: make create-cluster"; \
		exit 1; \
	fi
	@echo "클러스터 상태를 확인합니다..."
	@kubectl wait --for=condition=Ready nodes --all --timeout=300s
	@echo ""
	@echo "=== 테스트 네임스페이스 생성 ==="
	@kubectl create namespace e2e-test --dry-run=client -o yaml | kubectl apply -f -
	@echo ""
	@echo "=== 샘플 애플리케이션 배포 ==="
	@cat <<EOF | kubectl apply -f - \n\
apiVersion: v1\n\
kind: Pod\n\
metadata:\n\
  name: test-nginx\n\
  namespace: e2e-test\n\
  labels:\n\
    app: nginx\n\
spec:\n\
  containers:\n\
  - name: nginx\n\
    image: nginx:latest\n\
    ports:\n\
    - containerPort: 80\n\
---\n\
apiVersion: v1\n\
kind: Service\n\
metadata:\n\
  name: test-nginx\n\
  namespace: e2e-test\n\
spec:\n\
  selector:\n\
    app: nginx\n\
  ports:\n\
  - protocol: TCP\n\
    port: 80\n\
    targetPort: 80\n\
EOF
	@echo ""
	@echo "=== Pod가 Ready 상태가 될 때까지 대기 ==="
	@kubectl wait --for=condition=Ready pod/test-nginx -n e2e-test --timeout=300s
	@echo ""
	@echo "=== 배포된 리소스 확인 ==="
	@kubectl get all -n e2e-test
	@echo ""
	@echo "=== 연결 테스트 ==="
	@kubectl run test-curl --image=curlimages/curl:latest --rm -i --restart=Never -n e2e-test -- curl -s http://test-nginx.e2e-test.svc.cluster.local || true
	@echo ""
	@echo "=== 테스트 리소스 정리 ==="
	@kubectl delete namespace e2e-test
	@echo ""
	@echo "=== E2E 테스트 완료 ==="

clean: delete-cluster
	@echo "=== 정리 완료 ==="
