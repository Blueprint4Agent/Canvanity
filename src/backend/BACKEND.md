# 백엔드 엔지니어링 가이드

> Canvanity 적용: 개발 문서·커밋·PR은 한국어이며, src/frontend는 같은 저장소의 일반 디렉터리입니다. 루트 AGENTS.md와 notes/project-setup.md를 우선합니다.

이 프로젝트는 에이전트 중심 코딩 패턴에 맞춰 최적화되어 있으며, 사람과 에이전트 모두 일관되고 높은 품질의 결과를 유지하기 위해 동일한 규칙을 따라야 합니다.

## 0) 범위와 우선순위

- 범위: `src/backend` 하위 전체
- 백엔드 작업 전 읽기 순서:

1. 루트 `AGENTS.md`
2. 이 문서 (`src/backend/BACKEND.md`)
3. 테스트 추가/변경 시 테스트 가이드 (`src/backend/TEST.md`)

- 충돌 시 우선순위:

1. 루트 `AGENTS.md`
2. 이 문서
3. 로컬 파일 주석 및 기존 코드 스타일

## 요청 처리와 코드 탐색

[요청 처리 예시와 모듈 지도](../../notes/architecture.md)를 먼저 확인합니다. URL은 라우터에서, 업무 순서는 유스케이스에서, 기능별 규칙은 모듈에서 찾습니다.

```mermaid
flowchart LR
    R[Router] --> U[UseCase] --> M[Module] --> P[저장소]
    P --> D[(DB)]
```

| 코드 위치 | 책임 |
| --- | --- |
| [main.py](app/main.py) | FastAPI 수명주기, 미들웨어, 예외 핸들러, 라우트·OpenAPI·정적 파일 등록 |
| [http/](app/http/) | 인증·쿠키·쿼리 의존성, 오류 매핑, SSE 응답, SPA fallback |
| [routers/v1/](app/routers/v1/router.py) | URL 등록, HTTP 입력 검증, 공개 오류와 응답 계약 |
| [usecases/](app/usecases/) | 요청자의 행위에 필요한 모듈 호출 순서와 결과, 트랜잭션 범위 |
| [modules/](app/modules/) | 기능별 공개 계약, 도메인 규칙, 저장소와 외부 연동 구현 |
| [common/](app/common/) | 공용 계약과 값, 유스케이스 기반 클래스, 공용 도메인 예외 |
| [infrastructure/](app/infrastructure/) | 공용 DB·Redis·메일·Celery·실시간 전송·스토리지·관측 구현 |
| [config/](app/config/runtime.py) | 환경 설정 로딩과 타입별 설정 구성 |
| [injection.py](app/injection.py) | 타입 기반 주입, 트랜잭션 데코레이터 |
| [workers/](app/workers/), [cli/](app/cli/) | 작업 실행, 운영자 명령, 계약 내보내기 |

### HTTP 경계

