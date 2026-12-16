# 백엔드 빠른 가이드

[커뮤니티 설계](../../notes/community.md)에서 기능 범위를 확인합니다. [보드와 선반](../../notes/boards.md)은 회원 권한과 공개 범위를, [캔버스](../../notes/canvases.md)는 본문 저장과 이미지 참조, 게시·목록 조회와 삭제 처리 규칙을 설명합니다.

> Canvanity 적용: 개발 문서·커밋·PR은 한국어이며, src/frontend는 같은 저장소의 일반 디렉터리입니다. 아래 기반 템플릿의 별도 저장소·서브모듈 절차는 적용하지 않습니다. 루트 AGENTS.md와 notes/project-setup.md를 우선합니다.

이 문서는 `src/backend` 작업자를 위한 최소 참조 가이드입니다.
전체 엔지니어링 규칙은 `src/backend/BACKEND.md`를 따르세요.
백엔드 테스트 엔지니어링 규칙은 `src/backend/TEST.md`를 따르세요.

## 1) 핵심 규칙

- [요청 흐름과 모듈 구성](../../notes/architecture.md)에서 URL별 라우터와 업무별 유스케이스를 찾습니다.
- 라우터는 `@inject`로 유스케이스를 받고, 유스케이스는 모듈의 공개 계약을 조합합니다. 모듈끼리 호출하거나 타입과 구현을 참조하지 않습니다. 의존성 역전을 위해 모듈은 정책과 저장소 계약을 생성자로 받고 인프라가 저장소 계약을 구현합니다.
- SQL, 관계형 세션, 잠금, 커밋·롤백과 드라이버 오류 변환은 저장소와 트랜잭션 구현이 담당합니다. DB 테이블이나 열이 바뀌면 Alembic 등록과 마이그레이션을 함께 확인합니다.
- `app/config/runtime.py`가 설정을 로드하고 각 공급자가 필요한 자원을 제공합니다.
- `app/http/dependencies/authentication.py`에서 세션·API 키·역할별 인증을 처리합니다. 개발용 로그인 비활성화 모드에는 전용 부트스트랩 계정을 사용합니다.
- 시작 시 백엔드는 현재 `DATABASE_URL`에 대해 Alembic `upgrade head`만 수행(다운그레이드 경로 없음)
- API 키는 누적 사용량(`request_count`)과 선택적 만료(`expires_at`)를 추적
- 실시간 SSE 스트림은 `/api/v1/events/stream`에서 제공되며 heartbeat 및 Redis Pub/Sub fan-out을 사용
- 인증·비밀번호 재설정 메일은 별도 Celery worker가 처리합니다. [실행·이전 가이드](../../notes/infrastructure.md)를 참고하세요.
- 인증 메일 템플릿은 요청 `Accept-Language`(`en`/`ko`)를 기준으로 로컬라이즈되며 메일 큐 payload까지 전달됨
- 인증 메일 언어 결정 시 `X-App-Language` 헤더를 `Accept-Language`보다 우선 적용
- 모든 HTTP 응답은 요청 상관관계 헤더(`X-Request-ID`, `X-Trace-ID`)를 포함하고 백엔드 로그도 같은 컨텍스트 값을 포함
- `METRICS_ENABLED=true`일 때 Prometheus metrics를 `/metrics`에서 제공
- `TRACING_ENABLED=true`일 때 OpenTelemetry tracing을 OTLP로 내보낼 수 있음

## 1.1) 백엔드 흐름

