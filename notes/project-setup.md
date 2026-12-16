# Canvanity 프로젝트 설정

[실행 방법](../README.md) · [구현 범위](community.md) · [배포](deploy.md)

Canvanity는 글·이미지·그림·손글씨를 캔버스에 배치하고 보드에서 공유하는 커뮤니티다. [project.json](../project.json)이 공개 설정의 기준이다. B4FastAPI를 포크하고 B4React의 추적 소스를 `src/frontend`에 편입했다. 원본 출처와 라이선스를 유지한다.

## 현재 적용 범위

- 기본 언어는 한국어이고 영어 전환을 지원한다. 제품 이름과 짧은 이름은 Canvanity, 슬러그는 `canvanity`, 식별자는 `io.github.blueprint4agent.canvanity`다.
- 로그인은 활성화하고 이메일과 OAuth는 기본 비활성화했다. 웹과 모놀리식 패키징을 우선한다. 네이티브 배포·외부 제공자 연동은 별도 결정이 필요하다.
- 화면과 파비콘에 쓰는 [파란 C 마크](../assets/branding/README.md)는 프로젝트 설정의 `logo`에서 지정한다.
- 초기화는 완료했다. 기능별 제공 범위와 보류 사항은 [커뮤니티](community.md), [보드](boards.md), [캔버스](canvases.md)에서 확인한다.

## 설정 변경

기존 복제본은 공개 설정을 그대로 사용한다. 새 프로젝트에서 파일이 없을 때만 `project.example.json`을 복사한다. 루트에서 실행한다.

```sh
make init
make install
make project-plan
make project-init
make project-check
```

`make init`은 기존 설정을 보존하면서 로컬 훅과 누락된 환경 파일을 준비한다. 로고·이름 변경은 공개 입력과 생성 자산을 함께 확인한다.

`project-plan`은 입력을 검증하고 변경할 파일 경로만 보여줍니다. 파일을 쓰거나 env 값을 출력하지 않습니다. `project-init`은 변경 전 파일을 Git에서 제외된 `.project-backups/<timestamp>/`에 백업하고 적용합니다. 같은 설정으로 다시 실행하면 변경하지 않습니다. `project-check`는 생성된 설정이 달라지면 실패하므로 초기화를 다시 실행해 맞춥니다. 다른 경로는 `PROJECT_CONFIG=path/to/project.json make project-init`으로 지정합니다. 로고 경로는 해당 manifest 기준입니다. 기본 CI/Docker 흐름에는 루트 `project.json`을 사용하세요.

| 필드 | 적용 범위 |
| --- | --- |
| `version` | 설정 형식 버전, 현재 `1` |
| `slug` | 소문자 kebab-case 서비스 키, Docker 이미지/Compose 프로젝트명, 관측용 서비스명 |
| `name` | 브라우저 제목, 공개 내비게이션, 이메일 브랜드, API 앱 이름, 데스크톱 제품/창 제목 |
| `short_name` | 내비게이션/사이드바 공통 브랜드 문구 |
| `identifier` | Tauri 앱 식별자, 예: `com.example.myapp` |
| `default_language` | 선택적 UI 기본 언어 `en` 또는 `ko`. 저장한 선택이 우선하며 생략 시 브라우저 감지를 유지 |
| `features.login` | 기존 백엔드 `LOGIN_ENABLED` 설정 |
| `features.email` | 기존 백엔드 `EMAIL_ENABLED` 설정 |
| `features.oauth` | 기존 백엔드 `OAUTH_ENABLED` 설정 |
| `logo`, `logo_dark` | `assets/branding/` 아래의 선택적 공개 이미지 경로 |

이름에는 문자, 숫자, 공백과 `_ . & ( ) -`를 사용할 수 있으며 길이는 각각 60자/16자까지입니다. 이메일/OAuth를 켜려면 로그인이 활성화되어야 합니다. SMTP, OAuth 제공자 인증 정보와 콜백 URL은 별도로 설정해야 합니다. 런타임 기능 노출은 기존 백엔드 `/config`가 결정하며 설정 UI는 추가하지 않습니다.

로고를 사용하는 예시입니다.

```json
{
  "version": 1,
  "slug": "acme",
  "name": "Acme",
  "short_name": "ACME",
  "identifier": "com.acme.desktop",
  "features": { "login": true, "email": false, "oauth": false },
  "logo": "assets/branding/logo.svg",
  "logo_dark": "assets/branding/logo-dark.svg"
}
```