- `app/routers/v1/router.py`를 `/api/v1`에 등록합니다. FastAPI 의존성은 `app/http/dependencies/`에 둡니다. 세션 전용, API 키 허용, 관리자 및 사용자 목록 권한은 각 경로의 인증 계약을 따릅니다. 요청 크기 제한, 쿠키, 헤더, 리다이렉트와 SSE 프레임은 전송 계층에 둡니다.
- `routers/v1/`의 최상위 동기·비동기 함수는 같은 파일의 `APIRouter`에 등록한 공개 엔드포인트여야 합니다. 검증 메서드는 모델에 두고 공용 도우미는 `routers/common/`에 둡니다. [콜백 URL 생성 함수](app/routers/common/urls.py)는 OAuth 라우터에서만 사용합니다.
- 공개 함수에 반환 타입을 선언합니다. JSON 핸들러는 `response_model`과 반환 타입을 일치시키고 [ResponseModel](app/routers/common/responses.py)을 상속한 모델의 `model_validate(output)` 또는 `model_validate(output.value)`로 변환합니다. 내부 이름이 다르면 `validation_alias`를 사용하고 커밋 후 처리 전용 필드가 공개되지 않는지 확인합니다.
- [캐시 의존성](app/http/dependencies/cache.py)은 전체 라우터 또는 해당 경로에 `Depends(no_store)`나 `Depends(private_no_store)`로 적용합니다. 스트림과 바이너리 응답은 직접 헤더를 설정합니다.
- 로그인·갱신·OAuth 콜백은 라우트 데코레이터와 `@inject` 사이에 `@with_refresh_cookies`를 둡니다. 로그인과 갱신은 `RefreshSession`, OAuth 성공은 `RefreshRedirect`를 반환합니다. 폼 토큰 발급에는 쿠키를 붙이지 않습니다. 로그아웃과 탈퇴에는 `@clear_refresh_cookies`를 적용해 성공 시에만 쿠키를 만료시킵니다.
- 단일 라우터에서만 쓰는 요청·응답 모델은 [해당 라우터](app/routers/v1/board/boards.py)에 둡니다. 여러 라우터가 사용하는 입력, 응답, 필드 타입만 [routers/common](app/routers/common/)의 `requests.py`, `responses.py`, `types.py`에 둡니다. 새 JSON 입력은 [RequestModel](app/routers/common/requests.py)로 알 수 없는 필드를 거부합니다. 라우터는 필요한 필드만 유스케이스의 `Input`에 전달합니다.
- 라우터와 업무 계층 양쪽에서 필요한 [주소·가입 조건](app/common/domain/community/board_fields.py)이나 저장 문서 규칙만 [공통 도메인](app/common/domain/community/)에 둡니다. [보드 주소 값 객체](app/modules/community/board/domain/slug.py)처럼 기능 전용 값은 모듈이 소유하고 HTTP를 거치지 않아도 검증합니다. 업무 명령과 결과는 기능별 `interface.py`에, 여러 기능이나 공용 저장소에서 함께 쓰는 계약은 [커뮤니티 공용 인터페이스](app/modules/community/common/interface.py)에 둡니다.
- 라우터가 오류 응답을 문서화할 때 [오류 코드](app/common/community_errors.py)를 공유합니다. [업무 예외](app/modules/community/common/exceptions.py)는 모듈에서 발생시키고 HTTP 상태와 응답 본문은 전송 계층에서 결정합니다.
- 라우터 데코레이터 아래에 `@inject`를 붙이고 키워드 전용 인자로 유스케이스를 선언합니다. 요청을 유스케이스 입력으로 변환한 뒤 `await operation.execute(data)`를 호출합니다. `main.py`의 직접 등록 경로도 업무를 위임합니다.
- 모놀리식 빌드는 `app/static/dist`에 배치합니다. SPA fallback은 비 API HTML 탐색에 한정하며 API 오류와 누락된 정적 파일의 404를 유지합니다. [배포 가이드](../../notes/deployment.md)를 따릅니다.

### 유스케이스와 모듈

[보드](app/routers/v1/board/)와 [캔버스](app/routers/v1/canvas/) 라우터는 기능별로 나누고 [v1 라우터](app/routers/v1/router.py)에서 묶습니다. 커뮤니티 유스케이스는 기능별 패키지 안에 작업당 한 파일을 둡니다. 예를 들어 [보드 개설](app/usecases/board/create_board.py)은 `Input`, `Output`, `CreateBoard`를 함께 정의합니다. 라우터는 `Input as CreateBoardInput`처럼 별칭으로 입력을 구분합니다. 워커 전용 작업은 [community_cleanup](app/usecases/community_cleanup/)에서 관리합니다.

- 유스케이스는 입력과 출력을 선언하고 생성자로 필요한 모듈의 공개 계약을 받습니다. [회원가입](app/usecases/registration/register_user.py)은 계정·비밀번호·로그인 식별자·알림을 같은 업무 단위로 조합합니다. 입력 형식은 HTTP에서 확인하고, 닉네임이나 비밀번호와 같은 도메인 값의 규칙은 모듈을 직접 호출해도 적용합니다.
- `auth/`, `user/`, `billing/`, `admin/`, `notification/`, `community/` 아래 각 하위 모듈이 기능을 소유합니다. `api_key/`, `inquiry/`도 각각 독립 모듈입니다. **모듈 간 호출과 참조는 금지합니다.** 같은 그룹의 형제 모듈도 공개 인터페이스를 가져오거나 주입받을 수 없습니다. 여러 모듈이 필요한 작업은 유스케이스에서 조합합니다. 그룹의 `common/`에는 하위 모듈에 의존하지 않는 공통 요소를 둡니다.
- **의존성 역전을 적용합니다.** `app/modules/community/<기능>/interface.py`가 공개 계약을 선언하고 `module.py`가 구현합니다. 모듈 생성자에는 필요한 정책·저장소·외부 연동의 계약을 선언합니다. 구체 저장소를 직접 만들거나 인프라에서 가져오지 않습니다. 패키지 초기화 파일은 비워 둡니다.
- 구현체는 해당 `Protocol`을 직접 상속합니다. `app/injection.py`가 모듈 구현과 인프라, 공용 `provider.py`를 탐색하므로 별도의 등록 목록을 만들지 않습니다. 반환 타입을 선언한 인자 없는 `provide_*` 함수가 설정과 공용 자원을 제공합니다. 업무 코드가 주입 컨테이너나 환경 변수를 직접 조회하지 않습니다.
- 공용 인프라는 모듈·유스케이스·앱 진입점을 참조하지 않습니다. 제공자 SDK 호출, 연결과 종료, 외부 오류의 정규화는 인프라가 담당합니다. `app/main.py`가 앱별 자원과 종료 순서를 관리합니다. DB 종료 중 실패해도 Redis를 정리합니다.

