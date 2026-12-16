# Canvanity

글·이미지·그림·손글씨를 캔버스에 배치해 공유하는 캔버스 기반 커뮤니티 프로젝트다.
보드와 선반에서 공개 범위와 참여 권한을 정하고, 캔버스의 초안과 게시본을 분리해 관리한다. [커뮤니티 설계](notes/community.md)에서 구현된 기능과 보류 범위를 확인할 수 있다.

[B4FastAPI](https://github.com/Blueprint4Agent/B4FastAPI)를 포크했고,
[B4React](https://github.com/Blueprint4Agent/B4React)의 고정 소스를 src/frontend에 직접 편입했다.
백엔드와 프런트엔드는 같은 Git 저장소에서 관리하며 서브모듈 초기화가 필요 없다.

## 빠른 시작

Git·Make·Python 3.11 이상·uv·Node.js 24·npm을 준비한다.

```sh
git clone https://github.com/Blueprint4Agent/Canvanity.git
cd Canvanity
make init
make install
make project-init
make project-check
```

개발은 별도 터미널에서 실행한다.

```sh
make backend-dev
make frontend-dev
```

백엔드 기본 주소는 http://localhost:8000, 프런트엔드는 http://localhost:5173이다.
모놀리식 정적 패키징은 make frontend-package로 수행한다. 운영 배포는 별도 설정과 검증이 필요하다.

## 기본 설정

- 이름: Canvanity / 슬러그: canvanity
- UI: 한국어 기본, 기존 영어 전환 유지
- 로그인 활성화, 이메일·OAuth 비활성화. 이메일 가입/비밀번호 복구 등 이메일 의존 기능은 제공자 설정 전까지 사용할 수 없다.
- 개발 문서·커밋·PR: 한국어. 자동화용 타입·섹션 이름은 유지한다.
- 아이콘·로고·파비콘은 사용자 제공 파란 C 마크를 사용한다. 라이트/다크 블루 테마와 로고 설정은 [브랜드 가이드](assets/branding/README.md)를 따른다. 기존 UI 소개용 이미지는 Canvanity 브랜드와 모의 데이터를 사용한 예시이며 캔버스 서비스의 실제 화면이 아니다.

## 개발 문서

| 주제 | 안내 |
| --- | --- |
| 프로젝트 | [설정과 초기화](notes/project-setup.md) · [에이전트 규칙](AGENTS.md) · [검증과 Git 훅](notes/development.md) |
| 커뮤니티 | [설계와 실험](notes/community.md) · [보드·선반·회원](notes/boards.md) · [캔버스와 게시](notes/canvases.md) |
| 애플리케이션 | [요청 흐름과 모듈](notes/architecture.md) · [계약](notes/contracts.md) · [프런트엔드](notes/frontend.md) |
| 기능 | [계정과 인증](notes/authentication.md) · [결제](notes/billing.md) · [워커·알림·스토리지](notes/infrastructure.md) |
| 운영 | [배포 명령](notes/deploy.md) · [서버와 복구](notes/deployment.md) · [DB 백업·마이그레이션](src/backend/DB_BACKUP_RESTORE.md) |
| 개발 규칙 | [백엔드](src/backend/BACKEND.md) · [백엔드 테스트](src/backend/TEST.md) · [프런트엔드](src/frontend/FRONTEND.md) · [프런트엔드 테스트](src/frontend/TEST.md) |

변경 범위는 루트에서 `make verify-plan`으로 확인하고 `make verify`로 검증한다.

## 출처와 라이선스

[Canvanity](https://github.com/Blueprint4Agent/Canvanity)는 Blueprint4Agent/B4FastAPI의 포크다. [MIT 라이선스](LICENSE), [프런트엔드 출처](notes/frontend.md)와 [프로필 위치 데이터 고지](src/backend/app/modules/user/profile/domain/profile_location.LICENSE.txt)를 유지한다.
