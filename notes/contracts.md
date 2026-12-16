# Canvanity API 계약 기준

[라우터와 모델](../src/backend/app/routers/v1/)이 OpenAPI 3.1 계약을 정의합니다. Swagger UI와
ReDoc은 `/openapi.json`을 읽습니다. [제공자 스냅샷](../src/contracts/openapi.json)도 같은
스키마를 사용하며 배포 브랜드와 무관하게 제목은 `B4 API`로 고정합니다.

## 계약 관리와 생성

저장소 루트에서 `make contract-sync`를 실행합니다. [내보내기](../src/backend/app/cli/export_openapi.py)는
서버 시작, 마이그레이션, DB·Redis 연결 없이 동작합니다. 이어서 프런트의 고정 계약을
Prettier 형식으로 저장하고 출처의 경로·버전·참조와 TypeScript 타입을 갱신한 뒤 두 계약을 비교합니다.

```sh
make contract-sync
make contract-check frontend-api-check frontend-typecheck
make verify-plan
make verify
```

`make contract-export`는 제공자 JSON만 갱신합니다. `make frontend-api-generate`는
기존 소비자 JSON에서 타입만 생성합니다. 변경 없이 검사하려면 위 명령에서 첫 줄을 생략합니다.
계약 비교는 공백과 객체 키 순서를 무시합니다. 경로·메서드·컴포넌트 추가도 양쪽에 반영해야 합니다.

제공자와 [소비자 스냅샷](../src/frontend/contracts/openapi.json), [출처](../src/frontend/contracts/source.json),
[생성 타입](../src/frontend/src/api/generated/openapi.ts), 호출부를 같은 브랜치와 커밋에서 관리합니다.
JSON과 생성 타입은 직접 편집하지 않습니다. 입력·응답과 함께 인증 방식, 오류 예시, 경로와
`operationId`도 비교합니다. [프런트엔드](frontend.md)와 [인증 정책](authentication.md)을 함께 확인하세요.

## HTTP와 오류

- JSON 요청에는 선언된 필드만 보냅니다. `PATCH /api/v1/auth/me`에는 바꿀 필드를 하나 이상 포함합니다.
  이름을 유지할 때는 `name`을 생략하고 사진은 별도 사진 API로 변경합니다.
- 인증 메시지는 `MessageResponse`, 비밀번호 변경과 계정 삭제의 인증 코드 요청은 `VerificationCodeResponse`를 공유합니다.
- 도메인 API는 `/api/v1`이며 `/config`, `/health/live`, `/health/ready`도
  프런트가 사용하는 공개 계약입니다. JSON의 snake_case, 정수, 날짜·시간 문자열,
  필드별 생략/null 차이를 유지합니다.
- 인증 방식은 각 경로의 `security`를 따릅니다. 세션 전용 작업은 Bearer JWT가 필요합니다. 둘 다 주어진 경우
  잘못된 Bearer를 무시하지 않으며 인증된 사용자가 서로 같아야 합니다.
  API Key는 만료·비활성 여부를 검사하고 사용량을 기록합니다.
- 도메인 오류: `{ detail: { error, message, details? } }`.
  동일 상태 코드의 인증/API Key 오류는 `anyOf`로 보존합니다.
- 입력 검증 실패는 422와 `detail` 배열로 전달합니다. 입력 오류와 도메인 오류가 모두 422인 경로는 [OpenAPI 응답 생성기](../src/backend/app/http/openapi.py)가 `RequestValidationErrorResponse`와 도메인 오류를 `anyOf`로 표시합니다.
- 보드 이미지 업로드의 `expected_revision`은 ASCII 숫자 1~10자리로 전송합니다. [업로드 라우터](../src/backend/app/routers/v1/board_media.py)가 0부터 2³¹−1까지 허용하고 명세에 `minimum`, `maximum`으로 표시합니다.
- 응답 시작 전 예상하지 못한 오류: 500, `{ error: "INTERNAL_ERROR", message }`.
  도메인 500의 `detail` 형식과 구분하여 현재 동작을 그대로 기록합니다.
  없는 경로·메서드 같은 프레임워크 오류는 도메인 오류 계약 밖입니다.
- 요청 추적 헤더는 `X-Request-ID`, `X-Trace-ID`입니다.
  FastAPI는 유효한 활성 OpenTelemetry trace ID를 `X-Trace-ID`와 로그에 사용합니다.
  인바운드 `X-Trace-ID`는 활성 span을 덮어쓰지 않습니다. 활성 span이 없으면 기존의
  traceparent / X-Trace-ID / 생성 ID 순서를 사용합니다. 샘플링 제외 등으로 인해
  상관관계 ID가 있어도 trace가 내보내지지 않을 수 있습니다.