### 커뮤니티 저장소와 정책

| 필요 범위 | 계약 | 구현 |
| --- | --- | --- |
| 한 기능의 저장소 | 기능 안의 [repository.py](app/modules/community/interest/repository.py) | 같은 기능의 [infrastructure/repository.py](app/modules/community/interest/infrastructure/repository.py) |
| 여러 기능이 공유하는 저장 단위 | [common/repository/](app/modules/community/common/repository/) 아래 `<기능>.py` | [common/infrastructure/](app/modules/community/common/infrastructure/) 아래 `<기능>_repository.py` |
| 보드·캔버스 접근 판단 | [board_permission.py](app/modules/community/common/domain/board_permission.py)의 `BoardPermissionPolicy`와 [canvas_access.py](app/modules/community/common/domain/canvas_access.py)의 `CanvasAccessPolicy` | 같은 파일의 `BoardPermissions`와 `CanvasAccess`를 [공급자](app/modules/community/common/infrastructure/provider.py)가 조립 |

커뮤니티의 28개 ORM 모델은 [schema.py](app/modules/community/common/infrastructure/schema.py)에 모읍니다. 정책은 [entity.py](app/modules/community/common/domain/entity.py)의 `Protocol`로 필요한 필드를 읽습니다. 새 기능이 기존 보드 권한을 확인할 때는 공통 정책을 주입받고, 현재 트랜잭션에서 읽은 데이터로 판단합니다. [보드 개설 예시](../../notes/architecture.md#보드-개설과-의존성-역전)에서 공유 저장소의 적용 범위를 확인할 수 있습니다.

### 관계형 저장소 책임 경계

- SQL 조건·조인·정렬·잠금·페이지 처리·ORM 쓰기 및 DB 오류 해석은 저장소와 트랜잭션 구현에서 처리합니다. 라우터·인증 의존성·유스케이스·모듈 정책은 직접 또는 헬퍼를 통해 세션을 얻거나 전달받아 CRUD·커밋·롤백을 실행하지 않습니다. DB 상태 점검과 Redis는 별도 인프라 경계를 따릅니다.
- `@transactional`은 사전 조건을 검사하고 `execute`를 트랜잭션 안에서 실행합니다. 같은 커밋이 필요한 저장소들은 `CurrentSession`을 사용합니다. `before_execute`의 조기 반환이나 본문·커밋 실패 시 `after_commit`은 실행되지 않습니다. 커밋 후 오류는 이미 저장된 데이터를 취소하지 않습니다.
- 자체 커밋을 수행하는 저장소나 `OpenSession`은 외부 트랜잭션과 독립적입니다. 커뮤니티의 복합 갱신은 저장소의 동일 트랜잭션에서 현재 권한과 버전을 재검사합니다. 파일 업로드처럼 예약과 완료 저장 사이에 외부 호출이 필요한 경우 단계별 실패와 커밋 결과 불명에 대비해 보상 경로를 유지합니다.
- 유스케이스는 공개 결과와 도메인 예외 또는 명시된 복구용 실패 계약을 사용합니다. DB 제약 이름, 드라이버 코드, `error.orig`는 해석하지 않습니다.

### 실시간 이벤트와 백그라운드 작업

- 문의 변경과 알림함 기록은 같은 트랜잭션으로 처리하고 커밋한 뒤에만 갱신 이벤트를 발행합니다. 알림 삭제 후에도 중복 방지 키를 보존합니다. SSE 연결은 현재 사용자 ID에 바인딩하며 [이벤트 유스케이스](app/usecases/events/stream_events.py)와 `app/infrastructure/realtime/`에서 구독·heartbeat·전송을 처리합니다. 연결이 끊긴 동안의 변경은 API 재조회로 복구합니다.
- 메일 요청은 `MailModule`을 통합니다. 워커는 큐 입력 검증과 Celery 재시도를 담당합니다. 모듈은 만료·재시도 한도·배송·실패 보관을 담당합니다. DB와 브로커 사이의 유실을 복구해야 하는 작업은 outbox와 재처리 경로를 둡니다. [백그라운드 작업](../../notes/infrastructure.md)에서 실행 조건을 확인합니다.

## 1) 포맷팅 및 린팅 (Ruff 우선)

- `src/backend/pyproject.toml`은 백엔드 툴링/의존성 설정의 단일 기준입니다.
- 기본 백엔드 패키지/런타임 워크플로는 `uv`를 사용합니다.
- `pyproject.toml`과 lockfile 변경은 같은 변경셋에서 동기화되어야 합니다.
- 파이썬 스타일의 단일 기준은 Ruff입니다.
- 자동 수정·포맷팅이 필요하면 `make backend-format`을 사용하고 diff를 확인해 무관한
  변경을 보존합니다. 이미 통과하는 코드에 수정 명령을 반드시 실행할 필요는 없습니다.
- 커밋 전 루트 `make verify-plan` / `make verify`가 필요한 린트·포맷 검사·아키텍처·
  테스트·계약을 선택합니다. `notes/development.md`를 따르며 개별 명령으로 계획을 축소하지 않습니다.

- 라인 길이 및 포맷팅 동작은 `src/backend/pyproject.toml`의 Ruff 설정을 따릅니다.
- `black`/`isort` 섹션이 있더라도 Ruff 명령을 기본 워크플로로 사용합니다.

## 2) 타입 애노테이션 규칙

- 내장 파이썬 타입 문법을 우선 사용합니다.

1. `list[str]`, `dict[str, int]`, `set[str]`, `tuple[int, str]`
2. Optional은 `X | None`
3. Union은 `A | B`

- `typing.List`, `typing.Dict`, `typing.Optional`, `typing.Union` 사용 금지
- `Any`, `Literal`, `Annotated`, `TypeAlias`는 꼭 필요한 경우에만 사용
- 공개 함수(router 핸들러, 공개 모듈·유스케이스 메서드, 공개 util 함수)는 반환 타입 선언 필수
- private 모듈·유스케이스 메서드도 가능하면 타입 선언 권장

## 3) 오류와 관측

- [공용 예외](app/common/exceptions.py)의 `DomainError`를 기반으로 공개 오류를 정의하고 [HTTP 오류표](app/http/exception_handlers.py)의 `HTTP_ERRORS`에 코드·상태·기본 메시지를 연결합니다. 경로별 오류는 [OpenAPI](app/http/openapi.py)의 `error_responses`로 선언합니다. 인증 의존성에 따른 오류도 함께 검토합니다. 입력 검증 오류에는 제출 값이나 예외 문맥을 노출하지 않습니다.
- `RequestLoggingMiddleware`가 응답 시작 시 접근 로그를 한 번 남깁니다. 소요 시간은 헤더를 보내기까지의 시간입니다. SSE 전송이 나중에 실패해도 이미 보낸 상태 코드는 바뀌지 않습니다. 메서드와 라우트 템플릿, 처리 함수, 상태, 소요 시간과 오류 코드를 남기고 원시 URL, 본문, 인증정보는 제외합니다.
- 내부에서 처리하고 종료한 실패에는 `app.common.logging.report_error`와 정해진 코드를 사용합니다. HTTP 경계나 워커로 전파할 실패를 중복 기록하지 않습니다. 운영 트래픽에서 DEBUG를 활성화하지 않습니다.

## 4) 계약과 검증

1. 라우터·스키마를 변경하면 루트 `make contract-export`로 `src/contracts/openapi.json`을 갱신합니다. [계약 가이드](../../notes/contracts.md)에 따라 `src/frontend/contracts/openapi.json`과 출처 정보를 함께 동기화하고 `make frontend-api-generate`로 타입을 생성합니다.
2. `make contract-check`와 `make frontend-api-check`의 계약·생성 타입 일치 여부를 확인합니다. 보호 경로의 인증 오류, SSE의 스트림 스키마, 리다이렉트와 JSON 응답을 구분합니다.
3. [테스트 규칙](TEST.md)과 [검증 정책](../../notes/development.md)에 따라 루트에서 `make verify-plan` 후 `make verify`를 실행합니다. 브랜치 전체는 두 명령에 같은 `VERIFY_BASE`를 지정합니다. 시작·완료 시 진입점과 공개 계약, SQL 및 권한 경계, 오류와 커밋 후 처리도 수동으로 확인합니다.

## 5) DB 마이그레이션 규칙 (Alembic)

- Alembic은 DB 스키마/마이그레이션 관리에만 사용합니다.
- 앱 startup은 Alembic만 스키마를 생성/변경하며 성공 후 요청을 받습니다. 뒤이어
  `create_all`을 실행하면 reload 중 migration이 없는 새 ORM 테이블이 이전 revision에
  생성될 수 있으므로 금지합니다. 기존 `init_db` 공개 helper는 명시적인 격리 스키마
  준비 용도로만 유지하고 런타임에서 호출하지 않습니다.
- 스키마 이력/버전 마이그레이션 관리가 필요할 때는 Alembic revision을 DB 변경 로그의 기준으로 사용합니다.
- SQLAlchemy 모델/스키마 추가/변경/삭제 시 Alembic 마이그레이션 업데이트는 필수입니다.
- 표준 워크플로:

1. ORM과 `alembic/env.py`의 스키마 등록 업데이트
2. Alembic revision 생성
3. 마이그레이션 스크립트 검토 및 조정
4. `upgrade` 적용
5. `downgrade` 경로 검증

- 격리된 개발 DB의 명령 예시 (`src/backend`에서 실행):
1. `alembic revision --autogenerate -m "describe-schema-change"`
2. `alembic upgrade head`
3. `alembic downgrade -1`

- 주요 위치:

1. Config: `src/backend/alembic.ini`
2. Env 스크립트: `src/backend/alembic/env.py`
3. Revision 파일: `src/backend/alembic/versions/*.py`

- 규칙:

1. Revision 메시지/파일은 의도를 명확히 설명
2. 데이터 마이그레이션 로직은 가능하면 idempotent 하게 구현
3. FK/index/unique 변경의 downgrade 가능성 검증
4. Revision id는 `NNNN_snake_case` 형식
5. Revision id 길이는 32자 이하
6. 공유/운영 환경에서는 마이그레이션 실패 시 rollforward-first 원칙 적용 (기본: no downgrade)
7. 마이그레이션 사고 대응은 `src/backend/DB_BACKUP_RESTORE.md`를 따름
8. 백업/복구 작업은 `src/backend/DB_BACKUP_RESTORE.md`를 따름

## Trace ID 연결

[서버 스팬](app/infrastructure/observability/tracing.py)에서 `http.url`, `http.target`, `url.full`의 쿼리를 제거하고 `url.query`를 비웁니다. OAuth 콜백의 코드와 상태 값은 실제 요청 처리에만 사용합니다.

로그와 `X-Trace-ID`는 유효한 활성 OpenTelemetry span의 trace ID를 우선 사용합니다.
FastAPI 계측이 사용자 미들웨어 바깥을 감싸므로 요청 컨텍스트 미들웨어에서 서버 span을 읽습니다.
인바운드 `traceparent`는 OTel propagator가 처리하며, 다른 `X-Trace-ID`가 활성 span을 덮어쓰지 않습니다.
샘플링되지 않은 span도 유효한 ID를 사용하지만 Tempo에 저장되지 않을 수 있습니다.
활성 span이 없으면(트레이싱 비활성화·제외 경로 등) 기존 순서인 traceparent의 ID,
X-Trace-ID, 새로 생성한 ID를 사용합니다. 이 대체 ID는 Tempo에 trace가 존재한다는 보장이 아닙니다.
`X-Request-ID` 동작은 유지합니다. 로그 생성 시에도 활성 span을 먼저 조회하고 없으면
요청 ContextVar를 사용합니다. 큐 로그 연결은 아래 규칙을 따르며 OTel span 전파는 별도 작업입니다.

## Worker 로그 연결

Celery ContextTask는 task_log_context로 task ID와 trace ID를 설정하고 작업 종료 시
복원합니다. 이전 작업의 컨텍스트나 HTTP request ID를 가져오지 않습니다.
메일 재시도에도 동일한 Celery ID와 전달된 trace header가 유지됩니다. 이는 로그
상관관계이며 OTel span 전파는 아닙니다. 자세한 실행·실패 정책은 [Celery](../../notes/infrastructure.md)를
따릅니다. 기존 RedisTaskQueueWorker는 제거했습니다.

## 인증 이메일 표시

인증·비밀번호 재설정 이메일은 프론트엔드 라이트 색상과 시스템 글꼴을 사용하는
480px 공용 인라인 테이블 레이아웃입니다. 컴팩트한 제목·둥근 CTA·중립 안내 박스를
사용하며 두 언어 모두 일반 텍스트 본문과 대체 링크를 유지합니다. 동적 텍스트와
URL은 HTML에서 이스케이프하고 일반 텍스트 URL은 원문을 유지합니다. HTML 언어는
로케일을 따릅니다. 웹 폰트·스크립트·원격 이미지가 필요하지 않으며 SMTP·큐 전달과
토큰 의미는 변경하지 않습니다. 이메일 클라이언트는 색상·모서리를 다르게 표시할 수
있으나 링크 기능은 유지됩니다.

## 운영자 역할 관리

역할 설정 UI 없이 기존 활성 계정의 권한을 변경합니다.

```sh
make user-role EMAIL=person@example.com ROLE=admin
make user-role EMAIL=person@example.com ROLE=user
```

위 명령은 `src/backend/.env`와 프로세스 환경변수를 사용하며 `docker/.env`를
사용하지 않습니다. 배포 환경에서는 이 명령이 포함된 이미지의 앱 컨테이너에서 실행하세요.

```sh
cd docker
docker compose exec app .venv/bin/python -m app.cli.manage_user_role --email person@example.com --role admin
```

마이그레이션이 적용된 대상 DB를 확인한 뒤 실행합니다. 계정이나 테이블을 생성하지
않으며 `user`/`manager`/`admin`만 허용합니다. 사용자 ID와 변경 전후 역할을 출력합니다.
없는 계정·비활성 계정과 마지막 활성 관리자의 강등을 거부하고 SQLite/PostgreSQL
트랜잭션으로 동시 변경을 직렬화합니다. 실제 역할 변경은 `role_change_audit`에 같은 트랜잭션으로 기록합니다.
다음 요청부터 서버 권한 검사에 반영되고 배지는 사용자 정보 재조회 시 갱신됩니다.
`LOGIN_ENABLED=false`는 시작 시 bootstrap 관리자를 구성하므로 명령 실행을 거부합니다.
로그인 비활성화 또는 설정 미확인 시 프로필의 계정 전환·추가 메뉴는 숨깁니다.
같은 이메일의 Google/GitHub/이메일 최근 계정은 마지막 로그인 방식 하나로 표시하며, 기존 로컬 중복 기록도 조회 시 정리합니다.

## 관리자 사용자 목록

`GET /api/v1/auth/admin/users`는 DB 역할이 `admin` 또는 `manager`인 사용자만 접근합니다.
개발용 bootstrap 관리자도 같은 역할 검사를 적용하며 운영 모드에서는 인증을 차단합니다. `page`(1 이상), `page_size`(1~100,
기본 20), `search`(이름/이메일의 문자 그대로 검색, 최대 200자), `role`, `is_active`
필터를 지원합니다. 사용자 ID 내림차순 목록, 필터 결과 수와 전체 계정 통계를 반환합니다.
사용자 정보·역할·계정 활성/이메일 인증 여부·가입일·로그인 방식과 연결된 인증 수단 중
가장 최근 성공 로그인 시각을 제공합니다. 기록이 없으면 null입니다.
활성은 계정 사용 가능 상태이며 현재 접속 여부가 아닙니다. IP, 사용자 에이전트,
비밀번호, 토큰, 제공자 식별자는 제외합니다. 전체 로그인 이력이나 실시간 접속 추적이
아닌 조회용 스냅샷이며 역할 변경 API는 추가하지 않습니다.

## 공용 목록 규칙

새 offset 목록 API는 공용 쿼리 타입과 `PageResponse`를 사용합니다. 검증·문자 검색·정렬·건수·프론트엔드 연결은 [검색과 페이지네이션](../../notes/architecture.md)을 따릅니다. 기존 API 키 전체 목록은 별도 계약 전환 전까지 명시적인 호환성 예외입니다.

## 별도 프로세스 Celery

[Celery 구성과 메일 큐 전환](../../notes/infrastructure.md)을 따릅니다. 메일 worker는 API 밖에서
실행하며 메일 사용 배포에 필수입니다. 생명주기 메일 복구에는 Beat가 필요하며 migration 0011로 암호화 outbox를 추가합니다.

## 계정 활성화 및 삭제

이메일 인증 완료와 OAuth 최초 계정 생성 후 기존 Celery 메일 작업으로 환영 메일을
발행합니다(유효기간 24시간). 반복 로그인·OAuth 연결·인증 토큰 재사용은 환영 메일을
추가 발송하지 않습니다. 메일 비활성화 시 발송하지 않습니다. 큐 발행 실패는 계정
활성화를 되돌리지 않고 로그에 남깁니다. 트랜잭셔널 아웃박스나 발행 자동 복구는
없으며 SMTP 재시도와 불확실한 전송의 중복 가능성은 notes/infrastructure.md 규칙을 따릅니다.

`DELETE /auth/me`는 Bearer 세션과 현재 이메일 확인을 요구합니다. 사용자·비밀번호·
OAuth 연결·API 키를 단일 DB 트랜잭션으로 삭제하고 마지막 활성 관리자 삭제를
차단합니다. 운영자 역할 변경과 잠금 규칙을 공유합니다. Refresh 및 일회성 토큰
인덱스와 쿠키를 제거하며, Redis 정리 실패 시에도 DB 사용자가 없어 인증은 거부됩니다.
SQLite의 삭제된 JWT 주체 ID 재사용 방지를 위해 마이그레이션 0007에서 AUTOINCREMENT를
적용합니다. PostgreSQL은 기존 시퀀스를 유지합니다. 기능 제공 전에 마이그레이션을
적용해야 하며 일반적인 앱 롤백에는 스키마 다운그레이드가 필요하지 않습니다.

삭제 인증: `POST /auth/me/deletion-code`는 현재 계정의 등록 이메일로만 기존 Celery를
통해 6자리 코드를 보냅니다. `DELETE /auth/me`는 `{email, code}`를 요구합니다.
코드는 사용자별 HMAC으로 보관하고 10분 유효·일회용으로 Redis WATCH/MULTI에서
원자적으로 소모합니다. 재발송은 이전 코드를 교체하며 분당 1회·시간당 5회로
제한합니다. 5회 오입력하면 10분 시도 창의 남은 시간 동안 인증·발급을 차단하고
재발송으로 횟수를 초기화하지 않습니다. Redis/메일 장애 시 삭제를 허용하지 않으며
EMAIL_ENABLED=false인 경우에도 우회하지 않습니다. 가입·비밀번호 재설정과 별개의
삭제 전용 인증으로, 이메일을 받거나 열기만 해서는 계정이 삭제되지 않습니다.

삭제 인증 코드 메일은 기존 브랜드 HTML 템플릿과 안내 패널을 재사용합니다. CTA 대신 코드를 표시하며 실행 링크나 대체 링크를 포함하지 않습니다. 일반 텍스트 본문도 유지합니다.

기본 이메일 서비스명은 B4A이며 EMAIL_BRAND_NAME으로 변경할 수 있습니다. 메일 브랜드나 템플릿 변경 후 워커를 재생성해야 반영됩니다.

가입 인증 토큰 확인과 삭제는 Redis WATCH/MULTI로 원자적으로 수행해 동시 요청 중 하나만 계정 인증으로 진행합니다. 재발송은 이전 토큰을 무효화하며 Celery는 메일만 전달하고 토큰을 검증하지 않습니다.

## 결제 기반

결제 설정을 활성화하면 앱 시작 시 [초기화 유스케이스](app/usecases/startup/initialize_billing.py)가 제공자 연결, 가격과 포털 설정을 검증합니다. 비활성 상태에서는 외부 호출을 하지 않습니다. 결제 수단·플랜·구독·청구서·포털과 웹훅은 `app/modules/billing/`의 각 기능에 분리합니다.

Stripe 상태를 기준으로 서명 검증한 웹훅과 주기적 정합성 작업이 로컬 구독 정보를 갱신합니다. 고객과 실행 모드를 확인한 뒤 하나의 고객 잠금 아래 최신 버전을 비교하고 변경합니다. 중복 Checkout 방지를 위해 예약을 외부 호출보다 먼저 확정합니다. [결제 가이드](../../notes/billing.md)와 [생명주기 메일 복구](../../notes/infrastructure.md)를 따릅니다.

운영 계정과 전용 개발 부트스트랩의 권한은 [실행 모드와 역할](../../notes/authentication.md)을 확인합니다. 개발 모드에서 로그인을 끈 경우 `/config`는 만료 시간이 갱신된 부트스트랩 토큰을 발급하고 `Cache-Control: no-store`를 사용합니다. 쿠키 기반 갱신은 [CSRF 가이드](../../notes/authentication.md)를 따릅니다.

저장소 루트에서 `make db-current`로 현재 DB 버전을 확인하고 `make db-migrate`로 최신 마이그레이션을 적용합니다. 두 명령은 `src/backend`의 현재 환경 설정을 사용합니다.

## 계정별 키보드 단축키

기존 인증 프로필 API `GET /api/v1/auth/me`와 `PATCH /api/v1/auth/me`에서
`keyboard_shortcuts`를 조회·저장합니다. B4React의 키보드 설정 화면은
`useKeyboardShortcuts → AuthProvider.updateProfile → useAuthApi → authApi.updateMe`
경로로 호출하며, 서버 저장에 성공한 응답을 전체 앱의 단축키와 표시 값에 반영합니다.

마이그레이션 `0014_keyboard_shortcuts`는 `users.keyboard_shortcuts` JSON 컬럼을
추가합니다. 배포 전에 `make db-migrate`를 실행합니다. 기존 사용자의 값은 null이며
기본 단축키를 사용합니다. 수정 요청에서 필드를 생략하면 기존 값이 유지되고,
null을 보내면 두 기능 모두 기본값으로 복원됩니다. 사용자 식별은 기존 인증에서
가져오므로 다른 사용자의 설정을 지정해 수정할 수 없습니다.

키 조합은 `toggleSidebar`, `openSettings` 두 기능만 허용합니다. 서버에서 키 개수와
길이, 중복 조합키 및 macOS·Windows 양쪽에서 충돌하는 조합을 검증합니다.
저장 실패 시 프론트는 기존 값을 유지하고 오류를 표시합니다. 로그인 전에는 기본값을
사용하고 편집을 비활성화합니다. 공유 브라우저의 설정을 잘못된 계정에 옮기지 않도록
기존 localStorage 값은 자동으로 가져오지 않습니다.

로그인·새로고침·데스크톱 인증 복구 시 DB 값을 다시 읽습니다. 로그인 없는 개발 모드의
`/config` 역시 시작 시점의 사용자 스냅샷 대신 현재 DB 프로필을 읽습니다.
요청 → 유스케이스 → 모듈 → 저장소 경로를 사용하며, 별도 백그라운드 작업이나 실시간 이벤트는
추가하지 않습니다. 이미 열린 다른 탭에는 변경을 즉시 전송하지 않습니다.

## 오브젝트 스토리지

`app/infrastructure/object_storage/`의 공급자가 요청에 연결된 클라이언트와 저장 위치 정보를 제공합니다. `OBJECT_STORAGE_PROVIDER=local|s3|r2|supabase`로 선택한 클라이언트의 생성과 종료는 앱 수명주기에서 관리합니다. [설정·저장·접근 정책](../../notes/infrastructure.md)을 따릅니다.

프로필 사진은 migration 0015와 인증된 PUT/GET/DELETE /auth/me/photo를 사용합니다.
도메인에서 이미지 검증·변환, 고유 키 저장, DB 버전 비교, 보상 삭제를 처리합니다.
기존 PATCH 사진 쓰기는 거부하며 기존 저장 사진의 표시는 유지합니다.
로컬 자동 fallback은 없으며 [수명주기·실패 정책](../../notes/infrastructure.md)을 따릅니다.

## 커뮤니티 기능

[커뮤니티 문서](../../notes/community.md)에서 각 기능의 API·권한·데이터 제약을 확인합니다. 마이그레이션 `0021`부터 `0034`까지 기존 순서와 테이블을 유지합니다.

- [보드 개설](../../notes/boards.md)은 소유자·기본 등급과 정책·기본 선반·홈을 한 트랜잭션에 저장합니다. [회원 운영](../../notes/boards.md)과 [선반 관리](../../notes/boards.md)는 보드 행을 잠근 뒤 현재 권한을 다시 확인합니다. [소유권](../../notes/boards.md)이 남은 사용자의 계정 삭제에는 `BOARD_OWNERSHIP_REQUIRED`를 반환합니다.
- [초안](../../notes/canvases.md), [본문](../../notes/canvases.md), [게시본](../../notes/canvases.md)의 버전을 구분합니다. [공개 피드](../../notes/canvases.md)와 [본인 목록](../../notes/canvases.md)은 각각의 권한·정렬·커서 범위에 따라 조회합니다. [공식 홈](../../notes/boards.md)은 같은 읽기 스냅샷에서 표시할 수 있는 위젯만 반환합니다.
- [캔버스 이미지](../../notes/canvases.md)와 [보드 미디어](../../notes/boards.md)는 참조와 삭제 예약을 DB에 기록합니다. 저장 위치와 키의 소속, 현재 참조를 확인하고 정리합니다.
- [좋아요](../../notes/canvases.md)·[댓글](../../notes/canvases.md)은 현재 게시본에 대한 동작별 권한을 확인합니다. [보드 구독](../../notes/boards.md)은 회원 권한을 추가하지 않습니다. [활동 통계](../../notes/canvases.md)는 일별 조회 집계와 만료 정리를 구분합니다.