직접 관리하는 SVG/PNG/WEBP/JPEG 공개 이미지를 파일당 2 MB까지 지원합니다. 다크 로고가 없으면 양쪽 테마에 기본 로고를 사용합니다. 로고가 없으면 템플릿 이미지를 유지합니다. 로고 필드를 제거하면 기본 참조로 돌아가며 이전 생성 이미지 파일은 자동 삭제하지 않습니다. Tauri 설치 파일/네이티브 아이콘(`src-tauri/icons`)은 별도입니다. npm/Python/Rust 소스 패키지·모듈 이름은 변경하지 않습니다.

초기화 명령은 백엔드/Docker env에서 브랜드와 세 가지 기능 키를 관리합니다. DB 연결과 설정된 비밀키 등 나머지 값은 보존하고 빠진 템플릿 기본값을 채웁니다. 비밀키가 없거나 비어 있거나 `CHANGE_ME`이면 생성합니다. 프론트엔드 env도 기존 값을 보존하며 자체 예시와 동기화합니다. DB 접속이나 마이그레이션은 하지 않습니다. Compose 프로젝트명을 바꾸면 리소스 이름 공간이 달라지므로 새 복제 프로젝트용으로 사용하며 운영 배포 이전 용도로 사용하지 않습니다.

Canvanity 저장소에 공개 `project.json`과 원본 로고를 커밋하세요. 인증 정보는 무시된 env 또는 배포 비밀 저장소에 둡니다. 초기화 도구는 src/frontend 내부에 Git에서 제외된 `project.local.json`과 `public/project-brand/`를 생성합니다. 이 생성물은 커밋하지 않습니다. `make project-brand`, `make frontend-build`, `make frontend-test-routes`와 Docker 브랜드 단계는 비밀값을 읽지 않고 공개 빌드 입력을 다시 생성합니다. Docker는 루트 `project.json`을 사용합니다. 루트 manifest가 없으면 기존/기본 프론트엔드 설정을 유지합니다. 기능을 바꾼 뒤에는 `make project-init`과 백엔드 재시작이 필요하며, 브랜드를 바꾼 뒤에는 프론트엔드 개발 서버 재시작 또는 재빌드가 필요합니다.

B4React 단독 사용은 자체 README를 참고하세요. 프런트 빌드 도구는 생성된 로컬 설정을 읽습니다. 데스크톱 브랜드 적용은 npm/Make Tauri 실행기를 사용합니다. 원시 Tauri 바이너리를 직접 실행하면 이 설정 병합을 거치지 않습니다.

검증: `make project-init-check project-init-test`는 초기화와 기존 값 보존을 확인합니다. `make project-build-test`는 임시 디렉터리에서 사용자 지정 한글/영문 브랜드와 로고를 빌드하고 실제 브라우저 렌더링을 확인합니다. 프론트엔드 의존성과 Playwright Chromium이 필요합니다. 네이티브 패키징은 별도의 플랫폼 도구가 필요하며 이 브라우저 검증에 포함되지 않습니다.


## 새 프로젝트 시작과 재개

1. “프로젝트 초기화하기” 요청을 받으면 먼저 대상 저장소, 새 복사본 여부와 변경을 허용한 범위를 확인한다. 원본·운영 환경과 무관한 변경을 보존한다.
2. 서비스 목적, 대상 사용자, 첫 화면, 이름·식별자, 로고 사용 범위, 언어, 인증 기능과 배포 대상을 정한다. 기존 답변이나 설정으로 알 수 있는 내용은 재사용한다. 미정인 화면을 임의로 구현하지 않는다.
3. 현재 브랜치와 diff, 복구할 기준 커밋을 확인한다. 설정·브랜드·문서·인증·빌드·배포에서 변경이 필요한 지점을 확인하고 보류 항목을 구분한다. 재개 시 실제 적용 결과를 먼저 확인한다.
4. 계획에서 출력한 대상만 변경한다. 기본값·기존 비밀값·기능 비활성 경계·언어 전환·브랜드 대체 이미지·공개 메타데이터·라이선스를 확인한다. 설정에 민감한 값은 출력하지 않는다.
5. [검증 절차](development.md)를 실행하고 적용 결과·누락·보류·복구 경로를 남긴다. 개발 환경의 확인 결과와 실제 배포를 구분한다.

## 초기화 이력

최초 B4FastAPI 기준은 `d1b82ae`, 편입한 B4React 기준은 `085b4ec`다. 당시의 [범위 및 브랜드 결정](https://github.com/Blueprint4Agent/Canvanity/blob/e22003c5c5da431b61cecede85e8088124e9f4ce/PROJECT_BRIEF.md)과 [초기화 감사](https://github.com/Blueprint4Agent/Canvanity/blob/e22003c5c5da431b61cecede85e8088124e9f4ce/PROJECT_INITIALIZATION_AUDIT.md)는 변경 당시의 기록이다. 현재 설정을 복구할 때는 현재 Git 기준점과 로컬 백업부터 확인한다.