요청 검증 오류는 `type`, `loc`, `msg`만 노출합니다. 제출한 값과 예외 문맥은 제외합니다.
OAuth 토큰 폼은 `username`, JSON 로그인은 `email`을 오류 위치로 사용합니다.
HTTP 413·422 도메인 오류 설명은 각각 `Content Too Large`, `Unprocessable Content`로 고정합니다.

## 세션 쿠키와 OAuth

- `/api/v1/auth/login`은 JSON을 받아 토큰·사용자를 반환하고
  기본 경로에서는 `template_refresh_token`, `template_refresh_sid` 쿠키를 각각 설정합니다.
  하위 경로 배포 시 경로별 접미사를 붙이고 쿠키 경로도 배포 경로에 맞춥니다.
  SID는 응답 JSON이 아닌 쿠키로 전달됩니다.
- 쿠키에는 HttpOnly를 설정하고 Domain은 지정하지 않습니다. HTTPS는 Secure와
  SameSite=None, HTTP는 SameSite=Lax입니다. HTTPS 판정에 첫 번째
  X-Forwarded-Proto 값이 사용되므로 배포 프록시가 해당 헤더를 관리해야 합니다.
- remember_me=true일 때만 브라우저의 영속 만료를 설정합니다. 서버의 세션 TTL은
  두 경우 모두 REFRESH_TOKEN_EXPIRE_DAYS입니다.
