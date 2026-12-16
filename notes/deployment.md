# 배포 운영 절차

설치 모드와 빌드 명령은 [배포 가이드](deploy.md)를 참고하세요.

## 단일 서버 배포

초기 운영 구조는 브라우저 → 선택적 Cloudflare DNS/프록시 → Caddy HTTPS →
FastAPI 컨테이너 하나입니다. FastAPI가 `/api/v1`, `/config`, 빌드된 React SPA를
함께 제공합니다. PostgreSQL·Redis·선택적 메일 워커를 내부에서 실행하거나 기존
외부 서비스에 연결합니다. 프런트엔드 서버는 별도로 띄우지 않습니다.
이 구성에서 Cloudflare는 앞단이며 Docker 원본 서버는 AWS EC2 같은 호스트에
있어야 합니다. 외부 Nginx를 사용하는 구성은 [경로별 배포](#경로별-배포)를 따릅니다.

## 1. 서버 준비

Linux 서버에 Docker Engine·Compose 플러그인·Python 3·Git·Make를 준비합니다.
Compose는 `up --wait --wait-timeout`, `run --pull never`를 지원해야 합니다.
Node·uv·앱 Python 의존성은 이미지 빌드 안에서 설치합니다. Docker 볼륨용 영속 디스크와
빌드에 충분한 메모리·디스크를 확보하세요. 운영 서버에서 빌드하지 않으려면 검증된
사전 빌드 이미지를 사용합니다. EC2 arm64/amd64 등 서버 CPU와 이미지 아키텍처가
일치해야 합니다.

AWS에서는 고정된 공개 주소와 TCP 80/443 보안 그룹 규칙을 준비합니다. SSH는
운영자 주소로 제한하거나 구성한 관리 채널을 사용합니다. 앱 8000·PostgreSQL 5432·
Redis 6379·관측 도구 포트를 인터넷에 열지 마세요.
[AWS 보안 그룹 안내](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-rules-reference.html)를 참고하세요.

도메인의 A 레코드를 설정하고 IPv6를 실제 구성한 경우에만 AAAA를 추가합니다.
Cloudflare는 먼저 DNS-only로 원본 HTTPS·인증서 발급을 확인한 뒤 필요하면 프록시를
켜고 [Full (strict)](https://developers.cloudflare.com/ssl/origin-configuration/ssl-modes/full-strict/)를
사용하세요. 원본 인증서와 갱신 검증 경로를 유지합니다. HTTPS 리다이렉트 원본에
Flexible을 사용하지 마세요. `/api/*`, `/config`, `/health/*`, 인증 페이지와 SSE에는
전체 캐시 규칙을 적용하지 않습니다. Cloudflare 경유 로그인·OAuth·웹훅·스트리밍도
다시 확인하세요. 앞단 정책이 해당 동작에 영향을 줄 수 있습니다.

## 2. 새 설치 초기화

```sh
git clone https://github.com/Blueprint4Agent/Canvanity.git
cd Canvanity
make docker-init PUBLIC_DOMAIN=app.example.com
```

실제 소유한 도메인으로 바꾸세요. **새** `docker/.env`에 무작위 서명 키·DB/Redis
비밀번호를 생성하며 권한은 0600입니다. 비밀값을 출력하거나 기존 파일을 덮어쓰지
않습니다. 기존 .env 방식이며 비밀 파일·Secret Manager 기능을 추가한 것은 아닙니다.

배포 전 서버에서 `docker/.env`를 검토합니다.

- `APP_MODE=production`, `LOGIN_ENABLED=true`를 유지합니다.
- 데이터 생성 **전** 설치별 `COMPOSE_PROJECT_NAME`을 정합니다. 네트워크·볼륨을
  선택하는 값이므로 업데이트 때 바꾸면 안 됩니다.
- `APP_IMAGE`를 빌드·배포할 릴리스 태그로 정합니다. 사전 빌드 이미지는 명시적
  버전 태그나 레지스트리 digest를 권장하며 이전 이미지 참조도 기록합니다.
- 기본은 로컬 PostgreSQL·Redis입니다. 외부 서비스는 실제 연결값을 입력합니다.
  생성된 비밀번호가 외부 서비스의 계정 설정을 변경하지는 않습니다.
- 이메일·OAuth·Stripe는 제공업체 설정과 검증 전까지 비활성 상태를 유지합니다.
  외부 저장소도 별도 제공업체 설정이 필요합니다.
- HTTPS 초기화는 `PUBLIC_DOMAIN`, `APP_BASE_URL`, CORS, 공유 주소를 맞추고
  `COMPOSE_FILE=docker-compose.yml:docker-compose.https.yml`을 저장합니다.

기존 설치의 키를 새로 생성하지 마세요. 프로젝트 이름·인증정보·데이터 경로를 유지하고
필요한 값을 명시적으로 편집합니다. 선택적 개발 도구 `make docker-env-sync`는 uv를
요구하며 기존 값을 보존합니다. 데이터 백업과 DB 계정 비밀번호 변경은 별도 작업입니다.
`docker-check`는 실행 설정 사전 점검이며 주석·배치 동기화 검사가 아닙니다.

별도 파일은 `DOCKER_ENV_FILE=/absolute/path/production.env make docker-check`처럼
선택하고 다른 핵심 Docker 명령에도 동일하게 전달하세요. 상대 경로는 호출 위치를
기준으로 해석합니다. 파일은 Git 밖에 보관하고 내용을 커밋하지 않습니다. Compose
치환에서는 셸 값이 우선하므로 배포를 바꿀 때 남아 있는 `COMPOSE_FILE`, `PUBLIC_DOMAIN`,
`APP_IMAGE` 셸 변수를 확인하세요.

## 3. 점검과 배포

```sh
make docker-check
make docker-deploy
make docker-status
```

`docker-check`는 전체 설정을 출력하지 않고 실제 Compose 설정을 해석합니다.
운영 기본 키·휘발성 SQLite 경로·HTTPS 주소 불일치를 거부하고 Docker 데몬 접근을
확인합니다. 외부 제공업체 연결이나 DNS·인증서 발급 성공을 보장하지는 않습니다.

`docker-deploy`는 이미지를 준비하고 **이미지 안의 설정 모듈**로 검사한 뒤 로컬
DB/Redis → 필요 시 메일 워커 → API → 선택된 Caddy 순서로 준비 상태를 기다립니다.
기존 DB/Redis 컨테이너는 재생성하지 않습니다. 단일 인스턴스의 앱·워커·프록시 재생성
중에는 잠깐 중단될 수 있습니다. 같은 프로젝트에 배포 명령을 동시에 실행하지 마세요.
Beat·관측 도구는 계속 선택 사항입니다. 사용 중이라면 작업·관측 요건을 확인하고
같은 릴리스·환경 구성으로 명시적으로 갱신하세요.

[캔버스](canvases.md)의 에셋 삭제와 조회 원본 정리는 이메일 설정과 관계없이 같은 릴리스와
DB를 사용하는 워커와 Beat 한 대가 필요합니다. `make docker-celery-up`으로 기동하고
[인프라 가이드](infrastructure.md)에 따라 확인하세요. Beat는 에셋 정리를 매분,
조회 원본 정리를 매시간 예약합니다. 두 프로세스가 중단되면 집계 대상에서 만료된
자료가 빠져도 실제 저장소에서는 지워지지 않습니다.

성공 조건에는 HTTP readiness·실행 모드·SPA·JavaScript 자산과 Caddy 경유 메트릭·
문서·OpenAPI 차단이 포함됩니다. 공개 HTTPS 검사에서 인증서 검증을 끄지 않습니다.
서비스별 준비 대기와 HTTP 재시도 구간은 각각 기본 120초이며
`HEALTH_TIMEOUT_SECONDS=180 make docker-deploy`로 조절합니다. 실패하면 0이 아닌
종료 코드를 반환하고 성공으로 보고하지 않습니다. DB 마이그레이션 자동 롤백이나
이미지 tar 생성은 수행하지 않습니다.

```sh
make docker-deploy DEPLOY_SOURCE=build  # 기본: 현재 체크아웃 빌드
make docker-deploy DEPLOY_SOURCE=pull   # APP_IMAGE 가져오기, 사전 레지스트리 인증 필요
make docker-deploy DEPLOY_SOURCE=local  # 이미 빌드/로드된 이미지 사용
```

pull/local 이미지는 Canvanity 실행 파일·healthcheck·프런트엔드를 포함해야 합니다.
사전 빌드 이미지의 이름·공유 설정은 이미 내장되어 있어 서버 .env 변경만으로 갱신되지
않습니다. 오프라인 전달이 필요할 때만 `make docker-export` / `docker load -i <archive>`를
사용하세요. `make docker-build`는 기동 없이 이미지 빌드·설정 검증을 수행합니다.
`make docker-up`은 강제 재생성이나 외부 HTTP 검증 없이 준비된 이미지를 기동합니다.

## 4. 운영·업데이트·복구

```sh
make docker-status
make docker-smoke
make docker-logs DOCKER_SERVICE=app
make docker-logs DOCKER_SERVICE=caddy
```

업데이트 전 `docker-status`로 현재 이미지 식별자를 기록하고 PostgreSQL 또는 SQLite와
비공개 객체 데이터를 백업하며 복구 절차를 확인합니다.
[DB 백업 안내](../src/backend/DB_BACKUP_RESTORE.md)를 참고하세요. 이미지 tar는 DB·객체 데이터
백업이 아닙니다. 업데이트 과정에서 `down -v`, 볼륨 prune, 프로젝트 이름 변경을 하지 마세요.

검토된 Canvanity 리비전으로 갱신해 같은 커밋의 백엔드와 통합
프런트엔드를 사용합니다. 릴리스 변경·마이그레이션을 확인한 뒤 같은 환경·프로젝트에
새 이미지 태그를 배포합니다. `docker-smoke` 후 브라우저에서 실제 로그인·토큰 갱신,
사용 중인 이메일·OAuth·결제 콜백과 SSE를 검증합니다. healthcheck는 외부 사용자 흐름까지
증명하지 않습니다.

실패하면 상태·최근 로그를 확인합니다. 인프라와 데이터는 보존되지만 이전 API는 이미
교체됐을 수 있습니다. 스키마 호환성을 확인한 후에만 이전 `APP_IMAGE`를 선택하고
`DEPLOY_SOURCE=pull` 또는 `local`로 재배포하세요. 호환되지 않는 마이그레이션은 쓰기를
중지한 상태에서 검증된 백업 복구 절차를 따릅니다. 이미지 버전만 무작정 내리지 마세요.
배포 명령은 DB를 자동 복원하거나 볼륨을 삭제하지 않습니다.

`make docker-down`은 선택한 프로젝트를 중지하고 기본적으로 이름 있는 볼륨은 남깁니다.
일반 업데이트에 쓰는 명령은 아닙니다. 모든 핵심 명령은 선택한 환경 파일과 Compose
오버레이 목록을 유지합니다. [Compose 파일 선택](https://docs.docker.com/compose/how-tos/environment-variables/envvars/)을 참고하세요.

## 개발 모드 후원 링크

선택한 Docker 환경파일에 `VITE_BUY_ME_A_COFFEE_ENABLED=true`, `VITE_BUY_ME_A_COFFEE_URL=https://buymeacoffee.com/yourname`을 설정하고 `make docker-deploy`로 다시 빌드합니다. 기본값은 꺼짐이며 두 값은 비밀값이 아닌 공개 빌드 인자입니다. B4A 홈과 사이드바는 서버 `APP_MODE=development`에서만 링크를 표시하고 운영 모드에서는 설정과 무관하게 숨깁니다. 올바른 HTTPS 프로필 주소가 필요하며 외부 임베드는 추가하지 않습니다. Vite 빌드 시점 설정이므로 실행 환경만 바꾸거나 기존 이미지만 재시작해서는 반영되지 않습니다.

수동 Build 워크플로는 GHCR 이미지의 공개 프론트 빌드 인자로 `coffee_enabled`(기본 false), `coffee_url`을 받습니다. 서버 운영 모드에서는 이 설정과 무관하게 후원 링크가 숨겨집니다. 머지 후 `ref=main`, `publish_image=true`로 실행하면 `manual-main` 태그가 갱신됩니다.


## 공개 관리자 데모

`docker/.env`에 `DEMO_ENABLED=true`를 설정하고 기능이 포함된 이미지로 `make docker-deploy DEPLOY_SOURCE=pull`을 실행합니다. 기본값은 `false`이며 운영 모드에서도 사용할 수 있습니다. 런타임 설정이라 프런트엔드 이미지를 다시 빌드할 필요가 없고 `/config`의 `demo_enabled`로 확인할 수 있습니다.

비로그인 방문자도 프로필 드롭다운의 **관리자 패널 (데모)** 또는 홈 미리보기에서 `/demo/admin`, `/demo/admin/server`로 접근합니다. 기존 관리자 화면을 재사용하며 조회 전용 `/api/v1/admin/demo/users`, `/api/v1/admin/demo/status`를 호출합니다. 실제 관리자 API의 권한 검사는 유지됩니다.

활성화하면 실제 사용자 수·역할·활성/인증 여부·로그인 제공자·UTC 일 단위 가입/최근 로그인 날짜와 서버 상태·기능 활성 상태가 공개됩니다. 이름·이메일·DB 식별자는 키 기반 가명으로 대체하고 내부 연결 호스트·포트는 제거합니다. 검색도 가명만 대상으로 합니다. 소수 집단에서는 역할 등으로 추정할 여지가 있는 가명화 데이터입니다. 자격 증명·IP·프로필 데이터와 변경 API는 공개하지 않습니다. 결과는 프로세스별 최대 30초 캐시하며 오류 시 원본 데이터로 대체하지 않습니다. 최초 사용자 스냅샷은 전체 사용자의 최소 필드를 조회하므로 대규모 운영에서는 메모리 사용량을 점검한 뒤 사용합니다.

`DEMO_ENABLED=false`로 재배포하면 메뉴가 사라지고 데모 API는 404를 반환합니다. 가명을 바꾸려고 `SECRET_KEY`를 변경하지 마세요. 인증 토큰에도 사용하는 키입니다. 데모 활성화는 메트릭·트레이싱·로그 내보내기 또는 옵저버빌리티 스택을 켜지 않습니다.

## 경로별 배포

FastAPI가 React 빌드까지 제공하는 앱 전체를 하나의 URL 접두사 아래에 배포합니다.
기본값인 빈 문자열 또는 `/`는 기존 루트 배포를 유지합니다. 공용 Nginx, DNS,
HTTPS 인증서는 개별 앱 밖에서 운영자가 관리합니다. 서비스 이름은 하드코딩하지 않습니다.

## Docker 설정

배포할 프로젝트의 `docker/.env`에 다음과 같이 설정합니다. 이름과 포트는 예시입니다.

```dotenv
APP_BASE_PATH=/my-app
APP_BASE_URL=https://example.com/my-app
CORS_ORIGINS=https://example.com
VITE_PUBLIC_SITE_URL=https://example.com
APP_HOST_PORT=8001
COMPOSE_PROJECT_NAME=my-app
COMPOSE_FILE=docker-compose.yml
```

`APP_BASE_PATH`가 basePath 설정입니다. 영문·숫자·밑줄·하이픈과 단일 `/` 구분자를
허용하며 `/demos/my-app` 같은 중첩 경로도 가능합니다. 마지막 `/`는 정규화합니다.
URL, 쿼리, 프래그먼트, 퍼센트 인코딩, `.`·`..` 경로는 거부합니다.
`CORS_ORIGINS`와 `VITE_PUBLIC_SITE_URL`은 **접두사 없는 origin**을 유지합니다.
백엔드가 생성된 공유/소개 문서 URL을 런타임 `APP_BASE_URL`에 맞춥니다.

런타임 경로를 지원하는 이미지를 한 번 빌드한 뒤 재사용합니다.

```sh
make docker-build
DEPLOY_SOURCE=local make docker-deploy
```

`APP_BASE_PATH`는 **실행 시 설정**입니다. FastAPI가 JavaScript 실행 전에 HTML에
기준 URL과 경로 메타데이터를 넣으며 JS/CSS 빌드 파일은 동일하게 유지됩니다.
별도 프런트엔드 서버는 필요하지 않습니다. `/my-app`을 `/another-app`으로 바꾸려면
`APP_BASE_PATH`, `APP_BASE_URL`, Nginx 조각을 바꾸고
`DEPLOY_SOURCE=local make docker-deploy`로 기존 이미지를 사용해 컨테이너를 재생성합니다.
단순 `docker restart`는 수정한 Compose 환경 파일을 읽지 않습니다. 실행 중 즉시
변경되는 설정이 아니라 시작 시 읽는 설정입니다. 기본 `make docker-deploy`는 빌드를
수행하므로 기존 이미지 재사용 시 `DEPLOY_SOURCE=local`을 명시합니다.

같은 이미지를 별도 Compose 프로젝트에서 `/community`, `/tracker`, `/origin`으로
동시에 실행할 수 있습니다. 각 실행의 환경 설정과 포트만 구분합니다. 포크별 코드가
달라지면 각 코드의 빌드는 필요하지만 경로 변경만으로는 재빌드하지 않습니다.
이전 고정 경로 이미지는 이번 런타임 지원 버전으로 한 번 교체해야 하며, 이후 경로
변경에는 새 이미지가 필요하지 않습니다. 기존 고정 경로 산출물은 계속 빌드 경로
일치를 검사하며 매니페스트 없는 기존 루트 빌드도 호환됩니다.

이 구성에서는 루트 전용 Caddy HTTPS 오버레이를 사용하지 않습니다. 앱마다 Compose
프로젝트, 시크릿, 영속 데이터를 구분합니다. 코드가 같으면 이미지는 공유할 수 있습니다.
앱 포트는 기본적으로
호스트 loopback에만 바인딩합니다. Nginx도 컨테이너라면 사설 Docker 네트워크와 앱별
고유 네트워크 별칭의 8000번 포트로 연결합니다. 그 안의 `127.0.0.1`은 호스트가 아닌
Nginx 컨테이너 자체입니다. 앱 upstream 포트를 외부에 공개하지 않습니다.

## 외부 Nginx 연결

`docker/nginx/app-location.conf.template`은 기존 HTTPS `server` 블록 안에 넣는
접두사별 조각입니다. 전체 서버나 TLS 설정을 생성하는 파일은 아닙니다.

```sh
export APP_BASE_PATH=/my-app
export APP_UPSTREAM=127.0.0.1:8001
envsubst '${APP_BASE_PATH} ${APP_UPSTREAM}' \
  < docker/nginx/app-location.conf.template > /tmp/my-app.locations.conf
```

템플릿에는 마지막 `/` 없는 비어 있지 않은 경로를 사용합니다. envsubst 변수 목록을
명시해야 `$http_host` 같은 Nginx 변수가 보존됩니다. 렌더링한 파일을 기존 HTTPS
`server` 블록에서 include하고 `nginx -t` 통과 후 Nginx를 reload합니다.
DNS는 해당 서버 IP를 가리킵니다. 루트 배포는 기존 루트 프록시 구성을 사용합니다.

`proxy_pass` 뒤의 `/`를 유지해야 `/my-app/api/v1/...` 요청이 내부에서는
`/api/v1/...`로 전달됩니다. FastAPI는 URL·리다이렉트를 만들 때 외부 접두사를 복원합니다.
접두사를 그대로 전달하거나 Uvicorn `--root-path`를 추가로 설정하지 마세요.
`X-Forwarded-Prefix` 헤더를 신뢰해 경로를 결정하지 않습니다.
OAuth 콜백이 HTTPS를 유지하도록 Uvicorn의 forwarded-header 신뢰 주소를 실제 프록시
주소/사설 네트워크로 설정합니다. `docker/.env`의 `FORWARDED_ALLOW_IPS`에 실제 프록시
IP 또는 CIDR을 지정합니다. 기본값은 `127.0.0.1`이며 외부 접근 가능한 upstream에
`*`를 지정하지 않습니다. 신뢰 범위는 외부에 노출되지 않은 프록시로 제한합니다.
템플릿은 SSE 버퍼링을 끄고 docs/metrics를 비공개로 유지합니다.
DNS·인증서·공용 Nginx 설치는 자동 수행하지 않습니다.

## 로컬 또는 수동 모놀리식 패키징

```sh
make frontend-package
```

백엔드 환경에도 `APP_BASE_PATH=/my-app`과 해당 경로를 포함한 `APP_BASE_URL`을 설정하고
백엔드를 실행합니다. 접두사를 제거하는 프록시를 통해 접속합니다.
Vite를 별도 실행한다면 `src/frontend/.env`의 `VITE_BASE_PATH`를 설정하고,
`VITE_API_BASE_URL`에는 접두사를 포함한 **프록시 뒤 백엔드 공개 URL**을 지정합니다.
API만 실행하는 개발 환경에는 프런트엔드 매니페스트가 필요하지 않습니다.
데스크톱 앱의 정적 파일은 보통 `/`를 유지하고 `VITE_API_BASE_URL`만 원격 백엔드의
접두사를 포함한 URL로 설정합니다.

## 인증과 검증

브라우저 저장소 키와 refresh 쿠키 이름은 정규화된 경로로 구분합니다.
쿠키 생성·삭제 경로는 `<basePath>/`이며, 루트 배포의 기존 이름과 키는 유지합니다.
경로 변경 후에는 다시 로그인해야 하며 기존 루트 세션을 자동으로 가져오지 않습니다.
같은 origin의 경로 구분은 보안 격리나 통합 로그인을 제공하지 않습니다.
독립 앱은 시크릿과 데이터 저장소도 분리합니다.

이메일 링크는 `APP_BASE_URL`을 사용합니다. OAuth 콜백에는 접두사를 포함합니다.
예: `https://example.com/my-app/api/v1/auth/oauth/google/callback`.
결제를 활성화하면 Stripe return/webhook URL도 해당 경로로 설정합니다.
외부 제공자 설정은 자동화되지 않습니다. 타입 API 계약의 endpoint 경로는 앱 내부
기준을 유지하며, 계약에 기록된 쿠키 이름은 기본 루트 배포를 설명합니다.

공개 접두사의 끝 `/` 리다이렉트, `/my-app/home` 직접 접근·새로고침, lazy route,
이미지, `/my-app/config`, 로그인·갱신·로그아웃, SSE를 확인합니다. 다른 앱의 로그인도
유지되어야 합니다. 없는 API·정적 파일은 SPA가 아닌 404를 반환해야 합니다.
내부 헬스체크는 계속 `/health/ready`를 사용합니다. `make docker-smoke`는 내부
upstream과 패키징된 파일을 검사하며 외부 Nginx/TLS 검증을 대신하지 않습니다.

공개 소개 문서·canonical·사이트맵 URL에도 접두사가 반영됩니다. `/robots.txt`는
도메인 전체 기준이므로 공용 게이트웨이에서 정책과 사이트맵 목록을 합쳐 제공해야 합니다.
접두사 아래의 robots.txt는 생성 산출물일 뿐 도메인 전체 크롤링 정책이 아닙니다.
IndexNow도 도메인 소유권 구성을 게이트웨이에서 정리하기 전에는
`INDEXNOW_ENABLED=false`로 유지합니다.

`make base-path-deployment-test`는 임시 이미지 하나를 두 런타임 경로에 재사용해 실제 Nginx 경로,
브라우저 이동, SSE와 앱 간 세션 분리를 검증합니다. Docker·프런트엔드 의존성·
Playwright Chromium이 필요하며 테스트 컨테이너·네트워크·이미지는 정리합니다.
기존 앱 스택과 볼륨은 변경하지 않습니다.

## 시작 및 종료 화면

API의 기본값은 `STARTUP_DISPLAY=auto`입니다. 폭 76칸 이상의 대화형 터미널에는
설정한 브랜드 배너, 서비스 아이콘, 영어 상태 표가 표시됩니다. 서비스 역할,
설정된 스택, 활성화 여부, 실제 점검 결과를 각각 분리합니다.
상단에는 APP_MODE 기준 `Mode: Development/Production`과 LOGIN_ENABLED 기준
`Login: Enabled/Disabled`를 표시합니다. 로그인을 끈 개발 환경에는
`Bootstrap session`을 덧붙입니다. APP_ENV는 실행 모드가 아닌 관측용 라벨입니다.

- `Yes / Checking…`: 활성화되어 점검 중입니다.
- `Yes / Verified`: 해당 서비스의 시작 검증이 완료되었습니다.
- `Yes / Configured`: 설정 검증만 완료되었습니다. OAuth에 사용하며, SMTP 연결
  점검을 껐다면 `Connection check skipped`를 함께 표시합니다.
- `No / Not checked`: 비활성화되어 점검하지 않았습니다.
- `Failed`: 점검 실패로 시작을 중단합니다. 뒤의 활성 서비스는 `Not run`입니다.
- Database는 `Migrating… → Ready`로 진행합니다. Alembic 성공 후 요청을 받으며,
  startup에서 ORM `create_all`을 실행하지 않습니다. 새 모델이 migration보다 먼저
  저장돼 reload되더라도 이전 revision에 테이블을 몰래 만들지 않습니다.

정상 종료 시 같은 스타일의 표에서 Database, Cache, Storage가
`Closing… → Closed`로 바뀝니다. Cache는 Redis 또는 Redis · In-memory이며,
지연 생성 클라이언트를 열지 않았다면 `Not opened`입니다. API 프로세스의
클라이언트 정리이며 외부 DB·Redis 서버나 Celery worker를 종료하는 것은 아닙니다.
DB 정리에 실패해도 Redis와 스토리지 정리는 시도합니다. 모든 정리가 성공한
정상 종료에만 마지막으로 브랜드 종료 인사를 표시합니다. 시작 실패, 정리 실패,
강제 프로세스 종료에서는 정상 종료 인사를 표시하지 않습니다.

| 설정 | 동작 |
| --- | --- |
| `STARTUP_DISPLAY=auto` | 터미널 애니메이션, Docker·파일 출력에서는 정적인 배너와 결과 표 |
| `STARTUP_DISPLAY=plain` | 줄 단위 시작·종료 상태 로그 |
| `STARTUP_DISPLAY=off` | 기존 서비스·Uvicorn 시작·종료 로그 |
| `NO_COLOR=1` | 색상 제거, 터미널 갱신은 유지 |
| `LOG_LEVEL=WARNING` 이상 | INFO 수준 화면과 종료 인사 미출력 |

Docker·파일 출력에는 커서 애니메이션 없이 배너와 최종 시작·종료 표를 남깁니다.
로그 수집용 줄 단위 출력은 plain을 선택합니다. 좁거나 기능이 제한된 터미널, `--workers`, `WEB_CONCURRENCY`,
`UVICORN_WORKERS`로 확인되는 다중 worker에서는 일반 로그를 사용합니다.
Python 코드로 다중 worker를 지정한다면 `STARTUP_DISPLAY=plain`을 설정합니다.
reload 관리 프로세스의 로그는 유지되며, 교체되는 앱 프로세스마다 점검합니다.

중복 로그는 콘솔에서만 정리합니다. 원본 로그는 OTLP·파일 핸들러에서 유지하고,
경고·오류는 표 위에 표시합니다. 연결 문자열·비밀번호·공급자 응답은 표에
추가하지 않습니다. Cache는 OAuth·메일·결제·DB 초기화 전에 5초 제한으로 Redis PING을 수행합니다.
실패하면 시작을 중단하고 확보한 클라이언트를 정리합니다. Redis · In-memory는
개발용 FakeRedis입니다. 시작 때 연 클라이언트는 종료 표에서 정리합니다.
실제 worker 검증이 없는 Celery를 정상으로 표시하지 않습니다.

요청 로그와 장애 조사에 필요한 정보는 [인프라 가이드](infrastructure.md)를 참고하세요.
자격 증명·연결 문자열·고객 데이터가 포함된 로그는 공유하지 마세요.

## 검색 노출과 공개 절차

Canvanity는 사용자 지정 브랜드입니다. 기본 템플릿의 `/about/`과 `/about/ko/`는
이 빌드에서 생성되지 않습니다. 자체 공개 콘텐츠를 준비하기 전까지
`VITE_PUBLIC_DISCOVERY=false`와 `INDEXNOW_ENABLED=false`를 유지합니다.
공유 링크를 공개하기 전에 [공유 메타데이터](deploy.md#공개-링크-공유-메타데이터)를
실제 공개 주소로 빌드하고 익명 사용자가 보는 HTML과 이미지를 확인하세요.

공개 페이지를 운영할 때는 실제 HTML 응답과 대표 주소, 언어별 링크,
`robots.txt`, `sitemap.xml`, 공개 매니페스트를 점검합니다. 비공개 경로는 인증으로 보호하세요.
검색 도구에 사이트를 등록하고 소유권을 확인한 뒤 해당 사이트맵을 제출합니다.
없는 정적 파일은 HTML 요청에도 404를 반환해야 합니다.

로컬 검증, 소스 병합, 이미지 배포, URL 제출과 실제 색인 결과를 구분해 기록하세요.
대상 환경의 커밋과 이미지 식별자, 실행한 검사, DNS·TLS, 로그인·갱신, 제공자 콜백과
백업 복원 결과를 남깁니다. 공개 산출물에는 라이선스와 제3자 고지를 유지합니다.

## IndexNow 선택 설정

기본값은 꺼짐입니다. `python3 -c 'import uuid; print(uuid.uuid4().hex)'` 등으로 공개 소유
확인값을 만들고 VITE_INDEXNOW_KEY에 넣어 재빌드합니다. API 비밀키가 아니며
/<key>.txt에 같은 값이 공개됩니다.

먼저 배포된 사이트를 대상으로 제출 없이 확인합니다.

```bash
python3 scripts/indexnow.py --origin https://app.example.com --key YOUR_PUBLIC_KEY
```

`--submit`을 붙이면 실제 제출합니다. docker/.env의 `INDEXNOW_ENABLED=true`는
`make docker-deploy` 정상 응답 검사 후 같은 제출 도구를 실행하게 합니다.
배포된 매니페스트와 docker/.indexnow/accepted.json을 비교하고 Sitemap·키·canonical을
검사한 뒤 추가·수정·삭제된 공개 URL만 보냅니다. 삭제 URL은 404/410이어야 합니다.
200/202는 제출 수락이며 색인 완료가 아닙니다. 수락 후만 로컬 기록을 갱신하고 실패 시
유지합니다. 변경이 없으면 제출하지 않습니다. 기록을 잃으면 현재 URL을 신규로 취급하므로
배포 간 유지하고, 다른 도메인은 별도 --state 경로를 사용합니다. 제출 실패는 이미 배포된
컨테이너를 되돌리지 않습니다. 원인을 해결하고 제출 명령만 재실행합니다.
자동 push·PR·예약 Actions나 Google Indexing API 호출은 추가하지 않습니다.
