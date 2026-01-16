---
name: local-e2e-test
description: Kind 클러스터를 생성하고 테스트를 진행합니다.
---

# local-e2e-test

Kind(Kubernetes in Docker)를 사용하여 로컬 Kubernetes 클러스터를 생성하고 E2E 테스트를 자동화합니다.

## 빠른 시작

```bash
cd .gemini/skills/local-e2e-test
make -C scripts create-cluster
make -C scripts run-e2e-test
```

## 주요 기능

- **클러스터 관리**: Kind 클러스터 생성/삭제/상태 확인
- **자동화 테스트**: E2E 테스트 자동 실행 및 검증
- **도구 설치**: 필요한 도구(kind, kubectl) 자동 설치

## 문서

- **[reference.md](reference.md)** - Makefile 타겟 및 상세 API 문서
- **[examples.md](examples.md)** - 실제 사용 예시 및 워크플로우

## 파일 구조

```
local-e2e-test/
├── SKILL.md           # 이 문서 - 개요 및 네비게이션
├── reference.md       # 상세 API 문서
├── examples.md        # 사용 예시
├── kind-config.yaml   # Kind 클러스터 설정
└── scripts/
    └── Makefile       # 클러스터 관리 스크립트
```

## 요구사항

- Docker Desktop 또는 Docker Engine
- Homebrew (kind, kubectl 설치용)
