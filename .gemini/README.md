# Gemini Skills

이 디렉토리는 Helm 차트 프로젝트를 위한 개발 및 테스트 스킬들을 포함합니다.

## 사용 가능한 Skills

### local-e2e-test

Kind 클러스터를 생성하고 E2E 테스트를 진행합니다.

**위치**: `skills/local-e2e-test/`

**주요 기능**:
- Kind 클러스터 생성/삭제
- 클러스터 상태 확인
- E2E 테스트 자동 실행

**사용법**:
```bash
cd skills/local-e2e-test
make help
```

자세한 내용은 [skills/local-e2e-test/SKILL.md](skills/local-e2e-test/SKILL.md)를 참조하세요.

## Skills 추가하기

새로운 스킬을 추가하려면:

1. `skills/` 디렉토리 아래에 새로운 폴더 생성
2. 해당 폴더에 `SKILL.md` 파일 작성
3. 필요한 스크립트 및 설정 파일 추가
4. 이 README에 스킬 정보 업데이트

### Skills 폴더 구조

모든 스킬은 다음 구조를 따릅니다:

```
.gemini/skills/your-skill-name/
├── SKILL.md           # (필수) 개요 및 네비게이션
├── reference.md       # 상세 API/사용법 문서 - 필요할 때 로드
├── examples.md        # 사용 예시 - 필요할 때 로드
└── scripts/
    └── helper.sh      # 유틸리티 스크립트 - 실행용, 로드 아님
```

**파일 설명**:
- `SKILL.md`: 스킬의 간단한 개요, 주요 기능, 문서 링크
- `reference.md`: 상세한 API 문서, 명령어 레퍼런스
- `examples.md`: 실제 사용 예시 및 워크플로우
- `scripts/`: 실행 가능한 스크립트 및 도구