- refresh는 선택적인 JSON refresh_token, session_id, user_id를 받습니다.
  비어 있지 않은 토큰/SID 필드는 쿠키보다 우선하며 user_id 생략 시 세션에서
  조회합니다. 둘 중 하나라도 쿠키를 쓰면 [CSRF 절차](authentication.md#쿠키-갱신과-csrf)가 필요합니다.
- refresh 성공은 access token 발급과 기존 refresh 세션 TTL 연장입니다.
  refresh token 값과 SID는 유지됩니다.
- logout은 해당 사용자의 모든 refresh 세션을 무효화하고 두 쿠키를 만료시킵니다.
  이미 발급된 access JWT는 만료 전까지 유효합니다.
- `/auth/token`은 OAuth2 폼 기반 도구용이며 브라우저 refresh 쿠키를 설정하지
  않습니다. 브라우저 로그인은 `/auth/login`을 사용합니다.
- OAuth 시작은 provider로 307 리다이렉트합니다. 콜백 성공은 APP_BASE_URL의
  성공 경로로 307 이동하며 영속 refresh 쿠키를 설정합니다. provider·도메인 실패는
  실패 경로로 error 및 경우에 따라 message 쿼리를 전달합니다. 핸들러 진입 전
  잘못된 provider/query 검증은 422, 예상하지 못한 실패는 500일 수 있습니다.
- CORS는 실제 웹/Tauri origin과 credentials를 허용해야 하며 콜백 URL은
  프록시 외부의 공개 scheme/host를 유지해야 합니다.

## 설정과 준비 상태

- `GET /config`는 인증·이메일·OAuth·결제 등의 기능 설정과 제공자 목록을 반환합니다.
  개발용 로그인 생략 시 bootstrap 사용자와 토큰이 포함될 수 있습니다. 조회 실패를 로그인 생략으로 해석하지 않습니다.
- `APP_LAYOUT`은 `sidebar`(기본값), `topnav`, `focused` 중 하나입니다. 시작 시 읽고
  `/config.app_layout`으로 전달합니다. 응답은 `Cache-Control: no-store`를 사용합니다.
- `GET /health/live`는 200과 `{"status":"ok"}`를 반환합니다.
- `GET /health/ready`는 정상 시 200과 `ok`, 장애 시 503과 `degraded`를 반환합니다.
  `checks`에는 database와 redis의 `ok` 또는 `failed`가 들어갑니다.

## SSE

- `/api/v1/events/stream`은 JSON 문서가 아닌 text/event-stream입니다.
  프런트는 Authorization과 credentials를 포함한 fetch 스트리밍을 사용합니다.
- 프레임의 id, event, data 중 data에 JSON 이벤트를 담습니다. 연결 프레임은
  retry 밀리초 값도 포함합니다. heartbeat는 ping입니다.
- 이벤트 JSON은 id, type, version(현재 v1), ts, payload를 포함합니다.
  OpenAPI의 x-sse-event-schema가 RealtimeStreamEvent를 참조하며 HTTP 본문
  자체는 문자열 스트림으로 표현됩니다.
- connected payload: user_id, channel. channel은 내부 구조를 해석하지 않습니다.
- `ping`은 빈 객체를 전송합니다. `inbox.changed`는 알림함 재조회 신호입니다.
- api_key.created / api_key.status_updated / api_key.deleted payload:
  `{ api_key: APIKeyResponse }`. 원본 API Key 비밀값은 전송하지 않습니다.
- RealtimeEvent는 일반 봉투, RealtimeStreamEvent/APIKeyEvent는 알려진 이벤트의
  타입입니다. 프런트는 생성 타입을 사용하며 알 수 없는 이벤트는 무시할 수 있습니다.
- pub/sub 기반으로 이벤트 재생·정확히 한 번 전달은 보장하지 않습니다.
  Last-Event-ID는 진단 목적으로만 수신합니다. 스트림 시작 후 장애는 JSON 상태
  응답 대신 연결 종료로 나타납니다.

스트림은 `Cache-Control: no-store`를 사용합니다. 끊어진 동안의 변경은 REST로 다시 조회해야 합니다.
브라우저 재연결 시 모든 리소스가 자동 복구되지는 않습니다. 생성 타입은 실제 수신값의 유효성을
보장하지 않습니다. 갱신 실패 응답에서 쿠키가 항상 삭제된다고 가정하지 않습니다.

## 프로필 사진

본인의 `/api/v1/auth/me/photo`는 Bearer 또는 앱 API 키가 필요합니다. PUT은 최대 8 MiB의
PNG·JPEG·WebP·GIF를 받고 `UserResponse`를 반환합니다. GET은 비공개 WebP를 `no-store`로
반환합니다. DELETE로 사진을 지웁니다. 프로필 PATCH로 사진을 보내면 `null`도 422입니다.
업로드가 실패하면 이전 사진을 유지합니다. 크기 초과는 413, 이미지 검증 실패는 422,
동시 변경은 409, 미등록은 404, 저장소 장애는 503입니다.

## 관리자 사용자 목록

`GET /api/v1/auth/admin/users`는 DB 역할이 `admin` 또는 `manager`인 사용자만 접근합니다.
bootstrap 관리자도 같은 권한 검사를 적용합니다. `page`(1 이상), `page_size`(1~100,
기본 20), `search`(이름/이메일의 문자 그대로 검색, 최대 200자), `role`, `is_active`
필터를 지원합니다. 사용자 ID 내림차순 목록, 필터 결과 수와 전체 계정 통계를 반환합니다.
사용자 정보·역할·계정 활성/이메일 인증 여부·가입일·로그인 방식과 연결된 인증 수단 중
가장 최근 성공 로그인 시각을 제공합니다. 기록이 없으면 null입니다.
활성은 계정 사용 가능 상태이며 현재 접속 여부가 아닙니다. IP, 사용자 에이전트,
비밀번호, 토큰, 제공자 식별자는 제외합니다. 전체 로그인 이력이나 실시간 접속 추적이
아닌 조회용 스냅샷이며 역할 변경 API는 추가하지 않습니다.

## 커뮤니티

[보드](boards.md)의 가입·등급·정책 및 [캔버스](canvases.md)의 초안·게시본·댓글은
작업에 따라 권한과 충돌 검사 대상이 다릅니다. 공개 피드와 본인 목록의 커서를 섞어 쓰지 않습니다.
[커뮤니티 개요](community.md)에서 기능별 계약을 확인하세요.

## 결제수단 등록

`/api/v1/billing`은 bearer 또는 앱 API 키 인증 설정·등록 세션 생성/상태·본인 카드/Link 커서 목록을
제공합니다. 청구나 로컬 결제 상태는 생성하지 않습니다. [설정 안내](billing.md) 참고.

구독 결제는 인증된 가격·현재 구독·Checkout 생성·소유자별 복귀 상태 API를 제공합니다. 금액은 최소 통화 단위이며 클라이언트는 플랜·통화·요청 UUID만 보내고 가격 ID·고객·금액·주소는 보내지 않습니다. paid=true만 결제 확인이며 현재 구독은 Stripe에서 조회합니다. Checkout 이력의 운영자 확인이 필요하면 계정 삭제는 ACCOUNT_BILLING_REVIEW_REQUIRED를 반환합니다.

구독 관리 POST /billing/subscription/change는 expected_version과 기간 종료 시 free/monthly/annual/keep 변경을 사용합니다. 구독 응답에 can_manage/change_version/pending_plan/pending_effective_at을 추가합니다. 결제 정보·최근 청구서 4개·제한된 포털 세션은 인증이 필요하며 고객·주소·가격은 서버가 결정합니다.

결제 웹훅은 서명 헤더와 원본 JSON 바이트를 검증합니다. 서명 검증 전에 일반 요청 모델로
역직렬화하거나 JSON을 다시 직렬화하지 않습니다.
