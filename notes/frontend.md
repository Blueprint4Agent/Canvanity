# 프런트엔드

[개발 규칙](../src/frontend/FRONTEND.md) · [테스트](../src/frontend/TEST.md) · [API 계약](contracts.md) · [배포](deploy.md)

## 통합 소스

[B4React](https://github.com/Blueprint4Agent/B4React/tree/085b4ec07a2bf35e074750001434f93ad48745c0) 소스를 `src/frontend`에 편입했다. `make frontend-init`은 파일 존재를 확인한다. Git 작업과 검증은 루트에서 하고 코드·계약·생성 타입은 같은 커밋과 PR로 관리한다.

- `make frontend-dev`로 개발 서버를 실행한다. [브랜드](../assets/branding/README.md)는 공개 설정에서 생성한다.
- 보드 목록·개설과 상세 홈은 도메인 훅을 통해 생성 타입 기반 API를 사용한다. 게스트의 가입 동작은 현재 화면에서 로그인을 요청하고 로그인 후 원래 보드로 복귀한다.
- `make frontend-build`는 프런트 빌드를, `make frontend-package`는 백엔드 정적 자산으로의 편입까지 수행한다. 실제 배포는 별도다.
- [서비스 레이아웃](../src/frontend/notes/layout-modes.md)과 [페이지 유형](../src/frontend/notes/page-families.md), [React 성능](../src/frontend/notes/react-performance.md)을 따르고 UI 상태를 페이지·도메인 훅에서 관리한다.

## 공통 기능

[프롬프트 만들기](../src/frontend/notes/prompt-builder.md)는 브라우저 메모리에서 한·영 Markdown을 조합한다. 저장소 분석이나 원격 쓰기, 배포를 수행하지 않는다.

세션 이벤트는 [SSE 계약](contracts.md)을 따른다. [선택형 WebSocket 제공자](../src/frontend/notes/websocket-provider.md)는 기능별 연결과 재연결 인터페이스를 제공한다. 연결과 메시지별 권한을 확인하고 세션이 바뀌면 이전 연결 상태를 폐기한다. 자동 재전송을 가정하지 않는다.