[보드 라우터](app/routers/v1/board/)와 [캔버스 라우터](app/routers/v1/canvas/)는 HTTP 요청을 업무별 유스케이스에 전달합니다. [보드 개설 예시](../../notes/architecture.md#보드-개설과-의존성-역전)에서 공개 계약부터 저장소 구현까지 따라갈 수 있습니다. 기능 전용 저장소와 공유 저장소의 위치는 [백엔드 가이드](BACKEND.md#커뮤니티-저장소와-정책)를 따릅니다.

```mermaid
flowchart LR
    R[라우터] --> U[유스케이스] --> M[모듈]
    M --> P[저장소] --> D[(DB)]
    M --> A[외부 어댑터]
```

## 2) 설정

```bash
cd src/backend
uv sync
```

## 3) 서버 실행

```bash
cd src/backend
uv run uvicorn app.main:app --reload --port 8000
```

API 문서:
- `http://localhost:8000/docs`

Prometheus metrics:
- `http://localhost:8000/metrics`

Health checks:
- `http://localhost:8000/health/live`
- `http://localhost:8000/health/ready`

OpenTelemetry tracing:
- `TRACING_ENABLED=true` 설정
- `OTEL_EXPORTER_OTLP_ENDPOINT`를 collector endpoint로 설정(예: `http://localhost:4317`)

로컬 Docker observability stack:

```bash
cd docker
docker compose --profile observability up -d tempo otel-collector prometheus grafana
```

기본 Docker 실행에서는 observability 서비스를 제외합니다. Tempo, OpenTelemetry Collector, Prometheus, Grafana가 필요할 때 `--profile observability`를 사용합니다.

백엔드까지 포함한 전체 compose stack을 실행할 때:

```bash
cd docker
docker compose --profile observability up -d
```

백엔드도 같은 compose 파일로 실행할 때는 다음 값을 사용:

```env
TRACING_ENABLED=true
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
```

Grafana:
- `http://localhost:3000` (`admin` / `admin`)
- 자동 등록 dashboard: `B4FastAPI / FastAPI Overview`

Prometheus:
- `http://localhost:9090`

로컬 Prometheus 설정은 호스트 머신에서 실행 중인 백엔드를 수집합니다:
- target: `host.docker.internal:8000`

백엔드도 compose `app` 서비스로 실행할 때는 Prometheus target을 `app:8000`으로 변경합니다.

Trace 흐름:
- FastAPI app -> OpenTelemetry Collector -> Tempo -> Grafana

Metrics 흐름:
- FastAPI `/metrics` -> Prometheus -> Grafana

자동 등록되는 FastAPI dashboard 항목:
- backend target 상태
- request rate
- 5xx error ratio
- latency p95
- endpoint request rate와 endpoint p95 latency

## 4) 린트 / 포맷 (Ruff)

```bash
cd src/backend
uv run ruff check . --fix
uv run ruff format .
```

체크 전용 모드:

```bash
cd src/backend
uv run ruff check .
uv run ruff format . --check
```

## 5) DB 마이그레이션 (Alembic)

모델/스키마 변경 후:

```bash
cd src/backend
uv run alembic revision --autogenerate -m "describe-schema-change"
uv run alembic upgrade head
```

롤백 예시:

```bash
cd src/backend
uv run alembic downgrade -1
```

## 6) 커밋 전 체크리스트

```bash
cd src/backend
uv run ruff check . --fix
uv run ruff format .
```

추가 확인:
- DB 변경 시 Alembic revision/upgrade 확인
- 동작/규칙 변경 시 `AGENTS.md`, 루트 `README.md`, `src/backend/BACKEND.md` 동기화

## 7) 마이그레이션 및 데이터 운영

- 마이그레이션 실패 대응: `src/backend/DB_BACKUP_RESTORE.md`
- DB 백업/복구 런북: `src/backend/DB_BACKUP_RESTORE.md`
- Alembic revision 규칙:
1. `revision` 형식: `NNNN_snake_case`
2. 최대 길이: `32`

## 8) 테스트 (도메인/API 구조)

- 테스트는 API 도메인 단위로 `tests/api/v1/<domain>/` 아래 구성
- 현재 시작 레이아웃:
1. `tests/api/v1/auth/test_auth_api.py`
2. `tests/api/v1/api_key/test_api_key_api.py`
3. `tests/api/v1/events/test_events_api.py`

테스트 실행:

```bash
cd src/backend
uv run pytest
```

Stripe·Link 카드 등록: [설정 안내](../../notes/billing.md).
